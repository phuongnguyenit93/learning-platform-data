# Attaching a Test JAR or Other Artifacts Using Classifiers in Maven

In Maven, a project typically produces a **main artifact** matching its `groupId:artifactId:version` coordinates and chosen packaging. For example, project `dev.training.artifacts:fixture-kit:1.0.0` with `<packaging>jar</packaging>` normally produces:

```text
fixture-kit-1.0.0.jar
```

However, a single project sometimes needs to publish **multiple distinct artifacts sharing the same groupId, artifactId, and version**: one JAR containing application classes, one JAR containing only test helpers, a client-facing JAR, a JSON schema file, or a documentation archive. Maven uses a **classifier** to differentiate these variants.

For instance, when a project attaches a test JAR:

```text
fixture-kit-1.0.0.jar
fixture-kit-1.0.0-tests.jar
```

Both files share the same `groupId`, `artifactId`, `version`, and `jar` extension, yet the second carries **classifier `tests`**. To have Maven produce it, use the `jar:test-jar` goal of the **Maven JAR Plugin**. In another project wishing to use test helper classes from that artifact, declare a dependency selecting the exact **classifier/type**, typically with **scope `test`**.

**Three key takeaways:**
- **Classifier** is an **artifact identification** attribute. It is not a Maven dependency scope, not a packaging type, not a version, and not necessarily recorded in the JAR manifest.
- **Attached artifact** is a secondary artifact registered with the Maven project by a plugin during the build. When running normal `install` or `deploy` phases, Maven can install/publish both the main artifact and eligible attached artifacts.
- **A test JAR does not automatically carry over all transitive test dependencies.** When using another project's test JAR, you typically must declare JUnit, AssertJ, or needed `test`-scoped libraries on the consumer side; for widely shared test utilities, a dedicated Maven module may be easier to maintain.

This lesson progresses from the artifact model → `maven-jar-plugin:test-jar` → a **runnable two-module Java 17 Maven reactor example** → dependency selection → other attached artifact types → common pitfalls, JAR inspection, local repositories, and CI.

## 1. Artifact Coordinate Model: Where Does Classifier Fit?

Maven artifact identification typically consists of:

```text
groupId : artifactId : version : classifier : extension
```

This is a **conceptual presentation of components**, not a fixed parameter order across every Maven CLI syntax. In POM dependencies, you declare each field separately in XML; when printed in dependency trees or plugins, Maven may display GAV/type/classifier in another order.

Example from a single project:

| Component | Main Artifact | Test JAR Artifact | Custom Attached JAR |
| --- | --- | --- | --- |
| `groupId` | `dev.training.artifacts` | Same | Same |
| `artifactId` | `fixture-kit` | Same | Same |
| `version` | `1.0.0` | Same | Same |
| `classifier` | None | `tests` | `client` |
| Extension | `jar` | `jar` | `jar` |
| Typical file | `fixture-kit-1.0.0.jar` | `fixture-kit-1.0.0-tests.jar` | `fixture-kit-1.0.0-client.jar` |
| Usual source | `target/classes` | `target/test-classes` | A filtered subset of `target/classes` |

Multiple secondary artifacts can coexist for the same version if their classifiers differ. However, a given artifact ID cannot hold two different payloads under **identical full artifact coordinates** in a repository as two distinct valid artifacts.

### 1.1. Classifier Differs from Packaging

`<packaging>jar</packaging>` in a project POM selects the **build type/lifecycle** and main artifact. It does not restrict the build to creating only one JAR. Plugins can still attach secondary JARs.

`<classifier>tests</classifier>` inside a **dependency** selects a variant of the artifact. It does not automatically switch a dependency to `test` scope or instruct Maven to execute tests inside that JAR.

### 1.2. Classifier Differs from Dependency Scope

| Concept | Question Answered | Examples |
| --- | --- | --- |
| Classifier | **Which artifact variant to fetch?** | `tests`, `client`, `sources` |
| Type | **Which artifact handler/extension to select?** | `jar`, `test-jar`, `zip` |
| Scope | **Where does the dependency appear on classpaths and how does it propagate?** | `compile`, `test`, `runtime` |
| Version | **Which version to fetch?** | `1.0.0` |
| Packaging | **What main artifact and lifecycle does the project build?** | `jar`, `pom`, `war` |

Consequently:

```xml
<dependency>
    <groupId>dev.training.artifacts</groupId>
    <artifactId>fixture-kit</artifactId>
    <version>1.0.0</version>
    <classifier>tests</classifier>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

means:
- Select the test JAR artifact of `fixture-kit:1.0.0`.
- Use it only in the **consumer's** test context under `scope=test`.
- Does not change the packaging of project `fixture-kit`.
- Does not automatically run test methods inside that secondary JAR as a test suite; `dependenciesToScan` is needed if desired.

## 2. What Does Attached Artifact Mean in Maven?

During a Maven project build, plugins can:
1. Create a new file under `target`.
2. Register that file as an **attached artifact** of the Maven project with an appropriate classifier/extension.
3. Inform Maven which secondary artifacts to include in standard `install` or `deploy` steps.

Diagram:

```text
Project: dev.training.artifacts:fixture-kit:1.0.0
       |
       +-- main classes
       |      |
       |      +-- jar:jar
       |             |
       |             +-- fixture-kit-1.0.0.jar
       |
       +-- test classes + test resources
              |
              +-- jar:test-jar
                     |
                     +-- fixture-kit-1.0.0-tests.jar
                            classifier = tests
                            attached artifact
       |
       +-- install / deploy (when invoked and succeeding)
              |
              +-- POM + main artifact + attached artifacts
```

**Creating a file is not the same as attaching it.** If a shell script creates `target/fixture-kit-1.0.0-custom.jar` without any plugin registering it with the Maven project, standard `mvn install` or `mvn deploy` will not automatically publish that file merely because its filename follows convention.

Likewise, never manually copy a file into the local repository and assume Maven holds valid metadata, integrity checks, and deployment workflow state. Use a plugin capable of attaching artifacts.

### 2.1. The Main Artifact Has No Classifier

The primary artifact of a JAR project is typically:

```text
dev.training.artifacts:fixture-kit:1.0.0:jar
```

Shown in shorthand `groupId:artifactId:version:extension` for illustration. Secondary artifacts are further identified by classifier `tests` or `client`. In a Maven repository layout, both files coexist under the version directory:

```text
dev/training/artifacts/fixture-kit/1.0.0/
    fixture-kit-1.0.0.pom
    fixture-kit-1.0.0.jar
    fixture-kit-1.0.0-tests.jar
