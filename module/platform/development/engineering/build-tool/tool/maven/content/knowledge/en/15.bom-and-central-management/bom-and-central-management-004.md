# What is a BOM and how to import it with type=pom, scope=import in Maven

## 1. What problem does a BOM solve?

A Java project often needs multiple related libraries: for instance, Jackson Databind uses Jackson Core/Annotations, and JUnit Jupiter has components belonging to JUnit Platform. When every module types versions manually for each dependency, ecosystem libraries easily become incompatible, especially when teams upgrade pieces independently.

A **BOM (Bill of Materials)** in Maven is a **POM-packaged artifact** that provides a set of **dependency management** declarations so projects can select coordinated versions. A typical BOM has `<packaging>pom</packaging>` and `<dependencyManagement>` containing the managed library versions.

It works like a catalog:

> When the project needs artifact X, use version Y — but only when the project actually declares X or receives X via the dependency graph.

Therefore, **importing a BOM does not make Maven automatically put every library listed in the BOM onto the classpath**. It manages dependency versions/configurations, while `<dependencies>` is what declares the libraries the project needs.

```text
                            pom.xml
                               |
             +-----------------+-----------------+
             |                                   |
     dependencyManagement                   dependencies
         import BOM                        (actual usage)
             |                                   |
     Jackson BOM + JUnit BOM         jackson-databind, junit-jupiter
             |                                   |
       managed versions -------------------------+
                                                 |
                                        Maven dependency graph
                                                 |
                                 compile / test / runtime classpath
```

In this lesson you will learn what a BOM is, the **`<type>pom</type>` + `<scope>import</scope>`** syntax, the differences among a BOM, a parent POM, and regular dependencies, precedence rules, and how to verify everything with a Java 17 project using Jackson and JUnit 5.

## 2. A BOM is still a Maven artifact with coordinates

Maven identifies artifacts by basic coordinates:

```text
groupId:artifactId:version
com.fasterxml.jackson:jackson-bom:2.18.2
org.junit:junit-bom:5.11.4
```

The last two lines are commonly used public BOMs for Jackson and JUnit. A BOM artifact contains **POM metadata**, not a JAR containing APIs to `import` in Java code.

To visualize, here is a **syntactically complete internal BOM POM example** (`dev.example:example-bom:1.0.0` is hypothetical; it must be installed/published locally before it can be used):

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>example-bom</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.apache.commons</groupId>
                <artifactId>commons-lang3</artifactId>
                <version>3.17.0</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

This POM **manages the Commons Lang version**, yet does not say the BOM needs to download Commons Lang to run. Inside a BOM, the list in `dependencyManagement` is management rules, not the runtime dependency list of the BOM itself.

A BOM can hold many managed dependencies with versions, scopes, and other Maven-supported management attributes. Each BOM is released at a specific version; for reproducibility, consuming projects should pin the BOM version intentionally.

## 3. Correct syntax to import a BOM

This is the most important part of the lesson. In the application POM, you must place the dependency **representing the BOM** inside **`<dependencyManagement><dependencies>`**, not inside the application's direct `<dependencies>`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a snippet placed under `<project>`, not a standalone POM file.

Fields:

| Field | Value in example | Purpose |
| --- | --- | --- |
| `groupId` | `com.fasterxml.jackson` | Group publishing the BOM |
| `artifactId` | `jackson-bom` | BOM artifact name |
| `version` | `2.18.2` | Selects the BOM version |
| `type` | **`pom`** | Maven resolves a POM-typed artifact |
| `scope` | **`import`** | Imports dependency management entries from the BOM |

**Limitation of import scope:** it only has meaning **inside `dependencyManagement`** and **for a `pom`-typed dependency**. Do not attach `scope=import` to an ordinary JAR in `<dependencies>` expecting Maven to "add all dependencies" to the project.

Maven processes the BOM during the dependency-management model-building step. When it later encounters a dependency with a matching managed key, Maven can supply the version from the BOM so the direct dependency does not need to repeat it.

## 4. Importing a BOM is not declaring a real dependency

