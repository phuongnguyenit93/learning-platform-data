# Maven Exercise: Using a Library and Explaining the Dependency Tree

In this hands-on exercise, you will create a small Maven application using Jackson to convert order data between Java objects and JSON. After running the application, you will read the dependency tree to distinguish direct dependencies, transitive dependencies, versions managed by a BOM, and the versions Maven actually selects.

The exercise simulates how a consumer uses a library already published on Maven Central. You only declare the dependency that the application directly uses; Maven reads that library's POM and automatically resolves the required dependencies. The expected outcome is not just an application that runs, but also being able to explain why each artifact appears in the dependency tree.

## 1. Objectives and Deliverables

After the exercise, you will be able to:

1. Read the GAV of a library on Maven Central.
2. Declare a dependency and a BOM in `pom.xml`.
3. Use an external library in Java code.
4. Run the application with Maven.
5. Use `dependency:tree` to distinguish direct and transitive dependencies.
6. Explain scope, version mediation, and the role of `dependencyManagement`.
7. Inspect dependencies with `dependency:analyze`.
8. Verify that the project can resolve dependencies from a fresh Maven local repository.

**Required deliverables:** a runnable Maven project, the `pom.xml` file, the Java class using Jackson, the dependency tree record, and answers to the analysis section at the end of the lesson.

## 2. Environment Setup

Requirements:

- JDK 17 or higher.
- Apache Maven 3.9.x or higher, or Maven Wrapper.
- Connectivity to Maven Central during the first dependency resolution.
- An editor or IDE with Java and Maven support.

Check the environment:

~~~bash
java -version
mvn -version
~~~

If the project already has a Maven Wrapper, use `./mvnw` on Linux/macOS or `mvnw.cmd` on Windows instead of `mvn`. The wrapper helps the team standardize the Maven version between developer machines and CI.

The exercise uses fixed versions for reproducible results:

| Component | Coordinate or Version |
|---|---|
| Java | 17 |
| Jackson BOM | `com.fasterxml.jackson:jackson-bom:pom:2.17.0` |
| Jackson Databind | `com.fasterxml.jackson.core:jackson-databind:2.17.0` |
| Maven Compiler Plugin | `3.13.0` |
| Exec Maven Plugin | `3.3.0` |
| Maven Dependency Plugin | `3.11.0` |

The versions above are a lab version set, not an upgrade recommendation for every project. When applying to a real product, check supported versions, security advisories, compatibility, and your organization's dependency policy.

## 3. Reading the GAV and Understanding the Library to Use

The main library in this exercise is Jackson Databind.

| Field | Value |
|---|---|
| `groupId` | `com.fasterxml.jackson.core` |
| `artifactId` | `jackson-databind` |
| `version` | `2.17.0` |
| `packaging/type` | `jar` |
| GAV | `com.fasterxml.jackson.core:jackson-databind:2.17.0` |

Jackson Databind provides `ObjectMapper` to convert between Java objects and JSON. The library's POM also declares other dependencies, including Jackson Core and Jackson Annotations. When Maven resolves dependencies, these dependencies will appear in the dependency tree even though you did not declare each library in the consumer project.

You can open the artifact's public POM to see the metadata and dependencies published by the publisher:

~~~text
https://repo.maven.apache.org/maven2/com/fasterxml/jackson/core/jackson-databind/2.17.0/jackson-databind-2.17.0.pom
~~~

Maven Central is Maven's default repository. For this basic project, you do not need to add a `<repositories>` block pointing to Central in the POM.

### 3.1. Distinguishing the Main Library and the BOM

The exercise uses two types of artifacts:

- `jackson-databind` is the dependency directly used by application code.
- `jackson-bom` is a POM that manages the versions of Jackson modules.

The BOM is imported in `dependencyManagement`. It helps Jackson modules use a compatible set of versions. A BOM does not automatically put all Jackson modules onto the classpath; the project must still declare the dependencies it actually needs in `<dependencies>`.

## 4. Creating the Project Structure

Create the `maven-central-consumer-lab` directory with the structure:

~~~text
maven-central-consumer-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

The project has its own GAV so Maven identifies the consumer project:

- `groupId`: `org.example.training`
- `artifactId`: `maven-central-consumer-lab`
- `version`: `1.0.0`

This is the coordinate of the practice application, distinct from the Jackson coordinate that the application uses.

## 5. Declaring Dependencies and BOM in pom.xml

