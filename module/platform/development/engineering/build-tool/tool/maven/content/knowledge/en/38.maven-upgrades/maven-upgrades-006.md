# POM Model `4.0.0`, Model `4.1.0`, and Compatibility Boundaries When Upgrading Maven

## 1. Objectives and Core Conclusion

`<modelVersion>` in `pom.xml` is the **POM data model version** Maven uses to parse, validate, and construct the project model. It is **not** the running Maven CLI version, Java version, artifact version, or Maven Compiler Plugin version.

Two key values when moving from Maven 3 to Maven 4:

- **`4.0.0`**: the POM model used long-term by Maven 3; **Maven 4 continues to understand and build** projects using this model.
- **`4.1.0`**: the build POM model adding new capabilities in Maven 4, such as `<subprojects>`, `root="true"`, inference of parent info and dependency versions between subprojects, `packaging=bom`, and more flexible source roots. **Maven 3 is not designed to build a model `4.1.0` source POM**.

Why did Maven 4 introduce `4.1.0` while still protecting `4.0.0`? Because millions of artifacts, IDEs, repository managers, and other build tools need to read the **POM published alongside an artifact**. Maven 4 separates the **build POM** (in source control, driving the build) from the **consumer POM** (metadata for dependency consumers). The consumer POM is generated to preserve artifact usability by tools that do not yet understand the new source model; however, you must **inspect the actual published POM** and active conversion behavior rather than assuming every `4.1.0` configuration converts automatically.

This lesson covers:

1. Comparing model `4.0.0` and `4.1.0` across **syntax, runtime, and compatibility scope**.
2. A **complete** Maven POM model `4.0.0` and Java 17/JUnit 5 project to verify Maven 3 and Maven 4.
3. A **Maven 4 multi-project model `4.1.0`** with root, `api`, `app`, Java 17 code, tests, and expected output.
4. Explaining consumer POM, flattening, BOM, parent/subprojects inference, `sources` roots, profiles, and publishing caveats.
5. Staged migration, test matrix, verification commands, common errors, and a release checklist.

**Upgrade rule:** do not change `<modelVersion>` merely because you upgraded the Maven executable. Test Maven 4 **with your existing `4.0.0` source POM first**, and switch to `4.1.0` only when you genuinely need new features and accept requiring Maven 4 for **anyone building from source**.

## 2. Separate Four Kinds of "Version" Before Diagnosing

A POM may contain:

```xml
<modelVersion>4.0.0</modelVersion>
<groupId>dev.example</groupId>
<artifactId>library</artifactId>
<version>1.2.0</version>
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Read each meaning accurately:

| Field | Example Value | What Does It Govern? |
| --- | --- | --- |
| Maven executable | Maven 3.9.x / Maven 4.x | Build program, Maven core/resolver/lifecycle |
| POM model | `4.0.0` or `4.1.0` | Build POM schema and semantics |
| Artifact version | `1.2.0` | GAV version published to Maven repositories |
| Java compiler release | `17` | Language/API/class-file target at compile time |

**Myth:** "Running Maven 4 means I must write `<modelVersion>4.1.0</modelVersion>`." False. Maven 4 still supports POM model `4.0.0`; only **features belonging to the new model** require `4.1.0`.

Another myth: model `4.1.0` is **not** a "Maven 4.1.0 executable". It is a **POM schema version**. Those features are documented for Maven 4.0.x; the Maven CLI version must be checked separately via `mvn -version`.

### 2.1. Which Java Does Maven 4 Require?

Apache Maven 4 requires **Java 17 to run Maven**. This requirement applies to the Maven process, and does not necessarily require **the project's source code** to use Java 17. Properly configured Compiler Plugin/Toolchains can still compile source targeting earlier Java versions.

Example:

```text
Maven core JVM: Java 17+
Project compiler --release: 11
Application runtime target: Java 11
```

This configuration can be valid if the actual compiler/plugin/JDK supports release 11 and app dependencies are Java 11-compatible. Conversely, Maven 3 running on JDK 17 can also compile Java 17 seamlessly.

### 2.2. XML Namespace and XSD Must Match the Model

Model 4.0.0:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    ...
</project>
```

Model 4.1.0:

```xml
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0
                             https://maven.apache.org/xsd/maven-4.1.0.xsd">
    <modelVersion>4.1.0</modelVersion>
    ...
</project>
```

`...` in both snippets represents **omitted POM sections**, **not literal runnable XML**. In a runnable POM, replace it with valid GAV and configuration; see the hands-on sections below. Never change only `<modelVersion>` while leaving the old namespace/XSD and assume the new model migration is complete.

## 3. Basic Compatibility Matrix

| Maven Build Executable | Source Build POM `4.0.0` | Source Build POM `4.1.0` |
| --- | --- | --- |
| Maven 3.9.x | **Yes**, if plugins/JDK fit | **No**: new model is outside Maven 3's scope |
| Maven 4.x | **Yes**, with compatibility-verified plugins/configuration | **Yes**, with Maven 4 supporting features and plugins |

This matrix addresses only **direct building from the source POM**; it does **not** guarantee deployed artifacts already produce a valid consumer POM.

A second matrix is equally important:

| Artifact Producer | POM Pushed to Repository | Consumer |
| --- | --- | --- |
| Maven 3 + POM `4.0.0` | Standard model `4.0.0` POM | Maven 3, Maven 4, compatible Gradle/IDEs |
| Maven 4 + build POM `4.0.0` | Consumer POM per Maven 4 mechanism/flags | Must test real consumer |
| Maven 4 + build POM `4.1.0` | Expected conversion to `4.0.0`-compatible consumer POM when feasible | **Must inspect published POM**, especially new parent/BOM/profiles |
| Maven 3 reading source POM `4.1.0` directly | Not an artifact consumption scenario | **Not** supported |

**Separate two decisions:**

- **Build compatibility:** who can check out Git and run `mvn verify`?
- **Artifact consumption compatibility:** who can fetch the JAR/POM/GAV from a repository and compile/run?

Maven 4 is designed to support both needs, yet they **are not the same test**. Do not infer that Java/Gradle/Maven 3 consumers work solely because producer Maven 4 reported `BUILD SUCCESS`.

## 4. Why Does Maven Need Both Build POM and Consumer POM?

In Maven 3, the same `pom.xml` usually serves two roles:

1. **Build description:** source paths, plugins, profiles, test/reporting/repository configuration, parent/module structure.
2. **Consumer metadata:** GAV, scopes, transitive dependencies, BOM/version management, info needed to resolve the library.

When a project publishes an artifact, many tools need only the second part. Requiring every consumer to understand Maven 4's entire new build model would force the whole ecosystem to upgrade at once. Maven 4 allows the **source build POM to evolve** while the **consumer POM is converted** to a model older tools can read.

