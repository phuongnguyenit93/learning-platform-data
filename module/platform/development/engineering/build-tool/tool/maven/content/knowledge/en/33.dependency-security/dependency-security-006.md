# Generating a Software Bill of Materials (SBOM) from the Maven Dependency Graph

## 1. The problem: a successful build does not reveal which components the application contains

A Java application typically uses many external libraries. A developer declares only a few dependencies in `pom.xml`, yet each library can pull in **transitive dependencies**. The actual graph resolved by Maven can be much larger than what appears directly under `<dependencies>`.

Simple example:

~~~text
sbom-dependency-demo (application)
    |
    +-- jackson-databind                (declared directly)
    |     |
    |     +-- jackson-core              (transitive)
    |     +-- jackson-annotations       (transitive)
    |
    +-- junit-jupiter                   (test scope)
          |
          +-- other JUnit components
~~~

If you need to investigate a library flagged by a security advisory, perform a license review, or deliver a component inventory to operations, reading a few lines of `<dependency>` is not enough.

An **SBOM (Software Bill of Materials)** is a structured document describing **software components and dependency relationships** within a defined product or build scope. With Maven, the **CycloneDX Maven Plugin** converts the resolved dependency graph into a CycloneDX document in JSON or XML format. This document can be archived alongside artifacts, checked with a schema validator, and fed into supply-chain security analysis systems.

Three key points from the start:

1. **The Maven dependency tree** explains the paths of dependencies selected by Maven according to scope, version mediation, and build configuration.
2. **An SBOM** is an interoperable inventory across tools: component identity, version, package URL, source/license information where available, and `dependsOn` relationships.
3. **An SBOM is not automatically a vulnerability scan.** A valid BOM file may contain no CVE assessments at all; separate advisory feeds, policies, and analysis tooling are required to identify risks.

### Lesson objectives

After this lesson, you will be able to:

- Explain the difference between an SBOM and a Maven BOM used in `dependencyManagement`.
- Find direct and transitive dependencies using `mvn dependency:tree`.
- Analyze the graph by `groupId`, `artifactId`, `version`, `scope`, and mediation rules.
- Configure CycloneDX Maven Plugin **2.9.3** to generate **CycloneDX 1.6** JSON/XML SBOMs from a Maven project.
- Understand `makeBom`, `makeAggregateBom`, and `makePackageBom`.
- Inspect `components`, `dependencies`, `bom-ref`, `purl`, and `metadata.component` in an SBOM.
- Decide whether to include compile, runtime, provided, system, and test scopes in the inventory.
- Build a runnable Java 17/JUnit 5 project demonstrating a direct dependency pulling transitive dependencies.
- Verify JSON validity, validate against the CycloneDX schema, and design a CI quality gate.
- Distinguish source/build-time SBOMs from the actual contents of fat JARs, containers, native artifacts, or runtime environments.
- Bind SBOMs accurately to source commits, artifact versions, releases, and update lifecycles.
- Recognize data limitations regarding licenses, vulnerabilities, private dependencies, and reproducibility.

This lesson uses Maven **3.9.x**, Java **17+**, CycloneDX Maven Plugin **2.9.3**, schema **1.6**, Maven Dependency Plugin **3.10.0**, Compiler Plugin **3.14.1**, Surefire **3.5.4**, JAR Plugin **3.4.2**, Exec Plugin **3.6.4**, Jackson Databind **2.18.3**, and JUnit Jupiter **5.11.4**. These are **pinned illustrative versions** for practice, not a recommendation to keep these exact versions forever in production. Before deploying to real products, review current patches and policies.

---

## 2. What does an SBOM contain, and where is it useful?

A useful SBOM should answer:

- What is the root product/component being described, and at what version?
- Which third-party and first-party libraries fall within scope?
- What identifying coordinates does each component carry, such as Maven GAV?
- Does component A depend directly on B or C?
- What libraries does B pull in; what is the path to a package of concern?
- Are licenses, sources, or hashes published or verified?
- Which tool generated the document, at which build/source revision, and when?
- Does the inventory scope cover test tools, container OS packages, or native libraries?

Common fields in CycloneDX JSON:

| Field | Function |
| --- | --- |
| `bomFormat` | Document type, typically `CycloneDX` |
| `specVersion` | CycloneDX schema version, e.g., `1.6` |
| `version` | Revision number of the SBOM document itself, not the Maven project version |
| `serialNumber` | Document identifier when present, distinct from Maven version |
| `metadata` | Metadata about generating tools, timestamp, and the described component |
| `metadata.component` | The product/project described by the SBOM |
| `components` | Listed components |
| `components[].group` | Group/namespace when present |
| `components[].name` | Artifact or component name |
| `components[].version` | Component version |
| `components[].purl` | Package URL identifying the package |
| `components[].bom-ref` | Identifier used for cross-referencing within the document |
| `dependencies` | Edges in the dependency graph |
| `dependencies[].ref` | Source node of the relationship |
| `dependencies[].dependsOn` | List of nodes the source depends on |

Not every component includes full hashes, license text, supplier info, or external references. **Missing fields do not mean a component is absent; evaluate metadata quality and completeness.**

### 2.1. Which workflows use SBOMs?

Common use cases:

- **Inventory:** knowing which libraries a product uses.
- **Incident response:** when a new advisory is released, tracing which releases reference a given package/version.
- **License review:** building an initial catalog to assess license obligations, followed by legal evidence and actual inspection.
- **Supplier exchange:** delivering a machine-readable inventory to customers or partners.
- **Release traceability:** archiving the SBOM alongside build artifacts and commits.
- **Policy gates:** catching missing PURLs, invalid schemas, or missing required components.
- **Vulnerability management:** feeding the SBOM into security analysis tools to correlate advisories, exposure, and impact.

**Note:** CycloneDX also supports vulnerability/VEX information and other BOM types. However, **an SBOM-generation plugin reading the Maven dependency graph** does not automatically discover all vulnerabilities or determine exploitability on its own.

---

## 3. SBOM vs. Maven BOM in `dependencyManagement`

These two concepts share the word "BOM" yet serve **different purposes**.

### Maven BOM (Bill of Materials for version management)

In Maven, a POM with `packaging=pom` can publish a centralized set of versions. Another project imports it under `dependencyManagement`:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>vn.example.platform</groupId>
            <artifactId>company-dependencies</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative snippet showing import syntax**. Coordinates `vn.example.platform:company-dependencies:1.0.0` are purely an example and do not imply such an artifact exists on Maven Central.

This Maven BOM **manages versions** when dependencies are declared. An entry inside `dependencyManagement` **does not create a dependency edge** if the project never actually declares that dependency. Never assume every artifact listed in a platform version BOM is used by the application.

### SBOM for software component inventory

A CycloneDX SBOM documents **the components of a build/product within the selected scope**, generated from Maven resolution output plus relationship metadata.

For example:

~~~text
Maven dependencyManagement BOM:
    specifies jackson-databind -> version X
    specifies another library  -> version Y

Actual resolved Maven graph:
    application -> jackson-databind X -> jackson-core ...
    (library Y is not used)

CycloneDX SBOM:
    application + jackson-databind X + jackson-core + ...
    does not add Y merely because Y appears in dependencyManagement
~~~

**Rule of thumb:** a Maven BOM sets **version policy**; an SBOM records **component inventory/relationships**. They complement rather than replace each other.

---

## 4. Maven resolution determines the input graph

You cannot produce an accurately scoped SBOM without understanding what Maven actually resolves.

### 4.1. Direct and transitive dependencies

In our example application, the POM declares:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.3</version>
</dependency>
~~~

This is a **direct dependency**. Jackson Databind requires matching Jackson Core and Jackson Annotations libraries, which Maven resolves through its POM.

Abbreviated graph:

~~~text
sbom-dependency-demo:1.0.0
    |
    +-- jackson-databind:2.18.3        direct compile
          |
          +-- jackson-core:2.18.3     transitive compile
          +-- jackson-annotations:2.18.3
                                       transitive compile
~~~

This diagram illustrates the pinned Jackson group in the example, not the entire dependency tree log. The actual tree also includes JUnit in test scope and possibly other nodes per resolution.

### 4.2. Version mediation

When two branches pull the same `groupId:artifactId` with different versions, Maven selects one version, typically using **nearest definition**, with declaration order breaking ties at equal depth. `dependencyManagement` can govern the chosen version.

An SBOM should reflect the **actually resolved version**, not every version listed under `dependencyManagement` or every conflicting branch that was omitted.

### 4.3. Optional, exclusions, and scopes

- `optional=true` on a dependency affects propagation to downstream consumers.
- `<exclusions>` can drop a transitive artifact from a branch.
- `test` scope normally serves only tests and is not shipped to runtime.
- `provided` scope is normally supplied by the container/JDK or runtime environment, yet remains important for certain inventories.
- `runtime` scope may not be needed at compile time yet is used when running.
- `system` scope binds to a local path and poses reproducibility/metadata risks; Maven discourages overusing it.

An SBOM is generated from **the Maven effective model**, dependency mediation, and **the plugin's scope flags**. It is not a naive dump of every `<dependency>` tag in the POM.

### 4.4. Profiles and environment

A profile can add or alter dependencies. Running:

~~~bash
mvn -Pproduction clean verify
~~~

is meaningful only when the project defines a `production` profile. Two builds with different active profiles can produce different SBOMs from the exact same source. Therefore, CI should record **active profiles**, Maven/JDK versions, and the resolved graph.

### 4.5. Reactor modules

In multi-module Maven:

~~~text
parent
  |
  +-- common-lib
  |
  +-- api-service --> common-lib
~~~

`common-lib` is a **first-party component** within the same reactor, not an artifact to "skip because our company wrote it". An aggregate SBOM should cover the app module along with relevant first-party and third-party components per scope.

---

## 5. Inspecting the Maven graph before generating an SBOM

Maven Dependency Plugin provides `dependency:tree` to inspect the resolved dependency hierarchy:

~~~bash
mvn dependency:tree
~~~

To avoid plugin version drift, this lesson pins `maven-dependency-plugin` **3.10.0** in the runnable POM.

Filter the Jackson group:

~~~bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
~~~

Write a JSON dependency tree:

~~~bash
mvn dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
~~~

Dependency Plugin 3.7.0+ documentation supports output formats `text`, `dot`, `graphml`, `tgf`, and `json`. `dependency-tree.json` is a **Maven graph**, not a CycloneDX SBOM. Both documents are useful, with distinct schemas and purposes.

### 5.1. An illustrative output excerpt

~~~text
vn.example:sbom-dependency-demo:jar:1.0.0
+- com.fasterxml.jackson.core:jackson-databind:jar:2.18.3:compile
|  +- com.fasterxml.jackson.core:jackson-annotations:jar:2.18.3:compile
|  \- com.fasterxml.jackson.core:jackson-core:jar:2.18.3:compile
\- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
   \- ... JUnit dependencies (omitted)
~~~

This is an **abbreviated illustration**, not a verbatim Maven log copy or a JSON file. In particular, `junit-jupiter` pulls in additional JUnit components, and the exact order/list must be read from a real build's `dependency:tree`.

### 5.2. When multiple versions appear in logs

Do not manually copy every version Maven considered into an SBOM. Identify the winning version after mediation, active scopes, and exclusions. Depending on flags, the dependency tree may hide or display omitted nodes; a node marked "omitted for conflict" is not automatically a runtime component of the built artifact.

---

## 6. CycloneDX Maven Plugin: choosing compatible plugin and schema versions

CycloneDX project documentation defines the plugin:

~~~text
groupId:    org.cyclonedx
artifactId: cyclonedx-maven-plugin
version:    2.9.3
~~~

This lesson selects release **2.9.3**, generating **CycloneDX 1.6** documents via explicit configuration:

~~~xml
<schemaVersion>1.6</schemaVersion>
~~~

Common pitfall: the documentation site tracks the development branch and sometimes displays defaults for **2.10.0-SNAPSHOT / CycloneDX 1.7**. Do not copy the SNAPSHOT documentation's default schema 1.7 into plugin **2.9.3**, as the **2.9.x line supports CycloneDX 1.6**. Choose plugin and schema versions based on what your SBOM consumers support.

### 6.1. Three primary goals

| Goal | When to use | Output |
| --- | --- | --- |
| `cyclonedx:makeBom` | Single Maven module or when each module needs its own BOM | BOM for the module and its dependencies |
| `cyclonedx:makeAggregateBom` | Multi-module reactor | An aggregate BOM at root plus optional module BOMs |
| `cyclonedx:makePackageBom` | Projects with `war` or `ear` packaging | BOM for the module/package per plugin behavior |

Do not assume `makePackageBom` suits every `jar`. For a single-module JAR, use **`makeBom`**.

### 6.2. Key parameters

| Option | Meaning | Sample value / important default |
| --- | --- | --- |
| `schemaVersion` | CycloneDX schema | Set to `1.6` for plugin 2.9.3 |
| `outputFormat` | `json`, `xml`, or `all` | Set to `all` |
| `outputName` | Filename without extension | `bom` |
| `outputDirectory` | SBOM output folder | Defaults to `${project.build.directory}` = typically `target` |
| `includeCompileScope` | Include compile dependencies | Default `true` |
| `includeRuntimeScope` | Include runtime dependencies | Default `true` |
| `includeProvidedScope` | Include provided dependencies | Default `true` |
| `includeSystemScope` | Include system dependencies | Default `true` |
| `includeTestScope` | Include test dependencies | Default **`false`** |
| `includeLicenseText` | Embed license text if available | Default `false` |
| `outputReactorProjects` | Generate separate BOMs for non-root modules | Default `true` |
| `skipAttach` | Do not attach SBOM to published artifact | Default `false` |
| `skip` / `cyclonedx.skip` | Skip plugin execution | Default `false` |