Create the `pom.xml` file:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>maven-central-consumer-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Maven Central Consumer Lab</name>
    <description>Practice resolving and using a library from Maven Central.</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <jackson.version>2.17.0</jackson.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>${jackson.version}</version>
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
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
                <configuration>
                    <mainClass>org.example.App</mainClass>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.11.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Pay attention to three places:

- `jackson.version` keeps the BOM version in one place.
- `dependencyManagement` imports the BOM to manage versions.
- `dependencies` declares `jackson-databind` because the source code directly uses `ObjectMapper`.

You do not need to add `jackson-core` and `jackson-annotations` separately at the initial step. They are resolved from the Jackson Databind POM.

### 5.1. Why Doesn't the Jackson Dependency Have a Version Tag?

When Maven processes the `jackson-databind` dependency, it looks for corresponding management information in `dependencyManagement`. The BOM already provides version `2.17.0`, so the dependency can omit the `<version>` tag.

If you remove the BOM import while still omitting the version on the dependency, Maven will report a missing version. A BOM only manages versions; it does not automatically declare Jackson Databind as a project dependency.

## 6. Writing Java Code Using the Library

Create the file `src/main/java/org/example/App.java`:

~~~java
package org.example;

import com.fasterxml.jackson.databind.ObjectMapper;

public class App {

    public record Order(String id, String status, long amount) {
    }

    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();

        Order order = new Order("ORD-2026-001", "CREATED", 125000L);

        String json = mapper.writeValueAsString(order);
        System.out.println("JSON: " + json);

        Order restored = mapper.readValue(json, Order.class);
        System.out.printf(
            "Restored: id=%s, status=%s, amount=%d%n",
            restored.id(),
            restored.status(),
            restored.amount()
        );
    }
}
~~~

This code uses `ObjectMapper` from `jackson-databind` to:

1. Convert a Java record into JSON.
2. Read the JSON back into a Java record.
3. Print the result to confirm the data after deserialization.

Because `ObjectMapper` appears directly in the source code, `jackson-databind` is a direct dependency of the project. You should not rely on another dependency accidentally pulling Jackson into the dependency tree.

## 7. Building and Running the Application

Open a terminal in the `maven-central-consumer-lab` directory and run:

~~~bash
mvn clean compile exec:java
~~~

On the first run, Maven will download plugins and artifacts not yet present in the local repository. Subsequent runs can use the cache in `~/.m2/repository`.

Expected main output:

~~~text
JSON: {"id":"ORD-2026-001","status":"CREATED","amount":125000}
Restored: id=ORD-2026-001, status=CREATED, amount=125000
~~~

The order or formatting of Maven logs may vary by operating system and Maven version. The two application output lines should show the generated JSON and the restored object.

If the build fails:

- Check the JDK with `mvn -version`.
- Check that the POM file is named correctly and located in the current directory.
- Check Maven Central connectivity or mirrors in Maven settings.
- Check the logs to see whether the error is in compiling, dependency resolution, or plugin resolution.
- Do not add random dependencies to mask an undiagnosed resolution error.

## 8. Printing the Dependency Tree with dependency:tree

Run the command:

~~~bash
mvn dependency:tree
~~~

With the configuration in this exercise, the Jackson portion of the tree is expected to look like:

~~~text
org.example.training:maven-central-consumer-lab:jar:1.0.0
\- com.fasterxml.jackson.core:jackson-databind:jar:2.17.0:compile
   +- com.fasterxml.jackson.core:jackson-annotations:jar:2.17.0:compile
   \- com.fasterxml.jackson.core:jackson-core:jar:2.17.0:compile
~~~

How to read it:

- The first line is the consumer project being built.
- `jackson-databind` is a direct dependency declared by the consumer's POM.
- `jackson-annotations` and `jackson-core` are transitive dependencies pulled in from the Jackson Databind POM.
- `compile` is the effective scope in the dependency tree.

The `+-` and `\-` markers indicate child branches. Indentation levels indicate parent-child relationships. If the tree includes plugin dependencies or other logs, distinguish them from project dependencies: `dependency:tree` displays the project's dependency graph, not all internal Maven plugin dependencies.

### 8.1. Filtering Only Jackson Artifacts

Run:

~~~bash
mvn dependency:tree "-Dincludes=com.fasterxml.jackson.core:*"
~~~

This filter helps focus on artifacts belonging to the `com.fasterxml.jackson.core` group. When a project has dozens of dependencies, filtering by groupId or GAV makes the tree easier to read.

### 8.2. Displaying Nodes Omitted Due to Version Conflicts

Run:

~~~bash
mvn dependency:tree -Dverbose
~~~

By default, the tree mainly shows selected dependencies. With `-Dverbose`, Maven also shows nodes omitted during mediation, helping explain why a version was not used.