Diagram:

```text
Git source repository
        |
        v
pom.xml: build POM, can be model 4.1.0
        |
        v
Maven 4 builds effective model, resolves parent/subprojects
        |
        v
Compile / Test / Package
        |
        v
Convert metadata into consumer POM
        |
        v
Maven repository: JAR + published .pom
        |
        v
Maven 3 / Maven 4 / Gradle / IDE consumer
```

**Important:** this is an architectural diagram, not a statement that all Maven 4 versions/configs enable **full flattening** by default.

### 4.1. Conversion Differs from Flattening

Two concepts often conflated:

- **Model conversion:** Maven 4 generates a consumer-facing POM, attempting to target model `4.0.0` to protect compatibility.
- **Flattening:** trimming/removing build-only info and resolving inheritance/BOM dependencies so consumers do not have to read the entire source build structure; activation and depth depend on Maven version/options.

Official Maven 4 docs document the user property:

```text
-Dmaven.consumer.pom.flatten=true
```

to request a **flattened consumer POM**; flattening may **not be enabled by default** depending on the Maven 4 version used. Therefore, do not state "Maven 4 **always** strips parents, plugin configuration, and all properties from deployed POMs".

What is accurate is **reading the actual POM after install/staging** and confirming **model version, parent, dependency scopes, BOM imports, version expressions, and plugins** against consumer requirements. For POM artifacts with `<packaging>pom</packaging>` (parent/aggregator), preserving build information has exceptions compared to JAR libraries.

### 4.2. Limits of Unconvertible Features

Some Maven 4 model `4.1.0` features may **not be expressible in `4.0.0`** in all cases (such as certain conditional profile configs). Maven may warn or retain the new model in the consumer POM, rendering older Maven 3/Gradle/IDEs unable to read it.

Specifically inspect:

- `packaging=pom` artifacts used as **parents** by consumers.
- BOM POMs and new classifier/type/version semantics.
- Profile activations using new condition/packaging logic.
- Extension configuration or source declarations hard to convert.
- Any generated consumer POM that still contains `<modelVersion>4.1.0</modelVersion>`.

**Never assume conversion succeeded merely because a `.pom` file exists.**

## 5. Practice A — A Model `4.0.0` Project That Runs on Maven 3

This project serves as the **baseline** before evaluating Maven 4:

```text
model40-lab/
├── pom.xml
└── src/
    ├── main/java/demo/model40/
    │   ├── TextLabel.java
    │   └── App.java
    └── test/java/demo/model40/
        └── TextLabelTest.java
```

Goals:

- Use standard model `4.0.0`.
- Target Java 17 so code compiles on Maven 3/JDK 17 and Maven 4/JDK 17+.
- Include Maven Compiler/Surefire plugins and JUnit Jupiter 5.
- Have **3 real unit tests** and exact Java output.
- Compare the same source POM across two Maven executables without editing `modelVersion` to swap tools.

### 5.1. Complete Model `4.0.0` POM

File `model40-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.model40</groupId>
    <artifactId>model40-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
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

**Note:** plugin versions here are pinned for example comparison, **not claimed to be the newest plugin set for Maven 4**. Per the upgrade guide, update first to the latest Maven 3-compatible plugin set suitable for your project, then assess plugin version needs specifically for Maven 4.

### 5.2. Java 17 Source: `TextLabel.java`

File `src/main/java/demo/model40/TextLabel.java`:

```java
package demo.model40;

import java.util.Locale;

public final class TextLabel {
    private TextLabel() {
    }

    public static String format(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("input required");
        }
        return "MODEL 4.0.0 | "
                + input.strip().toUpperCase(Locale.ROOT);
    }
}
```

`String.isBlank()` and `String.strip()` are from Java 11+, available on Java 17. `Locale.ROOT` keeps uppercase stable across locales. This source **uses no Maven-specific APIs**, testing only the Java compiler and test lifecycle.

### 5.3. `App.java` and Stdout

File `src/main/java/demo/model40/App.java`:

```java
package demo.model40;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(TextLabel.format(" Maven "));
    }
}
```

After compiling, run:

```bash
java -cp target/classes demo.model40.App
```

Because the app uses only the Java standard library, no external runtime dependency is needed. **Exact single-line** stdout:

```text
MODEL 4.0.0 | MAVEN
```

### 5.4. JUnit Jupiter Unit Tests

File `src/test/java/demo/model40/TextLabelTest.java`:

```java
package demo.model40;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TextLabelTest {

    @Test
    void normalizesInput() {
        assertEquals("MODEL 4.0.0 | MAVEN",
                TextLabel.format(" Maven "));
    }

    @Test
    void rejectsBlank() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> TextLabel.format("  "));
        assertEquals("input required", error.getMessage());
    }

    @Test
    void rejectsNull() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> TextLabel.format(null));
        assertEquals("input required", error.getMessage());
    }
}
```

**Three tests** verify formatting and validation, not Maven model changes. Test counts prevent a Maven test run from being silently skipped yet considered equivalent.

### 5.5. Running with Maven 3

With Maven 3.9.x on PATH, JDK 17, and network/mirror access:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes demo.model40.App
```

Expected Maven Surefire output:

```text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
```

And main stdout:

```text
MODEL 4.0.0 | MAVEN
```

Expected JAR afterward:

```text
target/model40-lab-1.0.0.jar
```

These lines are **expected practice results**, not output from running Maven in the current environment.

### 5.6. Running the Same POM with Maven 4

Do not edit `pom.xml`. Use a pinned, organization-approved Maven 4 distribution via a separate Maven Wrapper or installed Maven 4 executable. For example, when the CLI points to Maven 4:

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/classes demo.model40.App
```

**Compare the same source commit, Java compiler release, JUnit test count, JAR contents, and stdout.** If Maven 4 fails, do not rush to change `<modelVersion>4.0.0</modelVersion>` to `4.1.0`; read the Maven 4 validation/plugin compatibility error and fix the POM in a Maven 3-compatible way first if possible.

One machine cannot use the same `mvn` command to prove both versions **unless** the operator actually swaps the Maven executable/Wrapper between runs and records `mvn -version`. The tool name alone is not version proof.

## 6. Practice B — A Maven 4-Only Model `4.1.0` Project

Once Maven 4 builds the baseline, move to **a separate project** to demonstrate POM 4.1.0 features. Do not modify the baseline POM because the two exercises have different goals.

Maven 4 multi-project structure:

```text
model41-lab/
├── pom.xml
├── api/
│   ├── pom.xml
│   └── src/main/java/demo/model41/api/Salutation.java
└── app/
    ├── pom.xml
    ├── src/main/java/demo/model41/app/Application.java
    └── src/test/java/demo/model41/app/ApplicationTest.java