Suppose you import the Jackson BOM as above and write:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
</dependencies>
```

Then the project **actually uses** `jackson-databind`. Because this artifact's version is already managed by the Jackson BOM, the direct dependency can **omit `<version>`**.

If you **delete** that direct `<dependency>` block and **keep only the BOM import**, code calling `com.fasterxml.jackson.databind.ObjectMapper` will **not automatically see Jackson Databind** on the compile classpath. A BOM is not a way to replace a `<dependencies>` list.

Comparison:

| POM section | Role |
| --- | --- |
| `<dependencies>` | Declares artifacts actually placed into the dependency graph |
| `<dependencyManagement>` | Manages versions and default info for dependencies |
| Imported BOM in dependencyManagement | Loads a set of managed dependencies from an external POM |
| `<build><plugins>` | Declares build tools, not Java source dependencies |

A BOM may manage hundreds of artifacts, yet Maven **does not download all of them** just because you import the BOM. It only resolves the artifacts that the dependency graph actually requires.

## 5. Importing multiple BOMs in one POM

A project can import **multiple BOMs** at once. Example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>

        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>5.11.4</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Jackson BOM manages Jackson ecosystem versions, and JUnit BOM manages JUnit ecosystem versions. The managed entries are brought into the effective dependency management model by Maven; afterward, the module still must declare the dependencies it wants to use.

Example:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Both entries omit versions, yet **JUnit's scope is `test`** because it is only used in test code. Importing a BOM with `scope=import` does not turn JUnit Jupiter into a test dependency on its own; **`import` scope** and **`test` scope** are two different concepts.

## 6. Complete hands-on project: Java 17, Jackson, and JUnit 5

Let's build a JSON-generating program to observe directly how Maven picks up versions from BOMs while keeping main and test dependencies separate.

### 6.1. Directory structure

```text
bom-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/course/
    │       ├── JsonService.java
    │       └── App.java
    └── test/
        └── java/dev/course/
            └── JsonServiceTest.java
```

Prerequisites: JDK 17+, Maven 3.9.x or compatible Maven version, and access to a repository containing public artifacts. Versions in the example are pinned for learning purposes, **not a claim of being the latest releases**.

### 6.2. Complete pom.xml

Create `bom-demo/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>bom-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>2.18.2</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>5.11.4</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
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
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Points to find in the POM:

1. `jackson-bom` and `junit-bom` appear only as **import entries in dependencyManagement**.
2. `jackson-databind` is a direct dependency with default `compile` scope, **without writing a version**.
3. `junit-jupiter` is a direct dependency with `test` scope, **without writing a version**.
4. Maven plugins still **specify their own versions**. BOM import is not used to import a BOM's `pluginManagement`.

If you change `type` or `scope` on the import to another value, Maven may fail to manage the version and report a missing version on the direct dependency.

### 6.3. Java code using Jackson Databind

Create `src/main/java/dev/course/JsonService.java`:

```java
package dev.course;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.Map;
import java.util.TreeMap;

public final class JsonService {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private JsonService() {
    }

    public static String toJson(String name)
            throws JsonProcessingException {
        Map<String, Object> values = new TreeMap<>();
        values.put("level", 17);
        values.put("name", name.strip());
        return MAPPER.writeValueAsString(values);
    }

    public static String readName(String json)
            throws JsonProcessingException {
        return MAPPER.readTree(json).path("name").asText();
    }
}
```