When reading the output, look for information such as:

- The version requested by each branch.
- The version actually selected.
- Nodes omitted because another version was chosen.
- The scope of the dependency after Maven calculates it.

### 8.3. Saving the Tree for Reporting

Run:

~~~bash
mvn dependency:tree -DoutputFile=target/dependency-tree.txt
~~~

Or export JSON with Maven Dependency Plugin 3.7.0 or higher:

~~~bash
mvn dependency:tree -DoutputType=json -DoutputFile=target/dependency-tree.json
~~~

JSON is useful when feeding the dependency graph into analysis tools or saving it as evidence for release review. In this exercise, the plugin is pinned at version `3.11.0`, which supports JSON output.

## 9. Explaining the Role of the BOM in the Dependency Tree

The `jackson-bom` BOM is imported in `dependencyManagement`, but does not appear as a runtime library beneath the project. It is a version-management POM.

Distinguish between:

| Declaration | Effect |
|---|---|
| `<dependencyManagement>` | Manages version/scope for a dependency when it is declared |
| `<dependencies>` | Actually adds the dependency to the project |
| BOM import | Brings version management rules from the BOM POM into the project |
| Transitive dependency | A dependency declared in another dependency's POM and resolved onward by Maven |

For example, the BOM manages the version of `jackson-core`, but if no dependency requires `jackson-core`, the BOM does not automatically download that artifact onto the classpath.

This is why the dependency tree shows `jackson-databind`, `jackson-annotations`, and `jackson-core`, but does not show a `jackson-bom` node as a runtime dependency.

### 9.1. Inspecting the Effective POM

Run:

~~~bash
mvn help:effective-pom -Doutput=target/effective-pom.xml
~~~

Open `target/effective-pom.xml`, and look for `jackson-databind` and `jackson-bom`. You can view the managed versions after Maven merges the POM and dependency management.

The effective POM helps explain the final Maven configuration. The dependency tree shows the actual resolved graph. The two outputs complement each other rather than replacing one another.

## 10. Practicing Controlled Version Mediation

Now create a version conflict to observe how Maven selects a dependency.

In `<dependencies>`, temporarily add a direct dependency after `jackson-databind`:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.core</groupId>
    <artifactId>jackson-core</artifactId>
    <version>2.16.1</version>
</dependency>
~~~

Then run:

~~~bash
mvn dependency:tree -Dverbose "-Dincludes=com.fasterxml.jackson.core:jackson-core"
~~~

Observe the directly declared version and the `jackson-core` version requested by `jackson-databind`. A direct dependency is closer to the consumer project than a transitive dependency; a directly declared version can win over a version in a deeper branch.

This can cause Jackson modules to no longer share the same version, so this is an experiment to understand mediation, not a recommended configuration.

**Restore the POM:** remove the `jackson-core:2.16.1` dependency you just added, keeping the BOM managing all Jackson modules at the same version. Re-run `mvn dependency:tree -Dverbose` to confirm the tree returns to its original state.

Question to answer: why can adding a direct dependency change the version Maven selects even when a BOM has been imported?

## 11. Analyzing Declared and Used Dependencies

Run:

~~~bash
mvn dependency:analyze
~~~

This goal analyzes bytecode to find:

- Dependencies that are declared and used.
- Dependencies that are used but not directly declared.
- Dependencies that are declared but not directly used.

In this exercise, `jackson-databind` should be identified as a declared and used dependency because the source code calls `ObjectMapper`.

Analysis results are not an absolute conclusion. The bytecode analyzer may fail to accurately detect dependencies loaded via reflection, service loaders, annotation processing, generated code, or dynamically constructed class names. Review warnings before removing any dependency.

If project code directly uses a class from a transitive dependency, declare that dependency directly. This keeps the POM accurately reflecting project needs and prevents the build from breaking if a downstream dependency changes its POM in a later release.

## 12. Verifying Dependencies with a Fresh Local Repository

A build can succeed thanks to artifacts already present in `~/.m2/repository`. To test whether Maven can download dependencies from the public repository, use a temporary local repository.

Run from the project directory:

~~~bash
mvn -Dmaven.repo.local=target/clean-m2-repository clean compile exec:java
~~~

Maven will resolve plugins and dependencies into `target/clean-m2-repository`. This run may take longer because the cache is empty.

If the command succeeds, you have verified that the project does not depend on Jackson artifacts manually installed in the default local repository.

Do not run `mvn install:install-file` to manually install a JAR into the new repository before this test. Doing so masks POM or transitive dependency errors.