An **important default**: `includeProvidedScope=true` while `includeTestScope=false`. Therefore, **explicitly describe the inventory type**: do you want runtime-relevant dependencies or also the build/test environment?

### 6.3. Output files

With `outputFormat=all` and `outputName=bom`, the single-module demo typically generates:

~~~text
target/bom.json
target/bom.xml
~~~

These are **local files inside the build output directory**, not the application JAR. Simply seeing the SBOM in `target` does not mean it was published to a repository or embedded in the main JAR.

Per plugin docs, the BOM can be attached with classifier `cyclonedx` during `install`/`deploy`, e.g.:

~~~text
sbom-dependency-demo-1.0.0-cyclonedx.json
sbom-dependency-demo-1.0.0-cyclonedx.xml
~~~

Those are the **attached artifact names when published** in a repository, distinct from `target/bom.json`. Running only `mvn verify` verifies **build-time file generation**, not SBOM publication.

### 6.4. Does it require online mode?

CycloneDX Maven Plugin goals are documented as **requiring online mode**. Do not assume `mvn -o cyclonedx:makeBom` works like a purely local-cache build command. If resolution or offline errors occur, read the logs and verify environment/repository access rather than assuming the plugin produced a bad SBOM just because CI lacked network access.

---

## 7. Runnable Java 17 project with transitive dependencies

Create these three files:

~~~text
sbom-dependency-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/sbom/App.java
    └── test/java/vn/example/sbom/AppTest.java
~~~

In `pom.xml`, declare Jackson Databind as a direct compile dependency; Jackson Core and Annotations are resolved by Maven via its POM. JUnit Jupiter is a test dependency.

### 7.1. Complete POM