```

The path illustrates a Maven 2 style repository. A real repository also contains metadata, checksums/signatures, and other files depending on the tooling.

## 3. What Is a Test JAR, What Does It Contain, and What Does It Omit?

The Maven JAR Plugin provides the **`jar:test-jar` goal** to package files already present under the project's test output directory, defaulting to:

```text
${project.build.testOutputDirectory} = target/test-classes
```

Contents can include:
- `.class` files from `src/test/java` (JUnit tests, helpers, builders, mock utilities).
- Test resources from `src/test/resources` copied by Maven into test output.
- Archive metadata generated by JAR packaging.

Contents **not automatically included**:
- Raw `.java` test **sources** (those are compiled classes, not a source JAR).
- JUnit or test library dependency JARs.
- Production classes under `target/classes` unless present in test output.
- Manifest `Main-Class` for an executable program, unless explicitly configured.

Version 3.4.2 of `jar:test-jar` has default phase `package` and **default classifier `tests`**. You can override the classifier in goal configuration when required, though keeping `tests` is standard and follows convention.

### 3.1. Producer Configuration to Build a Test JAR

Example producer POM snippet:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
            <executions>
                <execution>
                    <id>attach-tests</id>
                    <goals>
                        <goal>test-jar</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is a **POM snippet**, not a complete project XML. Because the goal already defaults to the `package` phase, `<phase>package</phase>` is unnecessary in this simple configuration.

Output when `package` succeeds:

```text
target/fixture-kit-1.0.0.jar
target/fixture-kit-1.0.0-tests.jar
```

**Do not confuse this with changing to `<packaging>test-jar</packaging>`:** the standard pattern is keeping main packaging as `jar` and attaching the test JAR via the `test-jar` goal.

### 3.2. Why Must the Build Reach the package Phase?

Typical Maven `jar` lifecycle:
- `compile` compiles main sources.
- `test-compile` compiles test sources.
- `test` runs unit tests via Surefire under default bindings.
- `package` creates the main JAR; execution `jar:test-jar` also runs to attach the test JAR.

Hence `mvn test` may populate `target/test-classes` **without creating the attached test JAR**. Running `mvn package` or `mvn verify` includes the `package` phase, making it suitable when classifier artifacts are needed.

### 3.3. Not Every Class in a Test JAR Needs @Test

Test JARs are useful for sharing **test helpers**: sample data, builders, static assertions, fake objects, fixtures. A class `SampleNames` may have no `@Test` annotations yet still be compiled from `src/test/java` and packaged into the secondary JAR.

Conversely, if the test JAR also contains `GreetingFormatterTest` with `@Test`, a consumer **does not automatically execute** that test class merely by depending on `tests`. Surefire defaults to scanning only the consumer's own test output; running tests inside dependencies requires configuring scanning explicitly.

## 4. Java 17 Lab: Two Maven Modules, Two Artifacts from One Producer

We build a Maven reactor:

- `fixture-kit` creates a **main JAR** containing `GreetingFormatter`, and a **test JAR** containing `SampleNames` plus a test class.
- `console-app` consumes the **main JAR** in `compile` scope and the **test JAR** in `test` scope. The consumer's test retrieves sample data from `SampleNames` to invoke the application.

Environment:
- Java 17+
- Maven 3.x compatible with Maven Compiler Plugin `3.14.1`, Maven JAR Plugin `3.4.2`, and Maven Surefire Plugin `3.6.1`.
- JUnit Jupiter `5.11.4`.
- No database, HTTP server, accounts, or external services. Maven may need access to Maven Central/mirror on first run to fetch plugins/JUnit.

### 4.1. Artifact and Dependency Diagram

```text
Maven reactor:
    classifier-lab (pom)
        |
        +-- fixture-kit (jar)
        |      |
        |      +-- fixture-kit-1.0.0.jar           [main]
        |      +-- fixture-kit-1.0.0-tests.jar     [classifier=tests]
        |
        +-- console-app (jar)
               |
               +-- dependency fixture-kit 1.0.0 [compile]
               |
               +-- dependency fixture-kit 1.0.0
               |       classifier=tests, type=test-jar, scope=test
               |
               +-- dependency junit-jupiter, scope=test
```

Having two Maven modules listed under root `<modules>` **does not automatically create a dependency**. The consumer must declare both the main artifact and test JAR artifact separately, as they provide two different sets of classes.

### 4.2. Full Directory Tree

```text
classifier-lab/
├── pom.xml
├── fixture-kit/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/training/fixturekit/api/
│       │   └── GreetingFormatter.java
│       └── test/java/dev/training/fixturekit/
│           ├── testdata/SampleNames.java
│           └── api/GreetingFormatterTest.java
└── console-app/
    ├── pom.xml
    └── src/
        ├── main/java/dev/training/console/
        │   └── GreetingApp.java
        └── test/java/dev/training/console/
            └── GreetingAppTest.java
```

Create the exact files shown in the sections below. Java package directories must match the `package` declarations in code. Root is solely an aggregator POM and contains no `module-info.java`; this lesson covers **Maven artifacts/classifiers** without depending on JPMS.

Linux/macOS:

```bash
mkdir -p classifier-lab/fixture-kit/src/main/java/dev/training/fixturekit/api
mkdir -p classifier-lab/fixture-kit/src/test/java/dev/training/fixturekit/testdata
mkdir -p classifier-lab/fixture-kit/src/test/java/dev/training/fixturekit/api
mkdir -p classifier-lab/console-app/src/main/java/dev/training/console
mkdir -p classifier-lab/console-app/src/test/java/dev/training/console
cd classifier-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "classifier-lab/fixture-kit/src/main/java/dev/training/fixturekit/api" | Out-Null
New-Item -ItemType Directory -Force -Path "classifier-lab/fixture-kit/src/test/java/dev/training/fixturekit/testdata" | Out-Null
New-Item -ItemType Directory -Force -Path "classifier-lab/fixture-kit/src/test/java/dev/training/fixturekit/api" | Out-Null
New-Item -ItemType Directory -Force -Path "classifier-lab/console-app/src/main/java/dev/training/console" | Out-Null
New-Item -ItemType Directory -Force -Path "classifier-lab/console-app/src/test/java/dev/training/console" | Out-Null
Set-Location classifier-lab
```

Maven commands in the following sections assume the current directory is `classifier-lab`.

### 4.3. Parent Aggregator POM: `classifier-lab/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.artifacts</groupId>
    <artifactId>classifier-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>fixture-kit</module>
        <module>console-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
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
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.6.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Explanation:
- `packaging=pom`: root does not package a main JAR.
- `<modules>`: two subprojects processed by the reactor when run from root.
- `maven.compiler.release=17`: ensures Java 17 bytecode/API targeting when using a supporting compiler.
- `pluginManagement`: pins plugin versions for subprojects, **without automatically creating a `test-jar` execution** in the producer.
- `junit.version`: allows both modules to share the same JUnit Jupiter version.
- `project.build.sourceEncoding=UTF-8`: avoids encoding mismatches when compiling or filtering resources.

### 4.4. Producer POM: `fixture-kit/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.artifacts</groupId>
        <artifactId>classifier-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>fixture-kit</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <executions>
                    <execution>
                        <id>attach-tests</id>
                        <goals>
                            <goal>test-jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

`fixture-kit` produces:
- Main JAR from `target/classes` via the default `jar:jar` lifecycle binding.
- Attached test JAR from `target/test-classes` via custom execution `jar:test-jar`.