### 12.1. Distinguishing Dependency Resolution Errors and Plugin Resolution Errors

- If an error occurs while downloading `jackson-databind`, `jackson-core`, or `jackson-annotations`, check the GAV, repository, mirror, and network.
- If an error occurs while downloading `maven-compiler-plugin` or `exec-maven-plugin`, it is a build plugin resolution error.
- If the error is in `maven-dependency-plugin`, the dependency analysis command could not run because the plugin was not resolved.
- If compilation succeeds but the application throws `ClassNotFoundException`, check the runtime classpath and scope.

Build plugins and project dependencies are both downloaded by Maven from repositories, but they belong to two different groups in configuration and diagnosis.

## 13. Quick Diagnostic Table

| Symptom | Common Cause | How to Check |
|---|---|---|
| `dependencies.dependency.version is missing` | Dependency has no version and is not managed by a BOM/parent | Check dependencyManagement and GAV |
| `package ... does not exist` | Compile dependency is missing or scope is unsuitable | Check POM and compile tree |
| `ClassNotFoundException` | Runtime dependency is missing from the classpath | Inspect runtime tree and how the app is run |
| `NoSuchMethodError` | Selected version is incompatible with running bytecode | Run `dependency:tree -Dverbose` |
| Maven cannot download artifact | Network, mirror, or wrong coordinate | Check public POM URL and Maven settings |
| Tree has no BOM node | A BOM only manages versions, not a runtime dependency | Check `dependencyManagement` and `effective-pom` |
| Tree shows multiple versions | Different branches request different versions | Use `-Dverbose`, check nearest definition |
| `dependency:analyze` reports undeclared dependency | Source uses a class from a transitive dependency not declared directly in POM | Confirm imports and add direct dependency if needed |
| Developer machine builds but clean local repo fails | Build relies on cache or manually installed artifact | Run with a new `-Dmaven.repo.local` |
| `BUILD SUCCESS` but application does not run | Missing runtime dependency or wrong execution classpath | Check runtime tree and execution command |

## 14. Submissions and Evaluation Criteria

Submit the following deliverables:

1. `pom.xml` configured with the BOM and Jackson dependency.
2. `src/main/java/org/example/App.java`.
3. Output of `mvn clean compile exec:java`.
4. `target/dependency-tree.txt` file.
5. Explanation of the direct dependency and the two transitive dependencies of Jackson Databind.
6. Output of `mvn dependency:tree -Dverbose` during the version conflict experiment.
7. Result of running with a fresh local repository.
8. Answers to the analysis questions.

Evaluation rubric:

| Criterion | Points |
|---|---:|
| Correctly declaring GAV, BOM, and dependency | 20 |
| Serialize/deserialize application runs successfully | 20 |
| Accurately reading direct and transitive dependencies | 20 |
| Explaining BOM, scope, and version mediation | 20 |
| Running dependency analysis and verifying with a fresh local repository | 20 |
| **Total** | **100** |

## 15. Self-Check Questions

1. What is the GAV of Jackson Databind in this exercise?
2. Why does the project declare `jackson-databind` without needing to declare `jackson-core` separately at first?
3. Where does `jackson-bom` appear in the POM and what is its role?
4. Why does importing a BOM not automatically add every Jackson artifact to the classpath?
5. In the dependency tree, what does indentation represent?
6. How does `compile` differ from `runtime`?
7. What information does `-Dverbose` help find about version conflicts?
8. When should you directly declare a dependency that already appears transitively?
9. Why might `dependency:analyze` produce warnings that require manual review?
10. What type of issue does testing with a fresh `-Dmaven.repo.local` help detect?

**Explanation requirement:** do not merely copy Maven output. For each dependency in the tree, clearly state whether it is declared directly or pulled in transitively, where its version comes from, and how its scope affects the classpath.

## Official References

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — transitive dependencies, scope, BOM, dependency management, and mediation.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — displaying the dependency tree, filtering, and JSON export.
- [Apache Maven Dependency Plugin — Usage](https://maven.apache.org/plugins/maven-dependency-plugin/usage.html) — dependency:analyze, dependency:tree, and related goals.
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html) — pinning build plugin versions to improve reproducibility.
- [Jackson BOM](https://github.com/FasterXML/jackson-bom) — BOM managing versions for Jackson modules.
- [Jackson Databind 2.17.0 POM](https://repo.maven.apache.org/maven2/com/fasterxml/jackson/core/jackson-databind/2.17.0/jackson-databind-2.17.0.pom) — public POM and published dependencies of the lab artifact.