```

- Root `pom.xml`: `modelVersion=4.1.0`, `root="true"`, `packaging=pom`, declares `<subprojects>`.
- `api/pom.xml`: `modelVersion=4.1.0`, `<parent/>`, artifactId `api`.
- `app/pom.xml`: `modelVersion=4.1.0`, `<parent/>`, dependency on `api` **without a version**, JUnit tests.
- `api`: exposes public class `Salutation`.
- `app`: calls `Salutation` and has **3 tests**, verifying the Reactor resolves versions properly in a multi-project setup.

**You must use Maven 4 supporting model 4.1.0** and Java 17+ to build this project. Maven 3 **is not a valid executable** for this project.

## 7. Complete Model `4.1.0` Root POM

File `model41-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0
                             https://maven.apache.org/xsd/maven-4.1.0.xsd"
         root="true">
    <modelVersion>4.1.0</modelVersion>

    <groupId>demo.model41</groupId>
    <artifactId>model41-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <subprojects>
        <subproject>api</subproject>
        <subproject>app</subproject>
    </subprojects>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.3.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.2.5</version>
                    <configuration>
                        <failIfNoTests>true</failIfNoTests>
                    </configuration>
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

### 7.1. Why Does Root Have `root="true"`?

In model 4.1.0, `root` is an **attribute on `<project>`**, not a `<root>` element inside the POM. It marks the directory containing the root POM, helping Maven identify the project root and related properties.

Treat:

```xml
<project ... root="true">
```

as a **syntax-illustration fragment**, not standalone project XML.

Another root discovery method is placing a `.mvn` directory in the root, which also suits several Maven 3 workflows. **Setting `root="true"` belongs to model 4.1.0**; do not paste this attribute into a Maven 3 model 4.0.0 POM expecting Maven 3 to understand it.

### 7.2. Why Does `<subprojects>` Replace `<modules>`?

Maven 4 changed terminology to avoid confusion with Java JPMS modules. In model 4.1.0, `<subprojects>` is the new declaration corresponding to `<modules>`, while `<modules>` is kept for compatibility but deprecated.

Two forms:

```xml
<!-- Maven 3 / POM 4.0.0 -->
<modules>
    <module>api</module>
    <module>app</module>
</modules>
```

```xml
<!-- Maven 4 / POM 4.1.0 -->
<subprojects>
    <subproject>api</subproject>
    <subproject>app</subproject>
</subprojects>
```

These are **comparative POM snippets**; do not declare both lists just to "support two Maven eras" without understanding aggregation and plugin behavior. If you **need** Maven 3 to build the same source, keep model 4.0.0 and `<modules>`.

### 7.3. Does `pluginManagement` Automatically Run Tests?

Root uses `<pluginManagement>` to standardize plugin versions/configs for children. Since `api` and `app` have `jar` packaging, the default lifecycle already includes compile/test/package bindings; `pluginManagement` supplies the appropriate versions/configs for those plugins.

For **custom goals outside the default lifecycle**, `<pluginManagement>` alone **does not execute the goal**; you must declare the plugin execution under `<build><plugins>` or invoke the goal explicitly. Do not confuse this rule with a Java JAR project's default lifecycle bindings.

## 8. Child `api/pom.xml` with Parent Inference

File `model41-lab/api/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0
                             https://maven.apache.org/xsd/maven-4.1.0.xsd">
    <modelVersion>4.1.0</modelVersion>

    <parent/>
    <artifactId>api</artifactId>
    <packaging>jar</packaging>
</project>
```

`<parent/>` is new shorthand in Maven 4 model 4.1.0: Maven looks at the **relative parent POM on disk** (defaulting to the parent directory) to infer `groupId`, `artifactId`, and `version`. In the sample layout, the parent directory `model41-lab` contains the root `pom.xml`.

This is a **source build POM**. When artifact `api` is published, the consumer POM must contain enough metadata so consumers do not need the same source directory or an unresolvable `<parent/>`.

### 8.1. With Maven 3, Explicit Parent Coordinates Are Required

In **model 4.0.0**, the equivalent block must include all fields:

```xml
<parent>
    <groupId>demo.model41</groupId>
    <artifactId>model41-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

This is a **POM snippet** illustrating the difference. Maven 3 does not infer the full parent GAV from `<parent/>` in the new model 4.1.0 way.

For both Maven 3 and Maven 4, **do not forget the difference between parent and aggregator**: declaring subprojects/modules in root organizes the Reactor; `<parent>` in a child defines inheritance. They are related, not identical.

## 9. Java API Module: `Salutation.java`

File `model41-lab/api/src/main/java/demo/model41/api/Salutation.java`:

```java
package demo.model41.api;

public final class Salutation {
    private Salutation() {
    }

    public static String make(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name required");
        }
        return "MAVEN4 | Hello, " + name.strip() + "!";
    }
}
```

The class uses only the Java standard library and Java 17 target. Public API `make(String)` serves as the dependency contract for the `app` module.

Example:

```java
Salutation.make(" Team ")
```

returns:

```text
MAVEN4 | Hello, Team!
```

This is an **illustrative expression**, not a complete runnable Java program. `Application.java` below provides a runnable `main`.

## 10. Child `app/pom.xml` with Dependency Version Inference

File `model41-lab/app/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0
                             https://maven.apache.org/xsd/maven-4.1.0.xsd">
    <modelVersion>4.1.0</modelVersion>

    <parent/>
    <artifactId>app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>demo.model41</groupId>
            <artifactId>api</artifactId>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

There are **two distinct reasons** why dependencies without `<version>` are valid in this example:

1. `demo.model41:api` is a **dependency on a project in the same multi-project setup**, so model 4.1.0/Maven 4 infers its version from the project's own graph.
2. `org.junit.jupiter:junit-jupiter` is a **third-party dependency**, whose version `5.10.2` is managed in the parent's `<dependencyManagement>`.

Do not conclude from this example that **every dependency from the Internet can omit its version** in Maven 4. If an artifact is outside the project graph and has no version management, third-party GAVs still require a version for the resolver.

### 10.1. Why `<subprojects>` Alone Is Not Enough to Use Classes from `api`

Root `<subprojects>` only aggregates projects; **it does not automatically add `api` to `app`'s compile classpath**. `app/pom.xml` still must declare `<dependency>` on `demo.model41:api`. The new syntax enables **version inference**, not eliminating dependency declarations.

If `Application.java` imports `demo.model41.api.Salutation` and you remove this dependency, the compiler can fail with `package demo.model41.api does not exist`.

### 10.2. Inference Depends on Layout/Source Graph

`<parent/>` and version inference read the project layout **inside the checkout/graph built by Maven 4**. Running `mvn -f app/pom.xml` after copying only the `app` folder to another machine may lack the context to infer parent/sibling coordinates.