**Do not add a manual `jar:jar` execution for the main JAR** when packaging already binds it; the producer only needs to declare the secondary `test-jar` goal. Test Java code still compiles and runs in the producer prior to packaging.

### 4.5. Producer Main Java Class: `GreetingFormatter.java`

Path `fixture-kit/src/main/java/dev/training/fixturekit/api/GreetingFormatter.java`:

```java
package dev.training.fixturekit.api;

public final class GreetingFormatter {

    private GreetingFormatter() {
    }

    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name.strip() + "!";
    }
}
```

Class `GreetingFormatter` is the **public production API**, placed in `src/main/java` and packaged into the **main JAR** `fixture-kit-1.0.0.jar`. JUnit is not needed in main scope.

### 4.6. Producer Test Helper: `SampleNames.java`

Path `fixture-kit/src/test/java/dev/training/fixturekit/testdata/SampleNames.java`:

```java
package dev.training.fixturekit.testdata;

public final class SampleNames {

    private SampleNames() {
    }

    public static String person() {
        return "Maven";
    }
}
```

This is a **test utility class**, not a test case. Living in `src/test/java`, it compiles into `target/test-classes`, and once `jar:test-jar` runs, it is packaged into the **test JAR** `fixture-kit-1.0.0-tests.jar`. It is **absent** from the main JAR unless packaging structure is explicitly altered.

A production application should not depend on this helper; the consumer uses it only in test sources under `scope=test`.

### 4.7. Producer Unit Test: `GreetingFormatterTest.java`

Path `fixture-kit/src/test/java/dev/training/fixturekit/api/GreetingFormatterTest.java`:

```java
package dev.training.fixturekit.api;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingFormatterTest {

    @Test
    void formatsGreeting() {
        assertEquals("Hello, Unit!", GreetingFormatter.hello("  Unit  "));
    }
}
```

The producer has **one JUnit Jupiter unit test**. Surefire executes it in the producer when the reactor reaches the `test` phase. This test's compiled class may also land in the test JAR alongside `SampleNames`; that **does not mean the consumer will automatically re-run it**.

### 4.8. Consumer POM: `console-app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>dev.training.artifacts</groupId>
        <artifactId>classifier-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>console-app</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <!-- Main production artifact -->
        <dependency>
            <groupId>dev.training.artifacts</groupId>
            <artifactId>fixture-kit</artifactId>
            <version>${project.version}</version>
        </dependency>

        <!-- Attached test artifact containing SampleNames -->
        <dependency>
            <groupId>dev.training.artifacts</groupId>
            <artifactId>fixture-kit</artifactId>
            <version>${project.version}</version>
            <classifier>tests</classifier>
            <type>test-jar</type>
            <scope>test</scope>
        </dependency>

        <!-- JUnit is declared explicitly in the consumer -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

Breaking down each dependency:
1. **Main JAR:** `fixture-kit` with default `compile` scope, supplying `GreetingFormatter` to application code.
2. **Test JAR:** same GAV yet adding `classifier=tests` and `type=test-jar` in `scope=test`, supplying `SampleNames` solely to consumer tests.
3. **JUnit Jupiter:** declared explicitly in the consumer because the consumer has `@Test`. Do not expect the producer's `test`-scoped dependencies to propagate automatically through the test JAR.

The two `fixture-kit` dependencies differ by **classifier/type**; Maven does not treat them as a single JAR file. Putting the test JAR in `scope=compile` just so production code can use test helpers is poor design in this scenario.

### 4.9. Consumer Main Java: `GreetingApp.java`

Path `console-app/src/main/java/dev/training/console/GreetingApp.java`:

```java
package dev.training.console;

import dev.training.fixturekit.api.GreetingFormatter;

public final class GreetingApp {

    private GreetingApp() {
    }

    public static String message(String name) {
        return GreetingFormatter.hello(name);
    }

    public static void main(String[] args) {
        System.out.println(message("Application"));
    }
}
```

The application class **imports only the production API** from the main JAR. If you accidentally import `SampleNames` in main sources, the compiler will not find it on the consumer's compile classpath because the test JAR has scope `test`. This is an **intentional scope guardrail**.

### 4.10. Consumer Unit Test: `GreetingAppTest.java`

Path `console-app/src/test/java/dev/training/console/GreetingAppTest.java`:

```java
package dev.training.console;

import dev.training.fixturekit.testdata.SampleNames;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingAppTest {

    @Test
    void usesSharedTestFixture() {
        assertEquals("Hello, Maven!", GreetingApp.message(SampleNames.person()));
    }
}
```

Inside the consumer's `src/test/java`:
- `GreetingApp` is available from the consumer's production code.
- `SampleNames` is available via the **attached test JAR dependency**.
- `@Test` and `assertEquals` are available via the directly declared `junit-jupiter`.

This is a simple illustrative test demonstrating that the **test classpath combines the main artifact, the classifier artifact, and the JUnit test dependency**.

## 5. Building and Verifying the Lab End-to-End

From `classifier-lab`, run:

```bash
mvn -version
mvn -B -ntp clean verify
```

This is the right choice because each Maven module is built by the reactor through `package`/`verify`, enough for the producer to attach the `tests` JAR before the consumer needs that dependency.

A successful build proceeds as expected:
1. Maven reads the parent aggregator POM.
2. Resolver/reactor sees the consumer depends on producer `fixture-kit`.
3. Maven compiles `GreetingFormatter`, `SampleNames`, and `GreetingFormatterTest`.
4. Surefire runs **1 test** in the producer.
5. Maven JAR Plugin creates `fixture-kit-1.0.0.jar` and the `test-jar` execution creates `fixture-kit-1.0.0-tests.jar`.
6. The reactor moves to the consumer; Compiler Plugin compiles `GreetingApp`.
7. Compiler Plugin compiles `GreetingAppTest` with the test JAR carrying `SampleNames` on the test classpath.
8. Surefire runs **1 test** in the consumer.
9. Maven packages `console-app-1.0.0.jar` and finishes the build assuming no other errors.

**Two expected test statistics summaries:**

```text
fixture-kit: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
console-app: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
```

This is a **paraphrase of expected test counts**, not verbatim Maven stdout. Maven also outputs logging prefixes, class display names, plugin headings, timings, and a reactor summary.

### 5.1. Generated JAR Files

After `mvn clean verify` succeeds:

```text
fixture-kit/target/fixture-kit-1.0.0.jar
fixture-kit/target/fixture-kit-1.0.0-tests.jar
console-app/target/console-app-1.0.0.jar
```

`mvn package` also suffices to build the two producer JARs if all required phases and dependencies complete. Yet using `verify` in the lab runs the full lifecycle checks through verification without stopping early.

### 5.2. Inspecting JARs with JDK Tools

From root `classifier-lab`:

```bash
jar --list --file fixture-kit/target/fixture-kit-1.0.0.jar
jar --list --file fixture-kit/target/fixture-kit-1.0.0-tests.jar
```

In the **main JAR**, look for:

```text
dev/training/fixturekit/api/GreetingFormatter.class
```