The example uses `TreeMap` so JSON keys are ordered predictably: `level` comes before `name`. This enables **exact** stdout comparison. `ObjectMapper` belongs to Jackson Databind, while `JsonProcessingException` resides in Jackson Core; related Jackson artifacts are resolved via the dependency graph with matching managed versions.

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws Exception {
        System.out.println(JsonService.toJson(" Lan "));
    }
}
```

The `App` class is the program entry point. It uses Java 17 and calls the right method on `JsonService`.

### 6.4. JUnit Jupiter test code

Create `src/test/java/dev/course/JsonServiceTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JsonServiceTest {
    @Test
    void serializesStableJson() throws Exception {
        assertEquals(
                "{\"level\":17,\"name\":\"Lan\"}",
                JsonService.toJson(" Lan "));
    }

    @Test
    void readsNameFromJson() throws Exception {
        assertEquals(
                "Lan",
                JsonService.readName("{\"name\":\"Lan\"}"));
    }

    @Test
    void returnsEmptyForMissingName() throws Exception {
        assertEquals("", JsonService.readName("{}"));
    }
}
```

Three tests use `@Test` and `assertEquals` from JUnit Jupiter. With `scope=test`, JUnit is placed on the test classpath and does not become a regular runtime dependency of main code.

### 6.5. Building and verifying output

From `bom-demo`:

```bash
mvn -version
mvn clean verify
mvn -q -Dexec.mainClass=dev.course.App exec:java
```

When Maven resolves dependencies/plugins and the JDK is compatible, `clean verify` compiles the code, runs **3 tests** successfully, and packages the project. Typical paths:

```text
target/classes/dev/course/JsonService.class
target/classes/dev/course/App.class
target/test-classes/dev/course/JsonServiceTest.class
target/surefire-reports/
target/bom-demo-1.0.0-SNAPSHOT.jar
```

**Exact stdout printed by the Java program:**

```json
{"level":17,"name":"Lan"}
```

The `exec:java` command uses Maven's runtime classpath. If you run `java -cp target/classes dev.course.App` without Jackson JARs, you may hit `NoClassDefFoundError`; that is a classpath error when launching a thin JAR, not proof that the BOM failed. This lab does not configure a fat JAR.

On Windows PowerShell, you can run:

```powershell
mvn -version
mvn clean verify
mvn '-Dexec.mainClass=dev.course.App' -q exec:java
```

If the project has a Maven Wrapper, use `./mvnw` or `mvnw.cmd` accordingly, but only when the wrapper is actually provided.

## 7. Inspecting effective versions and the dependency tree

Two Maven tools help you verify that the BOM worked:

### 7.1. Effective POM

```bash
mvn help:effective-pom
```

The Help Plugin shows the model after combining parent, profiles, and dependency management. In the effective model, verify that `jackson-databind` and `junit-jupiter` have matching versions sourced from the imported BOMs.

This command requires Maven Help Plugin; if uncached, Maven may need to download it. Do not treat a line of XML appearing in the effective POM as the sole proof of the runtime classpath: combine it with inspecting the actual graph.

### 7.2. Dependency tree

```bash
mvn dependency:tree
```

Key direct nodes in the sample project will have coordinates like:

```text
dev.course:bom-demo:jar:1.0.0-SNAPSHOT
+- com.fasterxml.jackson.core:jackson-databind:jar:2.18.2:compile
\- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
```

**The tree above is only a shortened illustration**, not the full Maven output: there are also transitive dependencies from Jackson and JUnit. Print order and tree-drawing characters may depend on plugin version.

You can filter:

```bash
mvn dependency:tree -Dincludes=com.fasterxml.jackson.core
mvn dependency:tree -Dincludes=org.junit.jupiter
```

Filtering shows only part of the graph. When debugging version conflicts, read the full tree as well to see other branches and scopes.

**Conclusion from practice:** Jackson/JUnit BOMs manage versions; direct dependencies determine the actual libraries. A successful build and matching dependency tree are stronger evidence than merely looking at BOM names in the POM.

## 8. When does a version on a dependency override the BOM?

A direct dependency entry can specify a version explicitly:

```xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <version>2.18.2</version>
</dependency>
```

When a version is written explicitly like this, the project requests that version for the direct dependency. Do not assume an imported BOM will automatically overwrite the version you just typed.

If you want the BOM to be the source of management, **omit the `<version>` tag** on the matching dependency. That is the clearest usage.

Additionally, you can place a dedicated management entry in the current POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.fasterxml.jackson</groupId>
            <artifactId>jackson-bom</artifactId>
            <version>2.18.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>

        <!-- Explicit managed exception in the current POM -->
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This snippet is only an example of **override structure**, where the illustrative version matches the BOM so it creates no real difference yet. When an override is needed, replace it with a valid version **checked for compatibility**. Do not override Databind alone and forget Jackson Core/Annotations if versions must stay aligned.

Rule: direct dependency versions, explicit dependency management, parent POMs, and imported BOMs can all influence the final choice. Verify accurately with **effective POM and dependency tree**, not guesswork.

## 9. What if two imported BOMs manage the same artifact?

A large system might import BOM A and BOM B; both manage the same dependency key, yet with different versions. In Maven, **import order matters**: for duplicate imported entries without an explicit override, the earlier-imported BOM is normally used for the colliding dependency key.

Syntax illustration with **hypothetical coordinates**, not pre-supplied BOMs:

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

Suppose both manage `com.example:shared-lib`. Import order can determine which version is used if no specific override is declared. **Do not run this snippet verbatim** without those hypothetical BOM artifacts in a repository.

Additional things to understand:

- A managed dependency key does not rely solely on short GAV names in every situation: Maven also considers `type` and `classifier` when distinguishing matching entries.
- An explicit managed entry in the current POM can override information imported from a BOM for the same key.
- A parent POM can provide dependencyManagement; inheritance between parent and child also has precedence rules.
- When the dependency graph has version conflicts, Maven applies dependency mediation and effective managed entries; it does not always pick the highest version.

If collisions occur, document the version decision, check the dependency tree, run tests, and avoid silently relying on a BOM order nobody on the team is aware of.

## 10. How do a BOM and a parent POM differ?

| Characteristic | Parent POM | Imported BOM |
| --- | --- | --- |
| How used | `<parent>...</parent>` | dependency import in `dependencyManagement` |
| Cardinality | One direct parent per project | Can import multiple BOMs |
| Dependency management | Can be inherited from parent | Primary purpose |
| Plugin management/build | Can be inherited/merged per Maven rules | **Does not import full** plugins/build from BOM |
| Project properties | Can be inherited from parent | Does not freely import all properties like a parent |
| Used together | Yes | Yes |

A POM can inherit an organization's parent to get compiler, test plugin, and shared build rules while simultaneously importing Jackson and JUnit BOMs to obtain library versions.

Parent example (illustrative snippet, valid only when parent artifact exists):

```xml
<parent>
    <groupId>dev.company</groupId>
    <artifactId>build-parent</artifactId>
    <version>1.0.0</version>