Therefore, migrating to concise syntax must be paired with verifying **how IDEs/CI check out the repository, select root, use `-f`/`-pl`, and publish the consumer POM**. Never assume a child source POM can build completely standalone merely because it is shorter.

## 11. Java 17 App and JUnit 5

File `model41-lab/app/src/main/java/demo/model41/app/Application.java`:

```java
package demo.model41.app;

import demo.model41.api.Salutation;

public final class Application {
    private Application() {
    }

    public static String message() {
        return Salutation.make(" Team ");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

File `model41-lab/app/src/test/java/demo/model41/app/ApplicationTest.java`:

```java
package demo.model41.app;

import demo.model41.api.Salutation;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ApplicationTest {

    @Test
    void callsSiblingApi() {
        assertEquals("MAVEN4 | Hello, Team!",
                Application.message());
    }

    @Test
    void trimsName() {
        assertEquals("MAVEN4 | Hello, Alice!",
                Salutation.make(" Alice "));
    }

    @Test
    void rejectsBlankName() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> Salutation.make(" "));
        assertEquals("name required", error.getMessage());
    }
}
```

**Three JUnit methods** in the `app` module. The root project and `api` module have no tests of their own in this lesson; do not set `failIfNoTests=true` **at root across all subprojects** and accidentally cause root/`api` to fail for having no tests. The QA goal is verifying `app` runs all three tests while the other projects compile/package appropriately.

### 11.1. Expected `Main` Output

After Maven 4 builds the root successfully, running `Application.main` with plain `java` requires **both `app` classes and `api` classes** on the runtime classpath.

Linux/macOS:

```bash
java -cp "app/target/classes:api/target/classes" \
     demo.model41.app.Application
```

Windows PowerShell:

```powershell
java -cp 'app/target/classes;api/target/classes' demo.model41.app.Application
```

Java `Main` stdout:

```text
MAVEN4 | Hello, Team!
```

`:` and `;` are the Unix/Windows classpath separators respectively. This manual run checks post-build source outputs, **not deployed artifacts**; to test dependency consumption, run a separate test from a repository after install/staging.

## 12. Running Maven 4 Multi-Project and Reading Results

From `model41-lab`, using a **pinned Maven 4 executable**, not Maven 3:

```bash
mvn -version
mvn -B -ntp clean verify
```

Ensure `mvn -version` prints actual Maven 4 and Java runtime >= 17. Expectations:

- Maven reads root build POM `4.1.0`.
- Root declares two subprojects `api` and `app`.
- Children's parents are inferred from the root POM.
- Maven Reactor orders `api` before `app` because `app` depends on `api`.
- `app` compiles on a classpath containing the sibling project's API.
- Surefire in `app` runs **3 tests**, 0 failures/errors/skipped.
- Java packages produce JARs in each project per `jar` packaging.

Expected files:

```text
api/target/api-1.0.0-SNAPSHOT.jar
app/target/app-1.0.0-SNAPSHOT.jar
app/target/surefire-reports/TEST-demo.model41.app.ApplicationTest.xml
```

**These are expected results**, dependent on compatible plugin/Maven 4 versions. They have not been executed in this document's environment.

### 12.1. When Maven 3 Accidentally Runs a Model `4.1.0` Source POM

If CI uses Maven 3 after the root POM was switched to model 4.1.0, the build can fail immediately at **POM parsing/model validation**. That is not a missing Java library or source code bug.

Do not "fix" it by changing only `<modelVersion>4.1.0</modelVersion>` back to `4.0.0` while keeping `root`, `<subprojects>`, `<parent/>`, and versionless dependencies. Those new features must be **rewritten into Maven 3-compatible syntax** if returning to Maven 3.

### 12.2. If Maven 4 Cannot Find Child POMs

Check:

- Does `<subproject>api</subproject>` point to a directory containing `pom.xml`?
- Are `app` and `api` both under root matching the declared layout?
- Is `root="true"` on the root POM rather than mistakenly copied into a child?
- Does `app` depend on the exact `groupId:artifactId` of `api`?
- Were `<parent>`/`relativePath` altered, causing wrong parent inference?
- Did CI do a full checkout rather than a sparse checkout missing the parent?
- Did `-f`/working directory make Maven process a source POM without the project graph?

## 13. Comparing Maven 3 Explicit Parent vs Maven 4 Inferred Parent

In Maven 3 model `4.0.0`, a child project normally writes:

```xml
<parent>
    <groupId>demo.model41</groupId>
    <artifactId>model41-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

In Maven 4 model `4.1.0`, the same layout can use:

```xml
<parent/>
```

And a sibling dependency:

```xml
<dependency>
    <groupId>demo.model41</groupId>
    <artifactId>api</artifactId>
</dependency>
```

Maven 4 **infers the version from the sibling project graph**. In Maven 3, you must specify the dependency version explicitly or manage it with `<dependencyManagement>`.

The benefit of inference is less version synchronization across child POMs when bumping the project version. The operational risk is that **source POMs depend on Maven 4 and checkout layout**; tools reading POMs offline that do not understand model 4.1.0 may fail to import properly prior to building.

### 13.1. Inference Does Not Mean Maven Fetches Arbitrary Versions

Maven 4 inference identifies **the project's own dependencies within a multi-project setup**. It does not automatically pick the latest version from Maven Central for arbitrary third-party dependencies. Explicit GAV/version management, valid repositories, and release policies remain necessary.

### 13.2. `dependencyManagement` Does Not Add Dependencies Automatically

Even when the parent contains:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`app` must still declare JUnit in `<dependencies>` with `test` scope. `dependencyManagement` manages version/scope metadata for dependencies **that are used**; it does not inject a dependency as a direct library.

## 14. Core Maven Concepts Remain: Parent, Aggregator, Dependency

Several concepts **do not change** when moving from 4.0.0 to 4.1.0:

- **Parent POM**: inheritance, sharing plugin/dependency management.
- **Aggregator POM**: `<modules>` or `<subprojects>` list for the Reactor build.
- **Dependency**: classpath relationship between projects, with scope/type/optional/exclusion rules.
- **BOM**: version alignment configuration via dependency management.
- **Plugin**: code running build goals, managed in `<build><plugins>` or `<pluginManagement>`.
- **Local/remote repository**: resolving/publishing artifacts by GAV.
- **Lifecycle phases**: compile, test, package, verify, install, deploy — even though Maven 4 introduces changes/new phases.

Model changes simplify syntax and add features; **they do not eliminate the need for dependency graphs, test coverage, or plugin compatibility**.

## 15. `packaging=bom`: A Maven 4 Model `4.1.0` Feature