In the **test JAR**, look for:

```text
dev/training/fixturekit/testdata/SampleNames.class
dev/training/fixturekit/api/GreetingFormatterTest.class
```

These are **representative entries**, not the entire JAR listing. Both JARs normally also contain `META-INF/MANIFEST.MF` and Maven metadata entries. Output order may vary.

You **should not** find `SampleNames.class` in the main JAR or expect `GreetingFormatter.class` to appear in the test JAR automatically. The two files package **two different input directories** per their goals.

### 5.3. Running the Java Main Class

Because the consumer uses the producer's main JAR, launching directly with the Java launcher requires supplying **both main classpath roots/JARs**.

Linux/macOS:

```bash
java -cp "console-app/target/classes:fixture-kit/target/fixture-kit-1.0.0.jar" dev.training.console.GreetingApp
```

Windows PowerShell:

```powershell
java -cp "console-app\target\classes;fixture-kit\target\fixture-kit-1.0.0.jar" dev.training.console.GreetingApp
```

**Exact stdout of `GreetingApp.main` is:**

```text
Hello, Application!
```

Neither the test JAR nor JUnit is needed on this runtime classpath because `GreetingApp` uses only `GreetingFormatter` from the **main JAR**. Running `java -jar console-app/target/console-app-1.0.0.jar` may fail if the JAR manifest does not declare `Main-Class` or lacks runtime dependencies; the `-cp` command above clearly illustrates the required components.

### 5.4. Do Not Read the Manifest to Guess Classifier

Both the main JAR and the test JAR can contain `META-INF/MANIFEST.MF`, yet **classifier is Maven artifact coordinate metadata**, not a mandatory standard field like `Classifier: tests` inside the manifest.

Reliable ways to verify artifact type:
1. Filename generated by Maven Jar Plugin.
2. POM execution that created/attached the artifact.
3. Dependency selection via classifier/type.
4. Artifact written under local/remote Maven repositories.
5. Actual JAR contents confirming packaging intent.

The manifest is useful for `Main-Class`, `Class-Path`, Multi-Release flags, and custom attributes; it **does not replace** Maven coordinates.

## 6. How to Declare a Dependency Selecting a Test JAR

Apache Maven supports the `type=test-jar` handler with extension `jar` and default classifier `tests`. Explicit, readable configuration:

```xml
<dependency>
    <groupId>dev.training.artifacts</groupId>
    <artifactId>fixture-kit</artifactId>
    <version>1.0.0</version>
    <classifier>tests</classifier>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

In standard Maven 3, a dependency specifying only `<type>test-jar</type>` also selects the `tests` classifier via the type handler:

```xml
<dependency>
    <groupId>dev.training.artifacts</groupId>
    <artifactId>fixture-kit</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

An equivalent form for the physical artifact specifies **classifier `tests`, type `jar`** (default):

```xml
<dependency>
    <groupId>dev.training.artifacts</groupId>
    <artifactId>fixture-kit</artifactId>
    <version>1.0.0</version>
    <classifier>tests</classifier>
    <type>jar</type>
    <scope>test</scope>
</dependency>
```

Do not declare all three variants in the consumer: they select **the exact same test JAR artifact**, and repeating declarations does not make tests run “more thoroughly”. In the lab example, **`type=test-jar` + `classifier=tests`** was chosen because it is explicit and matches the official attached-tests guide.

### 6.1. Type Differs from File Extension

`<type>test-jar</type>` **does not mean the filename ends in `.test-jar`**. The artifact is still a JAR with extension `.jar`. Type is mapped by the Maven artifact handler to the appropriate extension and classifier.

For example:

```text
Dependency type:       test-jar
Effective classifier:  tests
Physical extension:    jar
Expected filename:     fixture-kit-1.0.0-tests.jar
```

Never name a file `fixture-kit-1.0.0.test-jar` and expect Maven to recognize it as a test JAR.

### 6.2. Scope test Is Not Classifier tests

`<scope>test</scope>` controls **when** a dependency appears on the consumer classpath. `<classifier>tests</classifier>` controls **which file** to resolve.

You could set classifier `tests` with scope `compile`, though that is normally bad design for test helpers. Conversely, a `scope=test` dependency with no classifier selects the producer's **main JAR** for the test classpath, not the test JAR.

## 7. Crucial Limitation: Test Dependencies Do Not Automatically Follow the Test JAR

This is a pitfall explicitly documented in Apache Maven's **Creating a JAR containing test classes** guide: a project's attached test JAR **does not transmit all of the producer's `test`-scoped dependencies** to the consumer the way many people expect.

Suppose the producer has:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

And the consumer adds only:

```xml
<dependency>
    <groupId>dev.training.artifacts</groupId>
    <artifactId>fixture-kit</artifactId>
    <version>1.0.0</version>
    <classifier>tests</classifier>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

**Do not assume the consumer automatically receives `junit-jupiter`** from the producer's `test`-scoped declaration. If consumer code imports `org.junit.jupiter.api.Test` or uses Jupiter Engine, it still needs an appropriate JUnit dependency in its own POM (or inherited via `dependencyManagement`/parent).

### 7.1. Why Doesn't the JAR File Carry Its Own Test Dependency Graph?

A test JAR is an **attached artifact** of the same Maven project. It does not generate a standalone POM holding the “producer's test classpath”. Maven dependency mediation still relies on POM metadata, type/classifier, and scope rules. In Maven 3, a producer's `test`-scoped dependencies are not pulled in transitively as prerequisites for using classes inside an attached test JAR.

This explains the failure mode:
- Compiling a consumer test class importing a helper in the test JAR succeeds.
- Yet when that helper calls a third-party library only present in the producer's `test` scope, the consumer JVM lacks that library and throws `NoClassDefFoundError`.
- The consumer must declare required libraries, or the helper should be moved to a module designed for reuse.

### 7.2. When Should You Create a Dedicated test-fixtures Module?

If multiple modules need reusable test utilities with many dependencies, create a separate project, e.g., `test-support`:

```text
workspace/
    main-library/
    test-support/
        src/main/java/dev/training/testsupport/...
    service/
```

In `test-support`'s POM, put **reusable helper code in `src/main/java`**, and declare dependencies needed by helpers using standard scopes (typically `compile` if consumers need them to run the helpers). Consumers use:

```xml
<dependency>
    <groupId>dev.training.artifacts</groupId>
    <artifactId>test-support</artifactId>
    <version>1.0.0</version>
    <scope>test</scope>
</dependency>
```

This is the **main JAR of a dedicated project**, consumed by the consumer in `test` scope. This makes the **POM dependency graph of test utilities explicit**, avoiding the limitation of an attached test JAR sharing the main artifact's POM.

**Tradeoff:** an attached `tests` JAR is convenient for a few simple helpers already living in an existing module; a dedicated `test-support` project fits when utilities grow into a shared API with multiple dependencies, independent versioning, and compatibility management.

## 8. Are @Test Classes in a Test JAR Run Automatically by the Consumer?

Not by default.

The lab producer has `GreetingFormatterTest` inside its test JAR. The consumer depends on the test JAR to import `SampleNames`, yet **Surefire by default does not scan every JAR dependency to execute test classes inside it**.

If you **want to re-run test classes from an attached test JAR** (distinct from reusing helpers), Apache Maven documents configuring `dependenciesToScan` for Surefire:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <dependenciesToScan>
            <dependency>dev.training.artifacts:fixture-kit:test-jar:tests</dependency>
        </dependenciesToScan>
    </configuration>
</plugin>
```