</parent>
```

Importing a BOM does not mean the project inherits profiles, plugin executions, repositories, or properties from the source POM. This is the essential distinction explaining why **importing a framework's BOM does not automatically configure all build tools of that framework**.

## 11. A BOM does not replace pluginManagement

In Maven, artifacts such as `maven-compiler-plugin`, `maven-surefire-plugin`, or `maven-shade-plugin` belong to the plugin system. A BOM imported via `dependencyManagement` **does not automatically manage versions of Maven plugins** under `<build>`.

Example of a specific plugin in a POM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
</plugin>
```

Place this snippet under `<build><plugins>`, not inside the dependency import list. If a team wants to manage plugin versions centrally, it typically uses a parent POM with `<pluginManagement>` or corresponding build config.

Likewise, a BOM does not automatically create an execution to run integration tests, does not choose the JDK running Maven, and does not change `settings.xml`, local repositories, or mirrors.

## 12. BOMs and transitive dependencies

Dependencies can pull in other libraries. Conceptual example:

```text
bom-demo
  |
  +-- jackson-databind
  |      +-- jackson-core
  |      +-- jackson-annotations
  |
  +-- junit-jupiter [test]
         +-- JUnit Jupiter API/Engine and related components
```

Maven reads dependency POM metadata to resolve the graph. When a transitive artifact matches a managed entry in dependencyManagement imported from a BOM, the managed version can affect the result.

However, **a BOM is not an absolute lockfile**. The outcome also depends on:

- Which dependencies are actually declared.
- Parent POM, profiles, and explicit version management.
- Scope, optional flags, and exclusions.
- Versions/metadata present in repositories.
- Maven's dependency mediation rules.

Do not assume a BOM solves every `NoSuchMethodError` caused by version mismatches, especially when the team overrides part of an ecosystem. To verify, inspect `dependency:tree` and run unit/integration tests against the real environment.

## 13. Internal multi-module organization example

Suppose an organization has three projects: `api-service`, `batch-worker`, and `reporting-tool`. If all three need the same Jackson and JUnit versions, they can create a **company BOM** to manage shared versions.

Illustrative coordinate name:

```text
dev.company:company-bom:1.0.0
```

Inside the company BOM, place the managed dependencies the company wants to standardize; then install/publish the BOM POM to an appropriate repository. Projects use it:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>dev.company</groupId>
            <artifactId>company-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

These `dev.company` examples are **hypothetical coordinates**, not implying public repositories host this artifact. If the company BOM has not been installed/published in a local/remote repository accessible by Maven, the import will fail when Maven looks for the POM.

Each project still declares only the dependencies it needs. When the team releases a new version of the company BOM, each project upgrades its BOM version through a review process and test runs; this gives projects one set of managed versions without forcing every library onto all of them.

**Do not overwrite the same released BOM version that is already widely used.** Publishing a new version makes tracing and rollbacks much clearer.