Maven 3 traditionally uses `packaging=pom` for both parent/aggregators and BOMs. Maven 4 adds `packaging=bom` in **build POM model 4.1.0** to distinguish the BOM role.

Example standalone BOM build POM:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0
                             https://maven.apache.org/xsd/maven-4.1.0.xsd">
    <modelVersion>4.1.0</modelVersion>

    <groupId>demo.model41</groupId>
    <artifactId>deps-bom</artifactId>
    <version>1.0.0</version>
    <packaging>bom</packaging>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.10.2</version>
            </dependency>
        </dependencies>
    </dependencyManagement>
</project>
```

This is a **standalone POM illustrating BOM packaging**, not a fourth file to drop into `model41-lab` and build in the same Reactor. It manages only the JUnit version, contains no JUnit JAR itself, and must not be treated as a Java runtime library artifact.

Maven 4 can emit a consumer POM formatted so older tools can import the BOM; **inspect published metadata** rather than assuming `packaging=bom` survives verbatim and Maven 3 understands it.

### 15.1. Consuming the BOM from a Maven 3 Consumer

Once the BOM is published with valid coordinates and a compatible consumer POM, a Maven 3 project can import it via:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>demo.model41</groupId>
            <artifactId>deps-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

This is a **Maven 3 consumer POM snippet**, which cannot run on its own until `demo.model41:deps-bom:1.0.0` is actually published. The consumer still needs a real `<dependency>` on `junit-jupiter` if source/tests use it.

**Maven 4's build-time BOM packaging** and **the BOM POM artifact consumed downstream** are two separate layers to verify. Do not put `<packaging>bom</packaging>` into a Maven 3 POM and claim Maven 3 supports it.

### 15.2. Do Not Arbitrarily Import a BOM from the Same Reactor

Maven 4 documentation notes limitations and warnings when importing a BOM from the **same Reactor**, because dependency management needs independently resolvable metadata. Use a BOM already published/staged in a proper repository or follow Maven 4's official strategy, especially when classifiers are involved. Never use a BOM to work around a circular dependency between parent and child.

## 16. Build Source Roots: From `sourceDirectory` to `sources`

In POM `4.0.0`, the classic approach:

```xml
<build>
    <sourceDirectory>src/main/java</sourceDirectory>
    <testSourceDirectory>src/test/java</testSourceDirectory>
</build>
```

In Maven 4 model `4.1.0`, the model adds `<sources>` supporting multiple source directories and scopes:

```xml
<build>
    <sources>
        <source>
            <scope>main</scope>
            <directory>src/main/java</directory>
        </source>
        <source>
            <scope>test</scope>
            <directory>src/test/java</directory>
        </source>
    </sources>