This is an **optional configuration snippet** for `<build><plugins>` in the consumer, **not present in the basic lab POM**. Apply it only when genuinely intending to scan the test JAR artifact; ensure the test framework engine and all runtime test dependencies are present.

When scanning is configured:
- Some producer tests may require resources/configs absent in the consumer.
- Tests may execute twice across producer and consumer, increasing build time and side effects.
- Test discovery may behave differently if JUnit versions/engines differ.
- Re-running another library's tests should not substitute for the consumer's own unit/integration tests.

In this lab, **only `SampleNames` is shared** and the consumer runs its own `GreetingAppTest`; `dependenciesToScan` is unnecessary.

## 9. Maven Reactor: Why Can `mvn test` Be Insufficient?

An important subtlety in multi-module builds: `jar:test-jar` runs in the **`package` phase** by default. If the reactor runs:

```bash
mvn -B -ntp clean test
```

Maven may compile `fixture-kit`'s test helpers during `test-compile`, yet **has not attached `fixture-kit-1.0.0-tests.jar`** because `package` has not run. When `console-app` needs the `tests` classifier dependency to compile its tests, the Resolver may fail to find the attached artifact in the reactor or local repository.

That is not because `SampleNames` lacks `public`, but because **the artifact creation phase has not been reached**.

### 9.1. Appropriate Commands for the Lab

```bash
mvn -B -ntp clean verify
```

or:

```bash
mvn -B -ntp clean package
```

since these drive the producer through `package`, creating and attaching the test JAR before the consumer needs it in reactor build order.

To build only the consumer and upstream dependencies in the reactor:

```bash
mvn -B -ntp -pl :console-app -am clean verify
```

`-pl` selects the consumer; `-am` adds required upstream Maven reactor projects. Ensure Maven/plugin versions and reactor resolution are compatible; do not assume `-am` builds artifacts for skipped phases.

### 9.2. When Is install Needed?

If running the consumer as **an independent build outside the producer reactor**, it must resolve `fixture-kit:1.0.0:tests` from a local/remote repository.

From root after verifying tests:

```bash
mvn -B -ntp clean install
```

This runs the lifecycle to `install`, installing the POM, main JAR, and attached test JAR into the local Maven repository upon success. Another project can then consume the test JAR artifact from that local repository.

**Local installation is not publishing to a shared repository.** In CI or other machines, deploy artifacts to an authorized repository or build the producer in the same reactor. Never manually copy JARs into `~/.m2/repository` and treat that as a complete release process.

### 9.3. Inspecting Local Repository Structure

When using the default local repository, relative paths per Maven repository layout look like:

```text
~/.m2/repository/dev/training/artifacts/fixture-kit/1.0.0/
    fixture-kit-1.0.0.pom
    fixture-kit-1.0.0.jar
    fixture-kit-1.0.0-tests.jar
```

On Windows, the local Maven repository typically sits at `%USERPROFILE%\.m2\repository`, though it can be overridden via `settings.xml` or `-Dmaven.repo.local=...`. Inspect the actual repository path Maven uses rather than hardcoding paths from another machine.

## 10. Attaching Another JAR Using a Custom Classifier

A test JAR is one special case. You can also attach **a secondary JAR with a classifier such as `client`** containing a filtered subset of classes from main build output.