## 14. Common mistakes

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Maven reports missing version on `jackson-databind` | BOM not imported properly, wrong BOM version, or artifact has no managed entry | Check effective POM and GAV |
| Imported BOM inside regular `<dependencies>` | Placed in wrong section instead of `dependencyManagement` | Move to right section, using `type=pom` + `scope=import` |
| Has `type=pom` yet still missing version | Forgot `scope=import` | Add proper import scope |
| Code fails to compile despite importing Jackson BOM | Only managed version, no dependency added yet | Declare `jackson-databind` in `<dependencies>` |
| Tests do not see JUnit despite JUnit BOM | Missing `junit-jupiter` or wrong scope | Add dependency with `scope=test` |
| JUnit leaks into main runtime graph | Declared JUnit with default `compile` scope | Change scope to `test` when used only for tests |
| Chosen version differs from BOM | Direct override, explicit management, multiple BOMs, or parent | Check dependency tree and effective POM |
| Maven cannot download BOM | Wrong artifact/version, mirror/repository, or network permissions | Check repository and `settings.xml` |
| Maven plugin uses strange version | BOM does not import pluginManagement | Pin plugin in POM/parent |
| Java fails missing Jackson despite passing build | Thin JAR lacks external runtime dependencies | Use Maven Exec, classpath, or suitable packaging |
| Upgrading BOM causes runtime linkage error | Related artifacts incompatible or uncontrolled override | Check graph, keep versions aligned, run CI |
| Child module lacks JUnit even though parent has BOM | `dependencyManagement` does not add dependencies on its own | Declare JUnit in child module if needed |

When hitting an error, do not "fix" it by manually copying versions onto every dependency. That can mask a broken import configuration and forfeit the benefits of centralized BOM management.

## 15. Checklist when adding or upgrading a BOM

1. Identify the exact GAV and POM packaging of the BOM from a trusted source.
2. Pin a specific BOM version rather than relying on hard-to-reproduce dynamic versions.
3. Place it **inside `dependencyManagement`** with **`type=pom`** and **`scope=import`**.
4. Declare the right application dependencies in `<dependencies>`, omitting versions managed by the BOM and keeping appropriate scopes.
5. Pin important plugin versions in the POM or parent.
6. Run `mvn clean verify`; confirm tests actually ran and were not unintentionally skipped.
7. Check `mvn help:effective-pom` and `mvn dependency:tree` to spot overrides, version collisions, or missing dependencies.
8. Run the application with a runtime classpath/packaging matching the real environment.
9. Check security, licenses, and compatibility before upgrading a BOM or publishing artifacts.
10. Review POM changes and record the chosen BOM version for rollback if needed.

## 16. Self-check exercises

1. Explain what a BOM (Bill of Materials) is and why a BOM differs from an ordinary JAR dependency.
2. Write the correct import syntax for `org.junit:junit-bom:5.11.4`; indicate the exact positions of `type=pom` and `scope=import`.
3. In the `bom-demo` POM, why do `jackson-databind` and `junit-jupiter` not need versions written directly?
4. Run `mvn clean verify` and `mvn -q -Dexec.mainClass=dev.course.App exec:java`; verify the three tests and the JSON line `{"level":17,"name":"Lan"}`.
5. Keep the JUnit BOM while removing the `junit-jupiter` dependency from `<dependencies>`. Why do the JUnit tests fail to compile? Restore the dependency after the experiment.
6. Run `mvn dependency:tree` to find the actual versions of Jackson Databind, Jackson Core, and JUnit Jupiter.
7. A developer puts a BOM directly inside `<dependencies>` with `type=pom` but without `scope=import`. Why do other dependencies still report missing versions?
8. Distinguish a parent POM from an imported BOM. Which one can manage plugins and build configuration through inheritance?
9. If BOM A and BOM B manage the same artifact at two versions, how does import order usually affect the result? Which commands verify the final selection?
10. A direct dependency specifies an explicit version different from the BOM version. When should an explicit version be kept, and what are the incompatibility risks?
11. A module has a company BOM, yet the `company-bom` artifact cannot be found. Which coordinates, local repository, remote repository, or access permissions should you check?
12. Why should you not republish an existing BOM release version with different contents? What are the version-upgrade and rollback approaches?

## 17. Conclusion

**A BOM helps a team manage a consistent set of dependency versions; it does not add libraries on its own and does not configure the entire build process.** To use it properly, import the BOM **inside `dependencyManagement`** with **`<type>pom</type>` and `<scope>import</scope>`**, then declare the exact artifacts needed under `<dependencies>`.

A project can combine a parent POM, multiple BOMs, and explicit dependency management. When conflicts arise, do not rely on guesswork: inspect the **effective POM**, **dependency tree**, test results, and real runtime.

## 18. References

- [Apache Maven — Introduction to the Dependency Mechanism, Importing Dependencies](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html#importing-dependencies)
- [Apache Maven — POM Reference, Dependency Management](https://maven.apache.org/pom.html#dependency-management)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Apache Maven Help Plugin](https://maven.apache.org/plugins/maven-help-plugin/plugin-info.html)
- [JUnit User Guide, Maven Build Support](https://junit.org/junit5/docs/current/user-guide/#running-tests-build-maven)