</build>
```

Both XML blocks are **schema-illustration fragments** and do not need to be added to the demo POMs since they already use the **default standard Maven directory layout**. Maven 4's new model can use `<sources>` for complex layouts, yet **plugins** must also support the corresponding semantics. Do not switch the whole project to a custom layout just because model 4.1.0 introduces a new element.

For projects needing a Maven 3-compatible source POM, do not use the new `<sources>`; keep the standard layout or Maven 3-compatible plugin mechanisms.

## 17. CI-Friendly `${revision}`, Version Inference, and Flatten Plugin

Recent Maven 3 releases already partially support CI-friendly versions like:

```xml
<version>${revision}</version>
```

with property `revision` supplied per Maven rules. However, published POMs or inter-module parent/dependency references can struggle if not fully resolved. Maven 3 projects may need Flatten Maven Plugin or an appropriate release strategy.

Maven 4 model 4.1.0 combines **sibling dependency version inference** and consumer POM generation to simplify many `${revision}` cases. That does not mean every use case or version expression transitions automatically if relying on custom plugins, profiles, dependency management, or publish pipelines.

### 17.1. When Upgrading a Large Multi-Project

Before converting all child POMs to `<parent/>`, you must:

1. Document root/GAV/snapshot/release policies.
2. Identify which child dependencies belong to the same project graph.
3. Verify `dependencyManagement` and versions of **external** libraries.
4. Ensure CI-friendly `${revision}` is provided by the Maven environment or defaults.
5. Test `mvn clean verify` on Maven 4.
6. Test the **real consumer POM** after install/staging under Maven 3.
7. Remove Flatten Maven Plugin only once the pipeline confirms output artifact metadata is valid and no separate use case still requires it.

**Do not delete Flatten Plugin before the POM builds cleanly or before checking the published POM.** Maven 4 brings new features, yet migration also alters packaging, plugin versions, repository metadata, and IDE support.

## 18. Root Directory, `.mvn`, and New Path Properties

Maven 4 model 4.1.0 allows `root="true"` on `<project>`; an alternative is having a `.mvn` directory at the project root. Path properties can include:

- `${project.rootDirectory}`: root directory identified for the project.
- `${session.rootDirectory}`: root directory of the session when detected.
- `${session.topDirectory}`: top directory of the Maven invocation.
- `${project.basedir}`/`${basedir}`: directory containing the current project's POM.

Directory example:

```text
model41-lab/                   root
├── pom.xml                    root="true"
├── api/pom.xml                basedir of api
└── app/pom.xml                basedir of app
```

Inside `app`, `${project.basedir}` typically points to `model41-lab/app`, **not** `model41-lab`. Use the new rootDirectory/session properties when genuinely sharing a root path for checkstyle/license/config, and verify it is non-empty in case root was not detected.

Legacy internal properties like `multiModuleProjectDirectory`/`executionRootDirectory` may be deprecated or removed in Maven 4; do not rely on them as a stable public API.

## 19. `profiles`, Plugin Semantics, and Hard-to-Publish Features

Maven profiles can modify dependencies, repositories, plugin executions, compiler settings, and properties. With the new Maven 4 model, conditional profile activation capabilities expand as well. This is convenient for source builds, yet can create **conversion limits down to consumer POM 4.0.0**, especially if consumers would have to evaluate new profile logic.

When publication compatibility is required:

- Avoid profiles active only on an author's machine that alter a library's dependencies.
- Never let the consumer dependency graph depend on unmanaged `env.*` variables.
- Inspect the POM after `install`/`deploy` to ensure dependencies have accurate scopes.
- Check `modelVersion` of parent/BOM POMs, not just JAR modules.
- When Maven 4 warns a profile/feature cannot be converted, treat it as a **release blocker** if Maven 3 or Gradle consumers remain supported.
- Record exact Maven distribution version, plugin versions, and conversion/flattening flags.

**A passing `mvn verify` does not mean `mvn deploy` will emit compatible metadata** for every tool. That is why an independent consumer integration job is required.

## 20. Differences Between Maven Core 4 and POM Model 4.1 in Real Errors

Errors can occur when upgrading Maven 3 to Maven 4 **even while keeping POM model 4.0.0**:

- Maven 4 requires Java 17 as its **runtime JDK**.
- Old plugin versions using Maven 2 APIs may be incompatible.
- Maven 4 validation is stricter; duplicate plugin GAV declarations, duplicate dependencies/tags, or malformed configs can turn from warnings into failures.
- Several internal directory/session properties changed.
- Phase bindings and plugin execution ordering may differ.
- `installAtEnd`/`deployAtEnd` defaults change per plugin/core and the Maven 4 guide.
- IntelliJ/Eclipse/CI wrappers might not yet fully support model 4.1 at upgrade time.

Hence **two separate stages** are necessary:

**Stage 1:** Maven 3 → Maven 4, **keeping model 4.0.0** and fixing compatibility.

**Stage 2:** model 4.0.0 → model 4.1.0 to adopt new features, **only after accepting Maven 4-only source builds**.

If you change Maven core, JDK, plugins, XML model, parent inference, and repository settings in one commit, pinpointing why the build fails becomes very difficult.

## 21. Recommended Three-Step Migration

### Step 1 — Prepare on Maven 3

- Start from a source commit passing `clean verify` on Maven 3.9.x.
- Verify tests/integration tests, dependency tree, build profiles, quality gates, and Java target.
- Pin Maven/plugin versions and check plugin minimum Maven runtime requirements.
- Fix duplicate plugin declarations, duplicate dependency declarations, and POM warnings.
- Standardize repositories/mirrors and archive baseline build reports/artifact checksums.
- Do not rush to add model 4.1.0 syntax.

### Step 2 — Trial Maven 4 While Keeping POM `4.0.0`

- Provision JDK 17+ for the **Maven runtime**.
- Pin Maven 4 via a separate wrapper/executable; verify `mvn -version`.
- Run **the exact model 4.0.0 source** on Maven 4.
- Fix incompatible plugins/configs per migration guide, preferring fixes that still build on Maven 3 while dual-track is active.
- Compare test counts, dependency graphs, artifact behavior, and log warnings.
- Test `install`/`deploy` to a staging environment and inspect published POMs.
- Run an independent Maven 3 consumer before declaring compatibility.

### Step 3 — Decide Whether to Adopt Model `4.1.0`

Only when new features are needed:

- Switch namespace/XSD/`modelVersion` consistently.
- Mark root via `root="true"` or `.mvn` per policy.
- Change `<modules>` to `<subprojects>` where appropriate.
- Adopt `<parent/>` and sibling version inference where the project graph allows.
- Evaluate `packaging=bom`, `<sources>`, and new profile features.
- Verify source import in IDEs, Maven 4 CLI, CI, and release tooling.
- Verify **consumer POMs** in the repository and the parent/BOM chain for Maven 3/Gradle.
- Clearly announce: **anyone checking out source must use Maven 4**.

This roadmap follows Apache Maven's "prepare → test → migrate" guidance, reducing the number of changing dimensions at any time.

## 22. How to Verify Real Maven Versions and Source POMs

Before building, record parameters:

```bash
java -version
javac -version
mvn -version
```

Maven Wrapper if present:

```bash
./mvnw -version
./mvnw -B -ntp clean verify
```

Windows PowerShell:

```powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
```

**Note:** Maven Wrapper pins the Maven distribution in `.mvn/wrapper/maven-wrapper.properties`, **and does not guarantee JDK 17 is installed**. Configure the wrapper for Maven 4 only when developer/CI environments are ready.

### 22.1. Testing Maven 3 and Maven 4 in Parallel

During migration, use **two clearly identified executables** (e.g., two CI-provisioned Maven distributions), or two CI jobs with different Maven versions. Pseudocode:

```text
JOB A: Maven 3.9.x + JDK 17 + source model 4.0.0 → clean verify
JOB B: Maven 4.x   + JDK 17 + source model 4.0.0 → clean verify
```

Do not run the same shell command `mvn` twice without verifying the executable actually switched. **Never feed model 4.1.0 into JOB A** if it builds from source.

After switching source to model 4.1.0:

```text
JOB C: Maven 4.x + JDK 17 + source model 4.1.0 → clean verify
JOB D: Maven 3.9.x + compatible JDK → independent consumer project, GAV from staging
```

JOB D **does not read source POM model 4.1.0**; it only consumes the **published POM** from the repository.

### 22.2. Comparing Effective Config and Dependency Graph

You can use Help/Dependency Plugins compatible with the Maven version:

```bash
mvn -B org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
mvn -B org.apache.maven.plugins:maven-help-plugin:3.5.1:active-profiles
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:tree
```

Maven 4 may require newer plugin versions depending on your environment; these examples are suggested comparison commands, not guarantees that every plugin version works on every Maven 4 RC. If an older Help Plugin cannot parse the new model, check plugin versions and migration notes first.

Do not treat `effective-pom` as the **published consumer POM**. It describes the effective model for the **current build**, whereas the consumer POM is metadata generated/stored in the artifact repository.

## 23. Inspect Installed POMs, Not Just Files in Git

After building a candidate artifact, a QA engineer should verify:

```text
Build source POM:       Git repository / pom.xml
Generated build output: target/...
Installed/deployed POM: Maven local / staged repository .pom
Consumer:               separate project pulling GAV from repository
```

For a release artifact `demo.model41:api:1.0.0-SNAPSHOT`, a typical Maven repository path looks like:

```text
demo/model41/api/1.0.0-SNAPSHOT/api-1.0.0-SNAPSHOT.pom
demo/model41/api/1.0.0-SNAPSHOT/api-1.0.0-SNAPSHOT.jar
```

SNAPSHOT filenames in remote repositories **may be timestamped** per policy, so this path **illustrates a local artifact repository layout**. Do not assert remote staging uses this exact filename without inspecting metadata.

Checks:

1. Published POM `modelVersion` is `4.0.0` if Maven 3 consumers remain supported.
2. Artifact GAV and parent/BOM chain resolve completely.
3. Dependency `api`/libraries carry concrete resolved versions, with no source-checkout-only constructs left unresolved.
4. No unresolved `${revision}` variable remains where consumers expect a concrete version.
5. No new activation/condition/packaging feature unsupported by consumer tools.
6. Plugin/source-only config does not break dependency resolution.
7. Actual JAR/bytecode/API matches the Java runtime promised to consumers.

Do not assume `mvn install` makes artifacts available on **another machine**. To verify cross-machine tool compatibility, **deploy to an authorized staging repository** and run an independent Maven 3/Gradle consumer job.

### 23.1. If You Want a Flattened Consumer POM

On Maven 4 versions supporting the documented option:

```bash
mvn -B -ntp -Dmaven.consumer.pom.flatten=true clean install
```

This command illustrates **enabling conversion/flattening on Maven 4 versions that support the option**, and does not replace inspecting the installed POM. Check `install`/`deploy` behavior, plugin versions, and external consumers afterward. Do not copy an option from an older guide without verifying your current Maven distribution still supports it.

If the build includes `packaging=pom` in parents/BOMs, verify **each POM artifact individually**; conversion of JAR artifacts does not ensure the parent chain has no 4.1 features remaining.

## 24. Independent Maven 3 Consumer Example for a Maven 4 Artifact

A Maven 3 application consuming the published API does not read root build POM `model41-lab/pom.xml`. A **model 4.0.0** consumer POM depending on the API artifact:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.consumer</groupId>
    <artifactId>model41-legacy-consumer</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>demo.model41</groupId>
            <artifactId>api</artifactId>
            <version>1.0.0-SNAPSHOT</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is an **illustrative standalone consumer POM**; dependency `api` must **actually be published** to a repository reachable by the Maven 3 consumer. To make it runnable, add `LegacyApp.java` as follows.

File `src/main/java/demo/consumer/LegacyApp.java`:

```java
package demo.consumer;