The Maven JAR Plugin provides goal `jar:jar` and options `classifier`, `includes`, `excludes`. Example **snippet inside `<build><plugins>`** of the producer:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <executions>
        <execution>
            <id>attach-client-jar</id>
            <phase>package</phase>
            <goals>
                <goal>jar</goal>
            </goals>
            <configuration>
                <classifier>client</classifier>
                <includes>
                    <include>dev/training/fixturekit/api/**</include>
                </includes>
            </configuration>
        </execution>
    </executions>
</plugin>
```

**This is an alternative/supplemental configuration for learning**; do not paste this verbatim as a second `<plugin>` with a duplicate `artifactId` into the same lab POM without merging executions.

Once the main `jar` goal has run per packaging, the new execution with classifier `client` can create:

```text
fixture-kit-1.0.0.jar
fixture-kit-1.0.0-client.jar
```

If the producer **also** keeps the `test-jar` execution and adds `attach-client-jar` to the same plugin, the artifacts can be:

```text
fixture-kit-1.0.0.jar
fixture-kit-1.0.0-tests.jar
fixture-kit-1.0.0-client.jar
```

**Rule from the official guide:** place the secondary `jar:jar` goal in a **separate execution** and assign a **classifier**. Misconfiguring a secondary goal without a classifier can replace/conflict with the main artifact instead of attaching a new artifact.

### 10.1. Classifier Selects an Artifact, Not an Automatic Filter

The name `client` does not tell Maven which packages are APIs. `<includes>` and `<excludes>` decide JAR contents. If patterns fail to match compiled classes, you can produce an empty JAR or one missing classes.

A `client` JAR holding only part of a public API may still lack dependencies used by that API. Verify class closure, runtime requirements, JPMS module descriptors (if any), and real usability; Maven does not analyze “client classes” just because a classifier is named `client`.

### 10.2. How Does a Consumer Select the client JAR?

Example dependency in another project:

```xml
<dependency>
    <groupId>dev.training.artifacts</groupId>
    <artifactId>fixture-kit</artifactId>
    <version>1.0.0</version>
    <classifier>client</classifier>
    <type>jar</type>
</dependency>
```

The dependency selects `fixture-kit-1.0.0-client.jar` instead of the unclassified main JAR. Here `type=jar` is normal, not `test-jar`, and the default scope is `compile` unless specified otherwise.

**Do not place two variants of the same classes onto an arbitrary classpath simultaneously** without considering duplicate classes. Putting both the main JAR and a client JAR containing the same packages/classes on the runtime classpath can cause unpredictable classloader ordering behavior. Design classifiers with a consistent purpose and consumption model.

## 11. Attaching Non-JAR Artifacts

Some pipelines generate `.json`, `.zip`, `.tar.gz`, or schema documentation files and want Maven to install/deploy them alongside the main artifact. Use the **MojoHaus Build Helper Maven Plugin** with goal `build-helper:attach-artifact`.

Example where a project **already generated** `target/reports/schema.json` before the `package` phase:

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>attach-schema</id>
            <phase>package</phase>
            <goals>
                <goal>attach-artifact</goal>
            </goals>
            <configuration>
                <artifacts>
                    <artifact>
                        <file>${project.build.directory}/reports/schema.json</file>
                        <type>json</type>
                        <classifier>schema</classifier>
                    </artifact>
                </artifacts>
            </configuration>
        </execution>
    </executions>
</plugin>
```

**This is a supplemental configuration example, not a standalone runnable project.** The plugin **does not generate `schema.json`**; your build must run an earlier goal producing a valid file. If the file does not exist when attaching, the plugin may fail; do not use `skipAttach` to hide missing expected outputs.

Conceptual coordinates/filename:

```text
dev.training.artifacts:fixture-kit:1.0.0
classifier: schema
type/extension: json
file: fixture-kit-1.0.0-schema.json
```

Note that `type=json` sets the artifact's extension; for other types, use an appropriate artifact handler/type. Never pass `<type>test-jar</type>` to attach JSON.

### 11.1. When to Use build-helper:attach-artifact?

- Attaching a schema file produced by a generator.
- Attaching a packaged distribution archive/documentation bundle.
- Attaching a report permitted by repository policy to be published under a classifier.
- Bringing outputs from Ant, assembly, or external build tools into Maven's `install`/`deploy` lifecycle.

**Never attach secrets, internal credentials, reports containing sensitive data, or meaningless temporary files** merely because Maven can publish them. Once deployed, artifacts can be cached and persist long-term in repositories.

## 12. Sources JAR, Javadoc JAR, and Classifiers

Two common classifiers in the Java ecosystem are:

```text
fixture-kit-1.0.0-sources.jar
fixture-kit-1.0.0-javadoc.jar
```

Normally:
- **Maven Source Plugin** provides goals to create/attach a source JAR.
- **Maven Javadoc Plugin** provides goals to create/attach a Javadoc JAR.
- These files help IDEs, repositories, and users browse an artifact's sources/docs.

**Unlike a test JAR:** `sources.jar` typically contains Java source files; `tests.jar` from `jar:test-jar` typically contains **compiled test classes/resources**. Do not assume `-tests.jar` holds test sources or test documentation.

Separate **POM snippet** to create a sources artifact when the project picks an appropriate Source Plugin version:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>attach-sources</id>
            <goals>
                <goal>jar-no-fork</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **supplemental example** for Java projects, not required for the classifier lab. Once configured at an appropriate phase and built cleanly, Java sources are attached under classifier `sources`.

**Do not treat `-sources.jar`, `-javadoc.jar`, and `-tests.jar` as the same artifact.** Each classifier serves a distinct role; dependencies usually select only the exact artifact needed. IDEs can automatically fetch `sources`/`javadoc` attached artifacts when published according to convention.

## 13. JAR Manifest vs. Attached Artifacts: Common Confusions

`META-INF/MANIFEST.MF` is part of JAR contents. It may contain:
- `Manifest-Version`.
- `Main-Class` if configured for an executable JAR.
- `Class-Path` manifest attribute by design.
- `Multi-Release: true` when building a multi-release JAR.
- Other attributes added by Maven Archiver or plugins.

**Classifier belongs to Maven artifact coordinates and repository filenames**, not a mandatory manifest field.

| Observation | Accurate Meaning |
| --- | --- |
| JAR has `Main-Class` | Java launcher can locate the main entrypoint (dependencies are still needed). |
| File has `-tests.jar` suffix | Filename suggests convention; verify actual attached artifact. |
| POM dependency has `classifier=tests` | Maven resolves the corresponding variant; does not run tests just because of the name. |
| JAR has `module-info.class` | Explicit JPMS module metadata; not a classifier. |
| JAR has `Automatic-Module-Name` | Suggests a JPMS automatic module name; independent of Maven classifiers. |

If you copy a JAR and manually rename it `fixture-kit-1.0.0-tests.jar` without proper attachment/deployment under matching coordinates, Maven consumers still cannot resolve it. Conversely, a manifest need not mention the word “tests” for the artifact to be a valid test JAR.

## 14. Maven Reactor and Secondary Artifact Dependency Graphs

The reactor orders Maven projects based on dependency relationships and Maven's resolution rules. In the lab:
- `console-app` depends on `fixture-kit`.
- The producer must run goals to create/attach artifacts before the consumer needs them.
- With `mvn clean verify` from root, the entire producer builds through `package` before the consumer reaches test compilation.

**Do not confuse a Maven module with an artifact classifier.** One Maven module can produce multiple attached artifacts; adding a classifier **does not make Maven spawn another reactor project**.

### 14.1. If Running the Consumer Outside the Reactor

The command:

```bash
mvn -B -ntp -f console-app/pom.xml test
```

may fail if `fixture-kit` has not been installed/published in the repository Maven uses. On a developer machine where `mvn install` was run earlier for the producer, it might pass; on a clean CI runner, it fails. This is a **repository environment difference**, not something to fix by removing the classifier dependency.

### 14.2. If Running Root Only Through the test Phase

The command:

```bash
mvn -B -ntp clean test
```

can fail to resolve the test JAR in a fresh reactor because the producer has not yet passed `package`. **The right command for a clean lab build is `mvn clean verify`**, rather than configuring Surefire to skip consumer tests to hide the error.

### 14.3. What Does dependency:tree Help Check?

Once artifacts resolve, inspect the consumer's dependency graph using Maven Dependency Plugin:

```bash
mvn -pl :console-app dependency:tree
```

Look for both:
- `fixture-kit` as main JAR / `compile` scope.
- `fixture-kit` as classifier `tests` / `test` scope.

**Output formatting can vary across Maven Dependency Plugin versions.** Do not treat the order of tokens in CLI output as a fixed artifact coordinate syntax; check `groupId`, `artifactId`, `version`, `type`/`classifier`, and `scope` appropriately.

### 14.4. Version and Classifier Do Not Substitute for One Another

If the main JAR updates from `1.0.0` to `1.1.0`, the test JAR with classifier `tests` is normally also published at `1.1.0` from the same project. Consumers should not mix `fixture-kit:1.1.0` main JAR with `fixture-kit:1.0.0:tests` without verifying compatibility.

The lab uses `${project.version}` because producer and consumer share a unified version. With independent versioning, declare explicit versions or `dependencyManagement` deliberately.

## 15. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No `-tests.jar` after build | `jar:test-jar` not bound, did not reach `package`, or missing test output. | Check producer POM, goal logs, `target/test-classes`, and `mvn package`. |
| Consumer cannot find `...:tests` artifact | Producer has not built/installed/published attached artifact or wrong classifier used. | Verify exact file, GAV/classifier, and reactor/repository. |
| Consumer test reports `cannot find symbol SampleNames` | Test JAR missing from test classpath, or helper non-public / wrong package. | Check `<classifier>tests</classifier>`, `<type>test-jar</type>`, `test` scope, and `jar --list`. |
| Consumer main code cannot import `SampleNames` | Test JAR has `test` scope so it is absent from main compile classpath. | Move helper to a main module if it is production API; do not change scope just to bypass. |
| Consumer runs tests yet lacks JUnit | Producer's `test`-scoped dependencies do not propagate via attached test JAR. | Add JUnit dependency explicitly in consumer or extract a utility module. |
| `NoClassDefFoundError` from helper | Helper calls a `test`-scoped library present only in producer. | Check runtime test dependency tree and required libraries. |
| `jar:jar` runs again for secondary artifact and conflicts | Missing classifier or execution not declared separately. | Assign classifier and create a separate execution per JAR Plugin docs. |
| Manually created file not deployed by Maven | File not attached by any plugin. | Use an appropriate attachment plugin goal and verify repository artifacts. |
| Consumer does not auto-run producer test classes | Surefire does not scan test dependency JARs by default. | Use `dependenciesToScan` intentionally; do not confuse with helper reuse. |
| `mvn test` fails yet `mvn verify` passes | Test JAR is attached only in the `package` phase. | Build producer through `package` or install before consumer; check reactor. |
| Repository has `-tests.jar` yet code is wrong | Artifact contents may mismatch version/source. | Check actual JAR contents, version, local cache, and logs. |
| Classifier JAR exists yet lacks needed class | `includes/excludes` do not match compiled output. | Run `jar --list`; inspect package paths and build output. |

### 15.1. “Could not resolve artifact ...:tests”

Read the full error message: the artifact type may appear as `test-jar` or `jar` depending on Maven Resolver/type handlers. Check:
1. Did the producer run `jar:test-jar` in `package`?
2. Does `fixture-kit-1.0.0-tests.jar` actually exist?
3. Does the consumer dependency have the right `groupId`, `artifactId`, `version`, classifier `tests`, and type?
4. Did the reactor build the producer far enough in the same invocation?
5. If the consumer builds separately, was the artifact installed/deployed to an accessible repository?
6. Is a mirror/proxy/repository rule blocking that artifact?

**Do not use `-DskipTests` as a permanent “fix” for artifact resolution**; that flag controls test execution and does not ensure the test JAR exists.

### 15.2. “No test jar produced”

Check that `jar:test-jar` is bound in plugin executions, test classes/resources exist, `compiler:testCompile` ran, and the command reached `package`. Maven JAR Plugin has flags like `skipIfEmpty` and `skip`; when enabled, the test JAR may be omitted. In JAR Plugin 3.4.2, `maven.test.skip` relates to skipping the test JAR, so pipelines skipping test compilation/execution may also skip the attached test artifact.

### 15.3. “Tests run locally but fail in CI”

A developer machine may have stale classifier artifacts in `~/.m2` from an earlier build. Clean CI repositories immediately expose the missing test JAR. Build from the reactor root through `package/verify`, pin versions, publish explicitly, and avoid relying on personal local caches.

### 15.4. “Attachment exists yet deploy only publishes the main JAR”

Verify a plugin actually **attaches** the artifact to the Maven project rather than merely writing a file under `target`. Build Helper/plugins have `attach`/`skipAttach`/lifecycle execution nuances across versions. Inspect Maven deploy logs, target repository paths, and publish permissions; never assume a file existing on disk guarantees deployment.

## 16. skipTests, maven.test.skip, and Impact on Test JARs

In a standard Maven Java project:

```bash
mvn package -DskipTests
```

normally **skips Surefire test execution**, while the Maven Compiler Plugin still compiles `src/test/java`; thus `jar:test-jar` can still package compiled test classes.

By contrast:

```bash
mvn package -Dmaven.test.skip=true
```

normally **skips test compilation** and related test-runner plugins. The Maven JAR Plugin `test-jar` goal also honors the `skip` property `maven.test.skip`; therefore, do not expect a complete attached test JAR when building with this flag.

**Distinction:**
- `skipTests`: usually skips *running* tests, does not inherently skip building a test helpers JAR.
- `maven.test.skip=true`: can skip both test compilation and test-jar creation per standard plugins.
- `skipIfEmpty=true` on `jar:test-jar`: avoids creating an empty JAR, not equivalent to `skipTests`.
- `testFailureIgnore=true`: controls failure handling on test failures, not artifact attachment.

If consumers depend on a test JAR, design the pipeline so the producer actually builds and publishes it. A producer job skipping test compilation while a consumer job requests the `tests` JAR is a workflow contradiction.

## 17. Attached Artifacts in CI and Repositories

Recommended workflow:
1. Build the root reactor with `mvn -B -ntp clean verify` on a controlled JDK version.
2. Check test results for both producer and consumer.
3. Verify the main JAR and test JAR contain expected contents.
4. In publishing pipelines, run `install`/`deploy` with appropriate permissions instead of shell-copying into repositories.
5. Verify classifier artifacts appear in the repository alongside the same GAV/version.
6. In separate consumer jobs, declare the exact dependency variant and `test` scope.
7. Collect XML reports so CI accurately tracks how many tests ran.
8. Never use a test JAR as a backdoor to pull test-only libraries into production runtime.
9. Avoid publishing sensitive data in test fixtures, test resources, or diagnostic reports.
10. Keep versioning and retention policies consistent between the main artifact and attached classifiers.

### 17.1. Test Resources Can Carry Sensitive Data

Because `jar:test-jar` packages `target/test-classes`, test resources placed there can also be published. If `src/test/resources` contains:
- Real credentials.
- `.env` files containing tokens.
- Private fixtures with personal data.
- Undisclosed internal endpoints/connection strings.
- Database snapshots containing identifying information.

then **an attached test JAR can leak them** to the repository and anyone with download access. Inspect JAR contents with `jar --list`, enforce clean-fixture policies, and consider `includes/excludes`. Never assume “test-only” implies “private”.

### 17.2. Reproducibility and outputTimestamp

Maven JAR Plugin supports `project.build.outputTimestamp` to assist reproducible archive entries. For builds comparing hashes/versions, stabilize timestamps/inputs per reproducible-build policies. A classifier does not guarantee byte-for-byte reproducibility.

Example parent POM snippet:

```xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

This is an **illustrative XML snippet**, unnecessary for the basic lab. Reproducible builds also require controlling compiler/JDK/plugin versions, file ordering, encoding, and generated inputs; one property alone is not sufficient for every project.

## 18. When to Choose an Attached Test JAR vs. a Dedicated Module?

| Criterion | Attached Test JAR (`classifier=tests`) | Dedicated `test-support` Module |
| --- | --- | --- |
| Setup | Minimal config, add `jar:test-jar`. | Requires its own project/POM. |
| Source location | `src/test/java` of existing producer. | `src/main/java` of utility module. |
| Transitive test dependencies | Does not automatically carry producer `test` scope. | Clearly manages needed dependencies under normal utility scopes. |
| Versioning | Tied to producer version. | Can version independently or with the reactor. |
| Best suited for | A few simple helpers shared across modules. | Large fixtures/toolkits, shared APIs, many consumers and dependencies. |
| Risks | Test code/resources published accidentally; missing runtime deps. | Adds another artifact/lifecycle to maintain. |

**Guideline:** once helpers evolve into a shared library with a clear contract, treat it as a real library with an explicit POM, dependencies, and semantic versioning rather than forcing an attached `tests` JAR to serve every purpose.

## 19. Checklist Before Publishing a Classifier Artifact

- [ ] Clearly understood how main and secondary artifacts differ in classifier, extension, and contents.
- [ ] `maven-jar-plugin` version is pinned (lab uses `3.4.2`).
- [ ] `jar:test-jar` execution is bound to the proper lifecycle phase; project keeps `jar` packaging.
- [ ] Maven reaches `package` before consumers need the attached test JAR.
- [ ] `target/test-classes` holds the intended compiled classes/resources.
- [ ] `jar --list` confirms main JAR and test JAR contain the right sets of classes.
- [ ] Consumer dependency has exact GAV, classifier/type, and scope.
- [ ] Did not assume JUnit or `test`-scoped dependencies propagate through the test JAR.
- [ ] If scanning test classes inside a dependency JAR is needed, configured `dependenciesToScan` intentionally.
- [ ] Did not use `test`-scoped helpers in production code.
- [ ] No unintended duplicate classifier/type/version attachments.
- [ ] Secondary artifact is genuinely attached by a plugin, not merely a file with a matching name.
- [ ] `install`/`deploy` publishes secondary artifacts through proper repository workflows.
- [ ] No secrets or private datasets packaged in test resources.
- [ ] Tests/CI report accurate test counts and artifact versions.
- [ ] For custom classifiers, verified `includes/excludes` against compiled output.
- [ ] Clean CI builds do not rely on stale artifacts in the local repository.

## 20. Self-Check Questions and Answers

**Q1.** Is a classifier the same as a dependency scope?

**Answer:** No. A classifier selects an **artifact variant**; scope defines the dependency's **classpath context and transitivity**.

**Q2.** Which goal builds a JAR from `target/test-classes`?

**Answer:** `jar:test-jar` of the Maven JAR Plugin.

**Q3.** What is the default classifier of `jar:test-jar`?

**Answer:** `tests`.

**Q4.** For producer `fixture-kit:1.0.0`, what are the two main output JARs in the lab named?

**Answer:** `fixture-kit-1.0.0.jar` and `fixture-kit-1.0.0-tests.jar`.

**Q5.** Should the producer change `<packaging>jar</packaging>` to `test-jar`?

**Answer:** No. Use `jar` for the main artifact and attach the test JAR via a plugin execution.

**Q6.** Does `<type>test-jar</type>` mean the file has extension `.test-jar`?

**Answer:** No. Maven's type handler maps `test-jar` to the `.jar` extension with classifier `tests`.

**Q7.** Does a consumer declaring the main `fixture-kit` dependency in `test` scope automatically get the test JAR?

**Answer:** No. Without specifying the matching classifier/type, the dependency selects the main JAR.

**Q8.** Why does the lab consumer declare two dependencies with the producer's GAV?

**Answer:** One dependency pulls the **main JAR** for production code; the other selects the **test JAR** for test helper classes.

**Q9.** Why must the consumer also declare `junit-jupiter` separately?

**Answer:** `test`-scoped dependencies on the producer do not propagate automatically through an attached test JAR; the consumer needs JUnit to compile/execute its own tests.

**Q10.** Is `GreetingFormatterTest` inside the test JAR, and does the consumer run it automatically?

**Answer:** The test class can be inside the JAR since it compiled in the producer, yet the consumer does not run it automatically unless dependency test scanning is explicitly configured.

**Q11.** Does `mvn test` at the reactor root guarantee creating `-tests.jar`?

**Answer:** No. `jar:test-jar` binds to `package` by default; stopping at `test` may not attach the JAR yet.

**Q12.** Why is `mvn clean verify` suitable for the lab?

**Answer:** It drives the producer through `package` before the consumer needs the test JAR and runs unit tests in both modules.

**Q13.** What does `GreetingApp`'s main class print when run with the right classpath?

**Answer:** Exactly one line: `Hello, Application!`.

**Q14.** Does the classifier name `client` automatically filter API packages?

**Answer:** No. Contents depend on `includes/excludes` and plugin configuration; classifier is only a variant identifier.

**Q15.** If a script generates `target/custom.jar`, will Maven `deploy` automatically pick up that file?

**Answer:** Not guaranteed. A plugin must attach the artifact to the Maven project or use an equivalent publication mechanism.

**Q16.** Can a JSON file be attached with a classifier?

**Answer:** Yes, for instance via Build Helper Maven Plugin `attach-artifact` with `<type>json</type>` and `<classifier>schema</classifier>`, provided the file is generated before attaching.

**Q17.** How do `sources.jar` and `tests.jar` differ?

**Answer:** Sources JARs usually hold Java sources; test JARs hold compiled test classes/resources from `jar:test-jar`.

**Q18.** Must a classifier appear inside `MANIFEST.MF`?

**Answer:** No. It is Maven artifact coordinate metadata, not a mandatory standard manifest attribute.

**Q19.** Does `-DskipTests` necessarily stop creating the test JAR?

**Answer:** No. Skipping test execution still typically compiles test classes; `jar:test-jar` can continue packaging them if the build reaches `package`.

**Q20.** Should a test JAR containing real credentials in test resources be published?

**Answer:** No. Test JARs can be installed/deployed and downloaded from repositories, so fixtures must be free of sensitive data.

**Q21.** When reusable test helpers use many `test`-scoped libraries and serve many consumers, what solution should you consider?

**Answer:** Create a dedicated `test-support` module/library with sources in `src/main/java` and declare required dependencies explicitly.

## 21. Official Documentation for Cross-Reference

- [Apache Maven JAR Plugin 3.4.2 – jar:test-jar](https://maven.apache.org/plugins-archives/maven-jar-plugin-3.4.2/test-jar-mojo.html): goal creating the test-classes JAR; default phase `package`, classifier `tests`, input directory.
- [Apache Maven JAR Plugin 3.4.2 – Create Test JAR](https://maven.apache.org/plugins-archives/maven-jar-plugin-3.4.2/examples/create-test-jar.html): execution setup, dependency type/test classifier, and test-scoped transitivity limits.
- [Apache Maven JAR Plugin – Additional Attached JAR](https://maven.apache.org/plugins/maven-jar-plugin/examples/attached-jar.html): supplemental execution, `classifier`, and `includes/excludes`.
- [Apache Maven – Guide to Using Attached Tests](https://maven.apache.org/guides/mini/guide-attached-tests.html): reusing test JARs and `dependenciesToScan`.
- [Apache Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scope, type, and classifier in dependencies.
- [Apache Maven – Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `test-compile`, `test`, `package`, `install`, and `deploy`.
- [MojoHaus Build Helper – attach-artifact](https://www.mojohaus.org/build-helper-maven-plugin/attach-artifact-mojo.html): attaching non-JAR artifacts to a Maven project.
- [MojoHaus Build Helper – Usage](https://www.mojohaus.org/build-helper-maven-plugin/usage.html): configuring artifact `file`, `type`, `classifier`.
- [Apache Maven Source Plugin – Introduction](https://maven.apache.org/plugins/maven-source-plugin/): creating and attaching source JARs.
- [Apache Maven JAR Plugin – Manifest Customization](https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html): configuring JAR manifests, independent of artifact classifiers.