File `sbom-dependency-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>sbom-dependency-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.3</version>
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
                <version>3.14.1</version>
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
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.sbom.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.10.0</version>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.4</version>
            </plugin>

            <plugin>
                <groupId>org.cyclonedx</groupId>
                <artifactId>cyclonedx-maven-plugin</artifactId>
                <version>2.9.3</version>
                <executions>
                    <execution>
                        <id>generate-sbom</id>
                        <phase>package</phase>
                        <goals>
                            <goal>makeBom</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <schemaVersion>1.6</schemaVersion>
                    <projectType>application</projectType>
                    <outputFormat>all</outputFormat>
                    <outputName>bom</outputName>
                    <includeCompileScope>true</includeCompileScope>
                    <includeRuntimeScope>true</includeRuntimeScope>
                    <includeProvidedScope>true</includeProvidedScope>
                    <includeSystemScope>true</includeSystemScope>
                    <includeTestScope>false</includeTestScope>
                    <skipAttach>false</skipAttach>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is a **complete standalone POM**, not a snippet to paste into another project. The `makeBom` execution binds to the `package` phase, so `mvn clean verify` passes through that phase and generates the SBOM.

#### Explanation of choices

- **Jackson Databind** 2.18.3 gives the demo a clear direct dependency with clear transitives.
- **JUnit Jupiter** 5.11.4 in `test` scope illustrates how the dependency tree and SBOM can cover different scopes.
- **Maven Compiler Plugin** 3.14.1 with release 17 compiles for Java 17.
- **Maven Surefire Plugin** 3.5.4 runs JUnit Jupiter tests.
- **Maven JAR Plugin** 3.4.2 sets `mainClass` for easy artifact identification, though it **does not create a fat JAR**.
- **Maven Dependency Plugin** 3.10.0 exports the dependency graph in text/JSON.
- **Exec Maven Plugin** 3.6.4 runs main with the proper Maven runtime classpath without guessing `~/.m2` paths.
- **CycloneDX Maven Plugin** 2.9.3 outputs schema 1.6, JSON/XML, named `bom`.
- `includeTestScope=false` keeps the sample inventory focused on compile/runtime/provided/system dependencies; test-only JUnit **does not need to appear in the default SBOM component list**. If you want to inventory test/build tools, set it to `true` per policy.

Do not treat Jackson 2.18.3 as a recommendation for a latest/safe production version; it is a **lesson fixture**, and real systems still need update and security reviews.

### 7.2. `App.java`

File `src/main/java/vn/example/sbom/App.java`:

~~~java
package vn.example.sbom;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class App {
    private App() {
    }

    public static String status(String json) {
        try {
            JsonNode root = new ObjectMapper().readTree(json);
            return root.path("status").asText();
        } catch (JsonProcessingException error) {
            throw new IllegalArgumentException("Invalid JSON", error);
        }
    }

    public static void main(String[] args) {
        System.out.println(
                "SBOM DEMO: " + status("{\"status\":\"OK\"}")
        );
    }
}
~~~

The code actively uses `ObjectMapper` and `JsonNode` from Jackson. Thus Jackson Databind is **not an unused declared dependency**.

### 7.3. `AppTest.java`

File `src/test/java/vn/example/sbom/AppTest.java`:

~~~java
package vn.example.sbom;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void readsStatusFromJson() {
        assertEquals("OK", App.status("{\"status\":\"OK\"}"));
    }

    @Test
    void rejectsMalformedJson() {
        assertThrows(
                IllegalArgumentException.class,
                () -> App.status("{broken")
        );
    }
}
~~~

There are **2 JUnit tests**:

- `readsStatusFromJson` confirms Jackson parses valid JSON.
- `rejectsMalformedJson` confirms malformed input is converted to `IllegalArgumentException` preserving the Java/Jackson cause.

No test checks "the library has no CVEs". Unit tests verify behavior, while SBOMs serve inventory.

---

## 8. Running the build and generating the SBOM

In the `sbom-dependency-demo` directory:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

With Maven 3.9.x, JDK 17+, resolved dependencies/plugins, and valid source, expected output:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

And main generated files:

~~~text
target/sbom-dependency-demo-1.0.0.jar
target/bom.json
target/bom.xml
target/surefire-reports/TEST-vn.example.sbom.AppTest.xml
~~~

**This is the expected result for the sample project**, not a claim that a Maven build was already executed on the reader's environment. Exact SBOM hashes, `serialNumber`, and timestamps must never be fabricated, as they come from the actual generated file.

### 8.1. Running the application with a Maven-managed classpath

Because the main JAR **does not embed Jackson dependencies**, calling only:

~~~bash
java -jar target/sbom-dependency-demo-1.0.0.jar
~~~

can fail with `NoClassDefFoundError` when the JVM lacks Jackson on the runtime classpath. That does not mean the JAR or SBOM was built incorrectly; it is the difference between a **thin JAR** and a **fat JAR**.

Use the Exec Plugin pinned in the POM:

~~~bash
mvn -q -Dexec.mainClass=vn.example.sbom.App exec:java
~~~

When Maven, the plugin, and the runtime classpath are valid, exact stdout from **Java main** is:

~~~text
SBOM DEMO: OK
~~~

Maven may print logs depending on options/versions; the line above refers strictly to `App.main`'s stdout. For real deployments, supply the runtime JARs/packaging launcher or use a separately managed executable-distribution plugin.

### 8.2. Viewing the dependency graph

~~~bash
mvn -B -ntp dependency:tree
~~~

To focus on Jackson:

~~~bash
mvn -B -ntp dependency:tree -Dincludes=com.fasterxml.jackson.core
~~~

Export as JSON:

~~~bash
mvn -B -ntp dependency:tree \
    -DoutputType=json \
    -DoutputFile=target/dependency-tree.json
~~~

The last command uses Bash syntax with `\` line continuation. In PowerShell/CMD, write it on **a single line** or use the appropriate shell line-continuation character:

~~~text
mvn -B -ntp dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
~~~

This is **copyable command text**, not JSON content. `target/dependency-tree.json` is generated by Dependency Plugin, distinct from CycloneDX's `target/bom.json`.

### 8.3. Generating standalone via the fully qualified goal

Since the POM binds the plugin execution to `package`, `mvn clean verify` generates the SBOM. To invoke the goal standalone without running the whole lifecycle:

~~~bash
mvn org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeBom
~~~

This can resolve the dependency graph and generate the SBOM, yet **does not prove compile/test/package passed**. In CI, keep the full build/verify sequence and check actual files rather than replacing tests with a documentation-generation goal.

---

## 9. Reading `bom.json`: CycloneDX structure

A real CycloneDX JSON file contains tool metadata, serial number, components, dependency references, and more details. Below is an **abbreviated JSON illustrating structure**, **not verbatim plugin output**:

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "version": 1,
  "metadata": {
    "component": {
      "type": "application",
      "bom-ref": "pkg:maven/vn.example/sbom-dependency-demo@1.0.0",
      "name": "sbom-dependency-demo",
      "version": "1.0.0",
      "purl": "pkg:maven/vn.example/sbom-dependency-demo@1.0.0"
    }
  },
  "components": [
    {
      "type": "library",
      "group": "com.fasterxml.jackson.core",
      "name": "jackson-databind",
      "version": "2.18.3",
      "bom-ref": "pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.3",
      "purl": "pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.3"
    },
    {
      "type": "library",
      "group": "com.fasterxml.jackson.core",
      "name": "jackson-core",
      "version": "2.18.3",
      "bom-ref": "pkg:maven/com.fasterxml.jackson.core/jackson-core@2.18.3",
      "purl": "pkg:maven/com.fasterxml.jackson.core/jackson-core@2.18.3"
    },
    {
      "type": "library",
      "group": "com.fasterxml.jackson.core",
      "name": "jackson-annotations",
      "version": "2.18.3",
      "bom-ref": "pkg:maven/com.fasterxml.jackson.core/jackson-annotations@2.18.3",
      "purl": "pkg:maven/com.fasterxml.jackson.core/jackson-annotations@2.18.3"
    }
  ],
  "dependencies": [
    {
      "ref": "pkg:maven/vn.example/sbom-dependency-demo@1.0.0",
      "dependsOn": [
        "pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.3"
      ]
    },
    {
      "ref": "pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.3",
      "dependsOn": [
        "pkg:maven/com.fasterxml.jackson.core/jackson-core@2.18.3",
        "pkg:maven/com.fasterxml.jackson.core/jackson-annotations@2.18.3"
      ]
    },
    {
      "ref": "pkg:maven/com.fasterxml.jackson.core/jackson-core@2.18.3",
      "dependsOn": []
    },
    {
      "ref": "pkg:maven/com.fasterxml.jackson.core/jackson-annotations@2.18.3",
      "dependsOn": []
    }
  ]
}
~~~

This sample shows only the three Jackson components to explain the graph and omits optional fields. In real output, element/field order, identifier formats, metadata, hashes, `serialNumber`, and nodes are determined by the CycloneDX Plugin. Do not "edit" a real file to match the JSON above when it includes additional valid metadata.

### 9.1. `bom-ref` does not have to be a GAV

`bom-ref` is a **unique identifier within a single BOM**, used to reference nodes from `dependencies` or related data. Package URL (*purl*) is a readable representation capable of identifying Maven packages, e.g.:

~~~text
pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.3
~~~

However, not every `bom-ref` is required to equal a PURL; a generator may use another identifier. Consumers must follow the **actual references** inside the file rather than constructing a `bom-ref` themselves and assuming equivalence.

### 9.2. Component inventory and dependency edges are distinct parts

`components[]` lists package metadata. `dependencies[]` describes **relationships**—for example, root depends on Databind, and Databind depends on Core and Annotations.

Looking only at the components list tells you a package is present, not **which path introduced it into the application**. When investigating a CVE in a transitively included library, graph edges identify which upstream component to upgrade or exclude.

### 9.3. Metadata is not security proof by itself

A component with a valid `purl` can still have vulnerabilities; a component with a license name has not necessarily undergone legal review. If the plugin pulls metadata solely from POMs/repositories, inaccurate or missing upstream data can propagate into the SBOM.

---

## 10. Validating the generated SBOM

### 10.1. JSON syntax

If Python 3 is installed:

~~~bash
python3 -m json.tool target/bom.json > /dev/null
~~~

Exit code `0` means the JSON is **syntactically valid**. It **does not prove the file conforms to the CycloneDX 1.6 schema** or that the graph contains all components.

On Windows PowerShell:

~~~powershell
Get-Content -Raw target/bom.json | ConvertFrom-Json | Out-Null
~~~

If the parser reports no errors, JSON syntax is valid; schema and content checks are still required.

### 10.2. Checking key fields with `jq`

When `jq` is installed:

~~~bash
jq -e '.bomFormat == "CycloneDX" and .specVersion == "1.6"' target/bom.json
~~~

If the document matches both fields, the command prints:

~~~text
true
~~~

and typically exits `0`. To inspect Jackson packages:

~~~bash
jq -r '.components[]
  | select(.group == "com.fasterxml.jackson.core")
  | [.name, .version]
  | @tsv' target/bom.json
~~~

You expect to find `jackson-databind`, `jackson-core`, and `jackson-annotations` when the plugin, resolver, and example include flags operate as configured. **Do not predict line order** or total component count without reading the actual file.

Verify Databind is present:

~~~bash
jq -e '[.components[] | select(.name == "jackson-databind")] | length >= 1' target/bom.json
~~~

This query gates a very specific inventory condition. On its own, it **is not enough** to prove every `ref`/`dependsOn` is valid or that no other dependencies are missing.

### 10.3. Schema validation with CycloneDX CLI

If the machine or CI runner **has CycloneDX CLI installed**:

~~~bash
cyclonedx validate \
    --input-file target/bom.json \
    --input-format json \
    --input-version v1_6 \
    --fail-on-errors
~~~

This is a **CycloneDX CLI command external to Maven**; it is not installed automatically with Maven or the CycloneDX Maven Plugin. `--input-version v1_6` is crucial: this lesson generates CycloneDX **1.6**, so avoid relying on a newer CLI's default 1.7 schema without specifying the version.

`--fail-on-errors` forces the validator to return nonzero on schema errors for CI handling. Being schema-valid still does not equate to component completeness, license accuracy, absence of vulnerabilities, or healthy deployment.

### 10.4. Validating XML

`target/bom.xml` is also generated because `outputFormat=all`. You can run CycloneDX CLI with `--input-format xml` and `--input-version v1_6`. Do not compare JSON and XML by SHA-256; they are two different serializations of the same data model and **cannot be byte-identical** because their formats differ.

### 10.5. Always verify files from the current invocation

A stale `target/bom.json` from a previous build can fool scripts if you omit `clean` and the SBOM goal was skipped. In CI:

- Run a clean build or use a fresh workspace.
- Check the Maven exit code of that exact invocation.
- Confirm the CycloneDX goal actually ran.
- Verify file existence/size and parse/schema/semantic fields.
- Store the file alongside source SHA and artifact version.

---

## 11. Scope: why is JUnit absent from the default SBOM?

In the POM:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
~~~

`mvn dependency:tree` shows JUnit in `test` scope. However, the lesson sets:

~~~xml
<includeTestScope>false</includeTestScope>
~~~

so **JUnit and test-only dependencies do not necessarily appear in the generated BOM**. Do not treat this omission as "Maven forgot a dependency"; it is the **configured coverage policy**.

### 11.1. Two common inventory types

**Runtime-focused SBOM:**

- Focuses on components needed to build/run the artifact.
- Can exclude `test` scope.
- Still requires understanding whether `provided` dependencies reside in the runtime/container.
- For fat JARs or container images, verify what is actually packaged.

**Build/test environment inventory:**

- Tracks JUnit, testing tools, and pipeline dependencies as well.
- Can enable `includeTestScope=true`.
- If an inventory of toolchain/OS/packages is required, Maven dependencies alone are still insufficient.

### 11.2. Experimenting with test scope enabled

In a **copy of the lab project**, change:

~~~xml
<includeTestScope>true</includeTestScope>
~~~

and rebuild. Compare `target/bom.json` and look for JUnit components. Do not jump to the conclusion that everything newly listed is an application runtime dependency. Maven scopes and "what is shipped to customers" must be explained carefully.

### 11.3. Provided and system scopes

According to plugin 2.9.3 defaults, `includeProvidedScope` and `includeSystemScope` default to `true`. This broadens inventory visibility for build-related components that might not be packaged directly inside the JAR.

For example, a `provided`-scope servlet API dependency in a WAR may be supplied by the application server at runtime. Understanding what a **deployment image** actually contains requires inventorying both the runtime platform and packaged artifacts, not solely the Maven SBOM.

---

## 12. SBOMs in a multi-module reactor

A larger project:

~~~text
platform-parent/
├── pom.xml                 packaging pom
├── model-core/
│   └── pom.xml             library
└── api-app/
    └── pom.xml             depends on model-core
~~~

Beyond external dependencies, there are first-party relationships:

~~~text
api-app --> model-core --> third-party library
~~~

Running `makeBom` on `api-app` alone captures one module's dependency set; for an **inventory of the entire reactor/release**, use `makeAggregateBom`.

### 12.1. Command to generate an aggregate BOM

At the root of a validly configured reactor:

~~~bash
mvn -B -ntp org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeAggregateBom
~~~

This invokes the fully qualified goal to avoid unpinned plugin versions. The aggregate goal builds an SBOM at the root combining dependencies across modules, and depending on `outputReactorProjects`, can also produce per-module BOMs.

**This command is intended for an existing reactor**, not for running in the single-module demo to illustrate multiple modules. In the single-module demo, `makeBom` is the right goal.

### 12.2. Binding to the lifecycle for multi-module builds

In the root parent POM, you can use the following **plugin configuration snippet**; place it under `<build><plugins>` of the POM declaring reactor modules:

~~~xml
<plugin>
    <groupId>org.cyclonedx</groupId>
    <artifactId>cyclonedx-maven-plugin</artifactId>
    <version>2.9.3</version>
    <executions>
        <execution>
            <id>generate-reactor-sbom</id>
            <phase>package</phase>
            <goals>
                <goal>makeAggregateBom</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <schemaVersion>1.6</schemaVersion>
        <outputFormat>all</outputFormat>
        <outputName>bom</outputName>
        <outputReactorProjects>true</outputReactorProjects>
        <includeTestScope>false</includeTestScope>
    </configuration>
</plugin>
~~~

`makeAggregateBom` is an **aggregator goal**, unlike a standalone compile/test goal acting per current module. When placing it in a parent, inspect the effective POM, inheritance, and actual reactor execution so you do not accidentally trigger two aggregate executions overwriting the BOM multiple times.

### 12.3. `outputReactorProjects`

- `true`: per plugin docs, allows non-root reactor modules to produce their own BOMs.
- `false`: usable when only aggregate output is desired, per specific goal/version behavior.

Choose the mode matching consumer needs. Some environments require both a **root aggregate BOM** for the release and **per-module SBOMs** for individual artifacts.

### 12.4. Selecting a subset of the reactor

~~~bash
mvn -pl :api-app -am verify
~~~

is an example command for a reactor containing `api-app` and its `model-core` dependency. It **does not verify every module in the repository** or include unselected modules in a full-release SBOM.

When CI uses `-pl`/`-am`/`-amd`, check which scope the CycloneDX aggregator actually included. Never label a partial-build output as a "system-wide SBOM" if modules were not built or selected.

### 12.5. Do not confuse the root POM with a runnable module

A `packaging=pom` root typically represents an aggregator without its own JAR. An aggregate SBOM describes the set of projects/modules and dependencies rather than a single JAR file. Inspect `metadata.component` and actual graph edges instead of assuming all modules sit directly as children in `<modules>` declaration order.

---

## 13. Does the dependency-graph SBOM represent the entire shipped product?

**Not necessarily.** The Maven graph is an excellent source for Maven-managed Java libraries, yet a real product may also include:

- Fat/uber JARs created by Shade or Assembly plugins.
- Spring Boot executable JARs with nested JARs.
- WAR/EAR archives containing libraries and relying on an application server.
- JRE/JDK runtime images, container OS packages, and system libraries.
- JNI/native binaries, browser assets, Node/npm dependencies.
- Plugin-generated binaries or dynamically loaded runtime code.
- Downloaded extensions and dynamically loaded artifacts.
- Independently packaged first-party code outside the Maven dependency graph.

### 13.1. An SBOM from resolved Maven dependencies is one perspective

It reliably answers: **which dependencies Maven expects to use** under the chosen scopes/modes.

It does not prove on its own: **which libraries/classes the final JAR actually contains**, especially when packaging plugins perform relocation/shading, exclusions, minimization, or bundling. To attest the shipped artifact's inventory, supplement with **binary/package analysis** or container/image SBOMs per policy.

### 13.2. Declared yet unused dependencies

If a POM declares a library that source code never calls, Maven can still resolve it and CycloneDX can include it in the SBOM. A Maven SBOM **does not prove every component is invoked at runtime**. Conversely, dependencies loaded dynamically via custom classloaders or runtime downloads may not appear in the Maven graph.

### 13.3. "Not in the BOM" does not mean "not in the product"

Before claiming a package is absent, ask:

- Was it in `test` scope while tests were excluded?
- Is it outside the Maven graph, such as an OS package?
- Was it shaded/minimized into the binary?
- Is it provided by the container/application server?
- Was a different profile needed to enable it?
- Is it an optional/transitive dependency dropped by an exclusion or version mediation?

Hence attach a **coverage statement** alongside the SBOM: artifact type, build command, profiles, scopes, excluded modules, and supplementary checks.

---

## 14. PURL, `bom-ref`, and tracing component paths

### 14.1. Maven GAV and PURL

Maven coordinate:

~~~text
com.fasterxml.jackson.core:jackson-databind:2.18.3
~~~

Can be expressed as a PURL:

~~~text
pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.3
~~~

PURLs help tools standardize package identification. When a dependency has an unusual classifier or type, identity may require corresponding qualifiers/metadata. Never drop a classifier when it is essential to identifying the actual artifact.

### 14.2. `bom-ref` as the relationship key

In the illustrative JSON:

~~~json
{
  "ref": "pkg:maven/com.fasterxml.jackson.core/jackson-databind@2.18.3",
  "dependsOn": [
    "pkg:maven/com.fasterxml.jackson.core/jackson-core@2.18.3"
  ]
}
~~~

`ref` must point to a validly described component/service and remain unique within the BOM. Manual edits to an SBOM that break `bom-ref` consistency can prevent vulnerability tools or consumers from reconstructing the graph.

### 14.3. Tracing a risky package

When a security scanner flags an affected package:

1. Identify the package by **exact** PURL/GAV/version.
2. Locate the node in `components`.
3. Follow `dependencies` edges to find direct parents and paths up to the application root.
4. Check scope and whether it actually ships/runs at runtime.
5. Evaluate advisory applicability, VEX, and mitigations.
6. Upgrade the direct dependency or manage the transitive version carefully, avoiding reckless overrides.
7. Regenerate the SBOM, rerun scanners/tests, and archive the updated inventory.

Never decide an upgrade solely on a similar-looking artifact name: advisory matching requires exact ecosystem, group, artifact, version, and affected conditions.

---

## 15. An SBOM is not a vulnerability scan

An SBOM may list 20 packages while containing **zero vulnerability conclusions**. Risk scanning generally consists of distinct steps:

~~~text
Maven dependency resolution
          |
          v
CycloneDX SBOM generation
          |
          v
Schema / inventory completeness checks
          |
          v
Vulnerability/license policy analysis
          |
          v
Manual triage / VEX / remediation
          |
          v
CI decision and stored release evidence
~~~

### 15.1. Conclusions you must not draw

- "CycloneDX plugin succeeded" **does not mean** every dependency is secure.
- "No `vulnerabilities[]` field in the BOM" **does not mean** zero CVEs.
- "Scanner found no CVEs" **does not prove** the library has no bugs or undisclosed advisories.
- "License name present in POM" **does not replace** license compliance review.
- "A package has a CVE" **does not automatically prove** the application has an exploitable path; triage by version, usage, and runtime exposure.

### 15.2. SBOMs enable continuous vulnerability management

Post-release, new advisories can emerge. An SBOM archived alongside the exact release artifact lets security teams re-check impact without guessing from the current POM. That is why you should **bind SBOMs to commits/releases, retain them long-term, and keep them queryable**.

---

## 16. CI: generating, validating, archiving, and linking with artifacts

A practical pipeline:

~~~text
1. Checkout exact commit
          |
          v
2. Maven clean verify
   - compile
   - unit tests
   - CycloneDX makeBom/makeAggregateBom
          |
          v
3. Verify target/bom.json, target/bom.xml
          |
          v
4. CycloneDX schema validation
          |
          v
5. Dependency inventory / policy checks
          |
          v
6. Vulnerability & license scan
          |
          v
7. Archive SBOM + artifact + provenance
          |
          v
8. Publish/promote if all quality gates pass
~~~

### 16.1. Non-bypassable gate rules

- The Maven build must exit `0` with tests genuinely running.
- Never use `-fn` to mask module failures.
- Never set `cyclonedx.skip=true` in a release job that requires an SBOM.
- Never mark complete if `target/bom.json` is missing or stale.
- If schema validation fails, CI must exit nonzero.
- When scanners/policies require blocking a release, handle scan results explicitly.
- Keep active profiles, JDK, Maven, and POM versions identical to those building the shipped artifact.

### 16.2. Do not embed credentials in SBOMs

An SBOM may contain package names/versions, PURLs, source repository URLs, supplier info, or internal metadata. Before sharing publicly, check information-disclosure policies: internal package names can reveal sensitive architecture details. Never put access tokens, private server credentials, or usernames/passwords into the file.

If an SBOM must be uploaded to an external system, use authorized connectors/APIs, retain audit logs, and supply secrets through a CI secret manager. **This lesson does not require uploading an SBOM to any external service.**

### 16.3. Attaching SBOMs to Maven releases

With `skipAttach=false`, CycloneDX Maven Plugin can attach generated SBOM files under the `cyclonedx` classifier so they accompany `install`/`deploy` lifecycles.

Distinguish:

- `mvn verify`: generates the main JAR and SBOM inside `target`.
- `mvn install`: installs the main artifact and attached SBOM into the local repository.
- `mvn deploy`: publishes the main artifact and attached SBOM to a remote repository per config/permissions.

Never run `mvn deploy` against a production repository merely for practice; artifact publishing should be tested only against a sandbox repository with proper authorization.

---

## 17. SBOM reproducibility

If two builds from the same commit produce different BOM JSON, investigate:

- Did the CycloneDX plugin or schema version change?
- Did source, POM, profiles, or scopes change?
- Did dependency resolution change, especially SNAPSHOTs or version ranges?
- Did timestamps, serial numbers, or generator metadata change?
- Were generated external references or license fields altered?
- Did component sorting/ordering change?
- Did the build environment or Maven local repository contain different dependency bytes?

Recent CycloneDX Plugin versions support `project.build.outputTimestamp` for reproducible mode. For example:

~~~xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

Note that this is an **optional extension snippet**, not a mandatory line in the runnable POM. It helps stabilize generator-supported timestamp/serial metadata, yet **does not guarantee byte-identical SBOMs** if input versions, profiles, or dependency data change.

### 17.1. Do not compare BOM hashes alone

Two SBOM JSON files can serialize fields in different orders while representing the exact same graph. If policy requires **byte-identical SBOMs**, control serialization/canonicalization and tool versions. If policy requires **semantic inventory equivalence**, compare component sets, edges, and metadata per defined rules. Those are two different goals.

### 17.2. Matching the SBOM to the exact artifact

A build with a complete SBOM paired with a JAR pulled from an older commit's cache breaks provenance. Therefore CI must link:

~~~text
source commit SHA
    + build job/run ID
    + Maven GAV / version
    + artifact SHA-256
    + SBOM SHA-256
    + toolchain/plugin versions
~~~

Never claim an SBOM describes a shipped artifact unless the artifact identity has been verified.

---

## 18. Common discrepancies and fixes

| Situation | Possible cause | Resolution |
| --- | --- | --- |
| `target/bom.json` missing | Plugin unbound/not called, goal skipped, build failed before `package` | Check effective POM, phase, logs |
| Plugin reports Maven offline unsupported | Goal requires online mode | Run on CI/build runner with proper repository access |
| BOM schema is 1.7 despite expecting 1.6 | Mixed up SNAPSHOT docs with plugin 2.9.3 | Pin plugin and set `schemaVersion=1.6` |
| Only XML produced, no JSON | `outputFormat=xml` | Use `json` or `all` |
| BOM located in another folder | `outputDirectory` overridden | Read effective POM/config |
| JUnit absent from BOM | `includeTestScope=false` | Set `true` if policy requires test inventory |
| Provided dependency still appears | `includeProvidedScope=true` | Clarify intended scope |
| Jackson transitives missing | Different graph/plugin settings, exclusions, or version mediation | Inspect `dependency:tree`, effective POM |
| BOM lists internal module without its JAR | Aggregate describes modules; packaging/goal differs | Check module outputs and scopes |
| BOM includes unshipped package | Maven graph includes provided/unused dependencies | Combine with binary inventory |
| BOM lacks container OS libs | Maven does not manage OS packages | Generate image/OS SBOM separately |
| Valid BOM yet scanner reports CVEs | Inventory differs from security analysis | Triage advisory, update, and re-scan |
| No CVEs inside SBOM | Plugin creates inventory, does not scan | Use a vulnerability scanner |
| BOM shows license name yet legal review incomplete | Metadata differs from legal assessment | Check primary license source/policy |
| Consumer rejects schema | Consumer supports a different CycloneDX version | Pick compatible plugin/schema |
| BOM skipped in CI | `cyclonedx.skip=true` | Remove skip flag; verify outputs |
| Two BOM hashes differ | Timestamps, serial, resolution, serialization | Pin inputs and inspect metadata |
| `mvn dependency:tree` differs from BOM | Different scopes, filters, goals, or profiles | Reconcile active scopes and graphs |
| Fat JAR contains libraries outside BOM | Packaging plugin bundled extra code | Scan binary/package artifact |
| Project deploys SBOM yet missing in root `target` | Attached artifact path/name differs from build output | Distinguish `bom.json` from classifier artifact |
| Tests pass yet App fails with `java -jar` | Main JAR lacks Jackson runtime dependencies | Use Exec Plugin, runtime classpath, or fat JAR |
| `jq`/CycloneDX CLI not found | External tools not installed | Install per policy; do not blame the SBOM |
| Multi-module aggregate incomplete | Built `-pl` subset or excluded modules | Build full reactor and review output |

### 18.1. Six-step investigation workflow

1. Record exact Maven command, source commit, JDK, plugin/schema versions, and profiles.
2. Verify the Maven dependency graph via `dependency:tree`.
3. Confirm the CycloneDX goal executed, output path, and include-scope flags.
4. Inspect the JSON: `metadata.component`, `components`, `dependencies`, `purls`.
5. Validate JSON/schema; reconcile inventory against scope and release artifact.
6. For security gating, run separate scanners/policies, record remediation decisions, and regenerate the SBOM after changes.

---

## 19. Deeper points to avoid misreporting

### 19.1. A BOM is not a lockfile

A CycloneDX BOM lists components from one build, but it does not force Maven to resolve those exact versions on **the next build**. For immutable inputs, use dependency pinning, repository controls, and pipeline checksums/provenance.

### 19.2. Maven plugins are build tools

CycloneDX Maven Plugin builds SBOMs from the project dependency graph; do not assume **Maven plugins and plugin transitive dependencies** are automatically included as runtime components in the main JAR. If a build-environment SBOM is needed, define an extended inventory scope and appropriate tooling.

### 19.3. Shading/relocation and bytecode bundling

The Shade Plugin can merge library classes into the main JAR, relocate package names, or minimize dependencies. The Maven graph shows inputs, while the final binary layout may differ. To accurately reflect the shipped artifact, combine with package/binary analysis rather than assuming "full dependency JARs sit inside" from the graph alone.

### 19.4. `optional` and `provided` do not mean safe

A `provided`-scope dependency can still exist in the application server/runtime and carry security risk. An optional dependency may be activated by a consumer in another context. Depending on your inventory objective, you may need a separate SBOM for the runtime image/container.

### 19.5. Private Maven repositories

The graph can contain internal GAVs. Decide which SBOMs may be shared internally, with customers, or publicly. Avoid exposing credentials in SBOMs or logs; if external SBOM ingestion systems require auth, use secret injection and access controls.

### 19.6. Same package with two classifiers

Maven coordinates can include `type` and `classifier`. If two artifacts share group/artifact/version yet differ in classifier and actual bytes/role, preserve sufficiently granular identity rather than collapsing them by `name`.

### 19.7. SBOM diff between two releases

A meaningful SBOM comparison should report:

- Added/removed components.
- Upgraded/downgraded versions.
- Changed dependency paths.
- Altered scopes or exclusions.
- Changes in first-party modules.
- New or missing license/source metadata.
- Scan findings after regeneration.

A plain-text JSON diff can be noisy due to component ordering or timestamps; use an SBOM schema-aware diff tool for semantic comparisons.

---

## 20. Practice exercises

### Exercise A — Direct and transitive

The POM only declares `jackson-databind`. Explain why `jackson-core` and `jackson-annotations` appear in `dependency:tree` and the SBOM.

### Exercise B — Maven BOM vs. SBOM

A Maven BOM in `dependencyManagement` manages 30 artifacts, yet a project uses only 5. Why shouldn't the CycloneDX SBOM list all 30 merely because their versions are managed?

### Exercise C — Build the demo

Create the three files from section 7, run `mvn -B -ntp clean verify`, and confirm 2 PASSING tests plus `target/bom.json` and `target/bom.xml`.

### Exercise D — Run Java

Run `mvn -q -Dexec.mainClass=vn.example.sbom.App exec:java`. Verify stdout `SBOM DEMO: OK`. Why can't the thin JAR run via `java -jar` without Jackson JARs on the classpath?

### Exercise E — Read the JSON

Use `python3 -m json.tool` or PowerShell's parser to check syntax. Open `bomFormat`, `specVersion`, `metadata.component`, `components`, and `dependencies`. Are you looking at an inventory or a vulnerability report?

### Exercise F — JSON schema

If CycloneDX CLI is installed, run validate `--input-version v1_6 --fail-on-errors`. Why is a JSON syntax check alone insufficient?

### Exercise G — Compare tree against BOM

Run `mvn dependency:tree` and inspect the Jackson components in the BOM. Which packages are direct, and which are transitive?

### Exercise H — Test scope

Set `includeTestScope` to `true`, rebuild, and compare the BOM. Why do more JUnit components appear without implying the shipped application JAR contains JUnit?

### Exercise I — Provided scope

A WAR project depends on the servlet API with `provided` scope. If the SBOM includes `provided`, should that list be treated as libraries packaged inside the WAR?

### Exercise J — Version mediation

A new dependency pulls a different Jackson version than the one managed in `dependencyManagement`. How do you confirm which version Maven actually selected before reporting the SBOM as accurate?

### Exercise K — Multi-module

In a reactor with `model-core` and `api-app`, when do you use `makeBom` vs. `makeAggregateBom`? How does `outputReactorProjects` affect output files?

### Exercise L — Scanner

The SBOM file has no `vulnerabilities` field. Can you conclude the app has no CVEs? Describe the additional tools/steps required.

### Exercise M — Build artifact identity

A CI job generates an SBOM from a new commit while reusing a JAR from an older commit's cache. What is wrong, and which SHA-256/commit/build identities must be recorded to catch this?

### Exercise N — SBOM for fat JARs/containers

A Java application is packaged in a container alongside a JRE, OS libraries, and browser assets. Why isn't a Maven-graph BOM alone a complete image inventory?

### Exercise O — CI security gate

Design a pipeline flow: Maven clean verify → validate SBOM JSON/schema → inventory checks → vulnerability scan/policy → publish. Specify which steps must return nonzero on failure.

### Exercise P — Version/schema configuration

Why shouldn't you use plugin 2.9.3 while copying `schemaVersion=1.7` from 2.10 SNAPSHOT docs? What must you check on the SBOM consumer?

### Exercise Q — Optional/exclusion

If a dependency is removed via `<exclusions>`, what should the resolved-graph SBOM show? Is checking the packaged binary still necessary?

### Exercise R — Updated SBOM after remediation

After upgrading the Jackson dependency, regenerate the SBOM, compare component versions/PURLs and dependency edges, rerun unit tests, and feed the new SBOM into security scanning.

---

## 21. Pre-release SBOM adoption checklist

- [ ] Scope finalized: runtime/library inventory, test/build inventory, or release/container inventory.
- [ ] Source commit and Maven project GAV verified.
- [ ] `dependency:tree` inspected to understand direct and transitive dependencies.
- [ ] Maven dependencies, versions, and profiles controlled.
- [ ] CycloneDX plugin and schema version pinned per consumer compatibility.
- [ ] `makeBom` or `makeAggregateBom` chosen appropriately for single/multi-module.
- [ ] Scope include flags decided explicitly; aware that `test=false` by default.
- [ ] Verified `target/bom.json` and `target/bom.xml` belong to the current build.
- [ ] JSON parses cleanly and passes CycloneDX schema validation for the target version.
- [ ] `metadata.component` accurately describes the project/release.
- [ ] Critical components carry reliable GAV/version/PURL values.
- [ ] `dependencies[].ref/dependsOn` graph allows tracing required paths.
- [ ] `dependencyManagement` BOM is not confused with SBOM inventory.
- [ ] Valid SBOM is not confused with "zero vulnerabilities".
- [ ] Missing/inaccurate license/source metadata evaluated if policy requires.
- [ ] For fat JARs/WARs/containers, separate final artifact/runtime image inventory performed.
- [ ] CI never skips CycloneDX or test gates in release workflows.
- [ ] SBOM archived alongside artifact checksum, commit, toolchain, and build job ID.
- [ ] Process exists to update the SBOM after dependency changes or patches.
- [ ] Internal dependencies/metadata not published outside authorized boundaries.
- [ ] Schema mismatches, incomplete inventories, or policy failures return nonzero in CI.

**Conclusion:** Maven `dependency:tree` reveals the dependencies Maven actually resolves; **CycloneDX Maven Plugin** turns that inventory and those relationships into a structured **JSON/XML SBOM** carrying Maven GAV/PURL identifiers, components, and dependency edges. SBOMs are especially valuable for tracking **transitive dependencies** and tying inventories to release artifacts. Still, an SBOM is not a vulnerability scan on its own, does not always cover the final runtime image, and does not replace testing. A reliable workflow requires **the right scope, right schema, verified graph, artifact identity, and CI controls**.

## 22. Official documentation

- [CycloneDX Maven Plugin — Introduction](https://cyclonedx.github.io/cyclonedx-maven-plugin/): purpose, goals, output formats, scope options, and classifier.
- [CycloneDX Maven Plugin — makeBom](https://cyclonedx.github.io/cyclonedx-maven-plugin/makeBom-mojo.html): per-module BOM generation.
- [CycloneDX Maven Plugin — makeAggregateBom](https://cyclonedx.github.io/cyclonedx-maven-plugin/makeAggregateBom-mojo.html): aggregate reactor, `outputReactorProjects`, include scopes.
- [CycloneDX Maven Plugin — Releases](https://github.com/CycloneDX/cyclonedx-maven-plugin/releases): verifying released plugin versions.
- [CycloneDX Specification — Overview](https://cyclonedx.org/specification/overview/): components, dependencies, metadata, vulnerabilities, and schema evolution.
- [CycloneDX — Software Dependencies Use Case](https://cyclonedx.org/use-cases/software-dependencies/): `bom-ref`, PURL, and dependency relationships.
- [CycloneDX Specification 1.6 — JSON](https://cyclonedx.org/docs/1.6/json/): SBOM structure and schema.
- [CycloneDX CLI](https://github.com/CycloneDX/cyclonedx-cli): `validate`, convert/diff, and schema validation.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved dependency graph, filters.
- [Apache Maven Dependency Plugin — JSON Tree Format](https://maven.apache.org/plugins/maven-dependency-plugin/examples/tree-mojo.html): outputType JSON, DOT, GraphML.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes, mediation, transitive dependencies, `dependencyManagement`.
- [Apache Maven — Multi-Module Reactor](https://maven.apache.org/guides/mini/guide-multiple-modules.html): project relationships and selected reactor modules.
- [Package URL Specification](https://github.com/package-url/purl-spec): package identification specification.
- [Maven Central — Jackson Databind 2.18.3](https://central.sonatype.com/artifact/com.fasterxml.jackson.core/jackson-databind/2.18.3): illustrative dependency coordinates.