import demo.model41.api.Salutation;

public final class LegacyApp {
    private LegacyApp() {
    }

    public static void main(String[] args) {
        System.out.println(Salutation.make(" Legacy "));
    }
}
```

Using a verified Maven 3 executable, a repository containing the published API artifact, and:

```bash
mvn -B clean package
```

After compiling:

```bash
java -cp "target/classes:/path/to/api-1.0.0-SNAPSHOT.jar" \
    demo.consumer.LegacyApp
```

Expected stdout:

```text
MAVEN4 | Hello, Legacy!
```

This is a Linux/macOS command with an **illustrative** JAR path; substitute the real artifact path fetched by the Maven 3 consumer. Windows uses `;` between classpath entries. In CI, to avoid library version skew, retrieve the JAR from the Maven-resolved local repository or use Maven Exec Plugin with the runtime classpath instead of hardcoding an arbitrary JAR copy.

**Key test contract:** if the Maven 3 consumer **cannot resolve the POM** due to `modelVersion` 4.1.0, incompatible parent/BOM, or unresolved version, the build fails **before the Java compiler reaches the class import**. That is an **artifact metadata compatibility** error, not a wrong Java API method.

## 25. Parent POMs and BOMs Need the Closest QA

A simple library JAR having a 4.0.0 consumer POM does not mean **every part of the release train** is compatible. Parent/BOM POMs have different packaging and metadata from library JARs.

Example:

```text
root-parent: packaging=pom  (inherited by child POMs)
deps-bom:    packaging=bom  (Maven 4 build POM)
api:         packaging=jar
app:         packaging=jar
```

Items to verify:

- If the parent artifact is deployed, can Maven 3 read its POM?
- If `api`'s consumer POM retains `<parent>` pointing to a Maven 4 parent, does that parent have `modelVersion` 4.0.0?
- Does the BOM consumer POM have valid import scope/type and `dependencyManagement` usable by Maven 3?
- If Maven 4 warns that the model cannot convert, will the team **block publishing** while older tools remain supported?
- Are new profile conditions, extension configurations, or `<sources>` used inside `pom`-packaged POMs that conversion cannot strip?
- Can a Maven 3 consumer on a **fresh cache** resolve the full dependency graph?

**Test published parent/BOMs directly**, not merely by grepping `api.jar`. An accidentally published 4.1.0 parent POM can break Maven 3 consumers even when the JAR's own consumer POM looks like 4.0.0.

## 26. Building a Test Matrix for Non-Breaking Consumer Upgrades

A practical test matrix:

| Test | Source Build Version | Artifact Consumed | Required Outcome |
| --- | --- | --- | --- |
| A | Maven 3 + POM 4.0.0 | N/A | Baseline compile/test/package PASS |
| B | Maven 4 + POM 4.0.0 | N/A | Same tests / API / artifact contract PASS |
| C | Maven 4 + POM 4.1.0 | N/A | New features/parent/subprojects inference PASS |
| D | Maven 3 + POM 4.0.0 consumer | Maven 4 staged JAR + consumer POM | Dependency resolve, compile, runtime PASS |
| E | Supported Gradle/IDE consumer | Maven 4 staged metadata | Dependency model resolution PASS |
| F | Maven 3 importing parent/BOM POM | Maven 4 staged parent/BOM | Compatible model/POM graph PASS |
| G | CI build and publish | Same candidate version | Valid checksums/provenance/published POM |

For artifacts supporting a Java 11 runtime, add a **Java 11** consumer job when bytecode and dependencies permit. The Maven 4 producer **still runs Java 17+**, while the consumer test **can** use Java 11 if the API JAR was compiled with release 11. Never promise Java compatibility without a real runtime test.

### 26.1. Guarding Against "False Green Builds"

- Do not run Maven 3 on source POM 4.1.0 and switch vaguely to Maven 4 in the same job.
- Do not treat `mvn -version` in an IDE terminal as proof the IDE Maven Runner uses the same executable.
- Do not verify consumer metadata via **source `pom.xml`** instead of the published `.pom`.
- Do not run `mvn -o` on an old cache to claim a newly staged artifact resolved cleanly.
- Do not skip tests in one environment and run them in another and compare side-by-side.
- Do not ignore Maven 4 migration warnings concerning the consumer model.
- Do not update parent/BOM versions only in the source tree without publishing matching versions.
- Do not treat a sibling module's `target/classes` as the final deployed public API artifact.

## 27. Common Errors and Causes

| Error/Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Maven 3 reports unsupported model 4.1.0 | Source already uses new schema | Build source with Maven 4 or roll back model/syntax |
| Maven 4 still fails on POM 4.0.0 | Different plugin/JDK/strict validation | Check `mvn -version`, duplicate configs, plugin versions |
| POM has `<modelVersion>4.1.0</...>` with 4.0.0 namespace | XML model out of sync | Use exact 4.1.0 namespace/XSD |
| `root` attribute unrecognized | Maven 3 or model 4.0 source | Use only with Maven 4 model 4.1 |
| `<subprojects>` reported unknown | Tool only understands model 4.0 | Choose Maven 4, or `<modules>` on model 4.0 |
| `<parent/>` fails to resolve | Missing parent POM on disk or wrong root | Check full checkout and relative layout |
| Versionless child dependency fails | Unmanaged third-party / sibling inference inapplicable | Add version/DM, check graph |
| Maven 3 fails importing published POM | Consumer POM still 4.1 or broken parent/BOM chain | Inspect staged `.pom` and conversion logs |
| Gradle resolves wrong dependencies | Incompatible metadata model/scope/BOM | Run cross-tool consumer test against staging |
| POM plugin config disappears from consumer POM | Flattened consumer metadata | Do not expect consumers to receive build-only plugin config |
| Maven 4 compile with `release=11` fails on `record` | Source uses Java 17 feature | Adjust source or target properly |
| Maven 4 won't start on Java 11 | Maven core requires Java 17 | Select JDK 17+ for Maven runtime |
| BOM `packaging=bom` rejected by Maven 3 | Build-only 4.1 feature | Publish/test 4.0.0 consumer BOM POM |
| Maven 4 warns on conditional profile | Feature cannot convert cleanly to 4.0 | Simplify profile/publish strategy |
| Maven 3 consumer sees unresolved `${revision}` | POM output left variable unresolved | Check CI-friendly version/flatten metadata |
| `-pl`/root build differs from IDE | Different aggregation/root/subproject setup | Compare root, flags, and full graph |
| No tests run at root | `pom` packaging has no test sources | Check `app`/module-specific Surefire XML |
| Same GAV yet differing artifact bytes | SNAPSHOT/cache/redeploy policy | Check staging provenance and checksums |
| Maven 4 migration changes install/deploy order | Different lifecycle defaults/plugin executions | Read guide, inspect release pipeline |
| Maven 4 reports duplicate plugin | Stricter model validation | Merge duplicate declarations |
| Help Plugin cannot read model 4.1 | Plugin/tooling version lacks support | Upgrade plugin/tool or avoid drawing conclusions from it |
| New plugin requires Maven 4 | Plugin upgraded during Maven 3 dual-track | Pin compatible version per stage |
| Maven Wrapper still runs Maven 3 | Distribution URL not updated or IDE override | Check `./mvnw -version` and IDE runner |
| `target` artifact exists yet remote consumer fails | Wrong installed/deployed POM/parent | Test staged repository from a fresh consumer |

## 28. Security, Governance, and IDE/CI Integration

Upgrading the POM model is an **ecosystem change**, not editing one XML line. Map out:

- Who builds from source: developers, release automation, bots, IDE importers, build scanners?
- Which Maven/JDK versions are supported?
- Do any plugins, build extensions, or internal tools consume Maven Model APIs?
- Does the repository manager validate POM model, checksums, signatures/metadata correctly?
- Who consumes JARs/BOMs/parents via Maven 3, Maven 4, Gradle, or other tools?
- How do pipelines use `.mvn/maven.config`, Wrapper, or JDK Toolchains?
- Is there a `flatten=true` policy, generation flag, staging gate, or alternative packaging?
- When rolling back a Maven 4 source build, is there a plan to rewrite 4.1-only features?

**Never solve compatibility errors by disabling repository TLS/checksums, downloading plugins from untrusted sources, or overwriting a released artifact under the same GAV.** Use staging repositories, pinned versions, build provenance, test reports, and pre-production approvals.

### 28.1. IDEs May Not Understand Model 4.1.0 the Same as Maven CLI

An IDE may still import POMs using an older Maven model parser while terminal Maven 4 compiles cleanly. Symptoms:

- IDE flags `<subprojects>`/`root` as unknown.
- Fails to recognize `api` as a sibling dependency via model inference.
- Editor demands an explicit parent GAV even though Maven 4 resolves it.
- IDE Maven Runner uses bundled Maven 3 while terminal uses Maven 4.
- Indexing differs from the Maven 4 CLI dependency tree.

Resolution: check IDE/plugin versions, configure the importer/runner to use Maven 4, reload the Maven project, and run the **actual Maven 4 goal**. Do not "fix" it by adding random dependencies to the POM when CLI compiles properly.

## 29. Dual-Axis Migration Acceptance Checklist

### 29.1. Source Build Compatibility

- [ ] Maven executable version distinguished from `<modelVersion>`?
- [ ] Maven 4 runtime has JDK 17+?
- [ ] Model 4.0.0 baseline builds on Maven 3?
- [ ] Maven 4 tested with the **same** model 4.0.0 before migrating?
- [ ] Compiler plugin/source release separated from runtime JDK?
- [ ] Plugin versions/duplicate configurations addressed?
- [ ] Parent/BOM/third-party dependencies resolve properly?
- [ ] When switching to 4.1, namespace/XSD/`modelVersion` aligned?
- [ ] Root marked and `<subprojects>` matches layout?
- [ ] Child `<parent/>` actually infers properly?
- [ ] Sibling dependencies omit version only where inference applies?
- [ ] Expected JUnit test count actually runs, not skipped?
- [ ] Source tools/IDE/CI switched to Maven 4 if adopting 4.1 features?

### 29.2. Consumer Artifact Compatibility

- [ ] Identified which artifacts publish as JAR, BOM, or parent POM?
- [ ] Inspected the **published `.pom`**, not the source POM?
- [ ] Consumer `modelVersion` is 4.0.0 for tools still requiring that schema?
- [ ] `maven.consumer.pom.flatten`/conversion behavior verified on the Maven version in use?
- [ ] Parent chain resolves in Maven 3/Gradle?
- [ ] BOM POM `dependencyManagement` valid and importable?
- [ ] No remaining `${revision}` or version inference valid only in source checkout?
- [ ] New profiles/conditions/sources/extensions convertible?
- [ ] Non-convertible warnings resolved before release?
- [ ] Independent Maven 3 consumer with fresh cache passes compile/runtime?
- [ ] Java runtime compatibility tested separately against target JDK?
- [ ] Staged artifact bytes/POM/checksums match the release candidate?
- [ ] No redeploy overwriting immutable release GAVs?

**Conclusion:** POM model `4.0.0` is the safe choice while a project still needs **Maven 3 source builds**, and Maven 4 continues supporting it. Model `4.1.0` unlocks Maven 4 features such as `root`, `<subprojects>`, `<parent/>` inference, sibling dependency version inference, and `packaging=bom`, yet makes **source builds depend on Maven 4**. Maven 4 builds the **consumer POM** mechanism so Maven 3/Gradle users can keep consuming artifacts, though conversion must not be equated with flattening, and you cannot assume every new parent/BOM/profile converts automatically. Migrate via **prepare → test → migrate**, verifying both **source builds** and **published artifact consumption** before declaring an upgrade compatible.

### Official References (Apache Maven)

- [What's new in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
- [Starting with Maven 4 — migration guide](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Maven 4 API — Project Model reference](https://maven.apache.org/ref/4-LATEST/api/maven-api-model/maven.html)
- [Maven 4.1.0 POM XML Schema](https://maven.apache.org/xsd/maven-4.1.0.xsd)
- [Maven 4.0.0 POM XML Schema](https://maven.apache.org/xsd/maven-4.0.0.xsd)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Guide to Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven Compiler Plugin — Setting the --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
