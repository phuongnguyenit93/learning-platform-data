# Dependencies with Classifiers and Attached Test Artifacts in Maven

## 1. Why Does a Dependency Need a Classifier?

In Apache Maven, a typical project produces a primary artifact, such as `math-core-1.0.0.jar`. However, the same project version may need to publish **multiple related artifacts**:

- The primary JAR containing code from `src/main/java`;
- A JAR containing test classes and test resources from `src/test/java`;
- A sources JAR, a Javadoc JAR, or a specialized package for a specific purpose.

Secondary artifacts are distinguished by a **classifier**. A classifier is an extra label added to artifact coordinates, such as `tests`, `sources`, or `javadoc`. With the same `groupId`, `artifactId`, and `version`, the classifier tells Maven **which variant is needed**.

Example project:

```text
groupId:    com.example
artifactId: math-core
version:    1.0.0

Primary artifact:
    math-core-1.0.0.jar

Artifact with classifier "tests":
    math-core-1.0.0-tests.jar
```

Both files share **the same project and the same version**, yet have **different contents**. An artifact with classifier `tests` is not a copy of the primary JAR: in a `jar:test-jar` configuration, it normally packages compiled classes from the test directory.

**Lesson objective:** understand `classifier` in `<dependency>`, create an **attached test artifact** with the Maven JAR Plugin, consume that artifact from another module, and avoid confusing `test-jar` with `scope=test`.

## 2. Classifier, Type, Extension, and Scope: Four Different Things

Common dependency declaration:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>math-core</artifactId>
    <version>1.0.0</version>
    <classifier>tests</classifier>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

This is only a **snippet inside `<dependencies>` of the consuming POM**, not a complete POM file.

| Element | Meaning in Example | Must Not Be Confused With |
| --- | --- | --- |
| `groupId` | Publishing group `com.example` | Java package of every class inside the JAR |
| `artifactId` | Project name `math-core` | A separate name for the test artifact |
| `version` | Version `1.0.0` | JUnit or Maven version |
| `classifier` | Variant `tests` | A Maven build profile |
| `type` | `test-jar`: dependency type mapped to a `.jar` with classifier `tests` | Proof that tests ran |
| `scope` | `test`: present only on classpaths for compiling/running the consumer's tests | Information about the JAR's contents |

Two statements must be kept distinct:

- `<type>test-jar</type>` tells Maven **which artifact to look for**; Maven maps this type to a **`.jar` file with classifier `tests`**.
- `<scope>test</scope>` tells Maven **when the dependency is on the classpath of the project using it**. Scope neither creates a `-tests.jar` file nor selects a classifier.

Under Maven's dependency type mechanism, the following two forms point to the same JAR variant when the default classifier of `test-jar` is `tests`:

```xml
<!-- Approach A: type test-jar implies classifier tests -->
<dependency>
    <groupId>com.example</groupId>
    <artifactId>math-core</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <scope>test</scope>
</dependency>
```

```xml
<!-- Approach B: standard JAR with explicit classifier -->
<dependency>
    <groupId>com.example</groupId>
    <artifactId>math-core</artifactId>
    <version>1.0.0</version>
    <type>jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
```

In practice, documentation on **attached test JARs** often writes both `<type>test-jar</type>` and `<classifier>tests</classifier>` to make the intent explicit. If the publisher intentionally sets a different classifier, the consumer must declare the actual classifier rather than assuming `tests`.

## 3. What Is an Attached Test JAR?

A Maven Java project has two directories by convention:

```text
src/main/java/  -> target/classes/       -> primary JAR
src/test/java/  -> target/test-classes/  -> attached test JAR if configured
```

In Maven JAR Plugin, the **`jar:test-jar`** goal builds a JAR from **compiled test classes and test resources**. Under this goal's default configuration:

- packaging source: `${project.build.testOutputDirectory}`, normally `target/test-classes`;
- classifier: `tests`;
- default lifecycle phase binding: `package`;
- output resides in `${project.build.directory}`, normally `target`;
- the artifact is **attached** to the Maven project by default.

*Attach* means Maven registers the secondary JAR as an additional artifact of **the same Maven project**. When the project is properly `install`ed or `deploy`ed, the secondary artifact can also be installed into the local repository or published to a remote repository alongside the primary artifact.

For example, project `com.example:math-core:1.0.0` after `mvn package` can produce:

```text
math-core/target/math-core-1.0.0.jar
math-core/target/math-core-1.0.0-tests.jar
```

The first file contains application code; the second contains test classes/resources packaged by Maven. **Creating a test JAR does not mean running the tests inside that JAR on another project.** If you want to execute tests from a dependency, you need separate test runner configuration; the hands-on example below uses the test JAR as a **fixture/helper library** for the consumer's tests.

## 4. Configuring Maven JAR Plugin to Attach a Test Artifact

In the **producing** (publishing) module's POM, declare an execution for the `test-jar` goal:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.5.1</version>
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

This is a **configuration snippet** placed inside `<project>`, not a standalone `pom.xml` file.

Why does this configuration work?

1. `<executions><execution>` tells Maven to invoke the `test-jar` goal during the lifecycle.
2. `jar:test-jar` binds to the `package` phase by default, so adding `<phase>package</phase>` is not mandatory.
3. By the time `package` runs, Maven has passed `test-compile`; therefore test classes have been compiled into `target/test-classes` if there were no prior errors.
4. JAR Plugin uses the default classifier `tests` and attaches the new JAR file to the project.
5. With standard `jar` packaging, Maven also creates the primary JAR via the `jar:jar` goal of the default lifecycle.

You can add `<phase>package</phase>` explicitly for readability; the result is essentially equivalent. Avoid invoking `mvn jar:test-jar` directly on a project whose tests have not been compiled if you want a complete artifact: a direct goal call does not replace running through the appropriate lifecycle chain.

**Do not add a JAR Plugin execution without a classifier packaging the same contents as the default JAR** if the goal is merely to attach test classes. Attached artifacts must be distinguished, and `jar:test-jar` already provides the `tests` classifier by default.

## 5. Java 17 Hands-On Practice: Producer Supplies Fixtures, Consumer Uses Them

We create a multi-module project:

- `math-core` has production code `MathOps` and a testing helper `MathFixtures` in `src/test/java`.
- `math-consumer` uses `math-core`'s primary JAR when compiling application code, and uses `math-core-1.0.0-tests.jar` plus JUnit 5 in the consumer's own tests.

The result demonstrates that **a project can depend on both the primary JAR and the test JAR of the same artifact**.

### 5.1. Full Directory Tree

```text
attached-tests-demo/
├── pom.xml
├── math-core/
│   ├── pom.xml
│   └── src/
│       ├── main/
│       │   └── java/com/example/math/MathOps.java
│       └── test/
│           └── java/com/example/math/MathFixtures.java
└── math-consumer/
    ├── pom.xml
    └── src/
        ├── main/
        │   └── java/com/example/consumer/App.java
        └── test/
            └── java/com/example/consumer/MathConsumerTest.java
```

The `java/com/example/...` paths in the tree represent standard package layouts: actual files must reside at `src/main/java/com/example/...` or `src/test/java/com/example/...`.

### 5.2. Root File `attached-tests-demo/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>attached-tests-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>math-core</module>
        <module>math-consumer</module>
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
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.4</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.5.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

The root file is an **aggregator and parent POM**. `<modules>` tells the reactor which modules to build; `<pluginManagement>` pins plugin versions used by modules, yet **does not create the execution attaching the test JAR**. That execution is declared in `math-core`.

### 5.3. File `math-core/pom.xml` — Publishing Both JARs

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>attached-tests-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>math-core</artifactId>
    <packaging>jar</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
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

This is a **child POM**. It inherits `groupId`/`version` and `pluginManagement` settings from the root POM. The `test-jar` goal produces the attached artifact when the module completes `package`. The JAR Plugin version comes from the parent's `pluginManagement`.

**Note when creating the actual file:** the `xsi:schemaLocation` of this POM should include the **namespace URI** as its first part, just like the root POM. The proper form is `http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd`. Keep the exact value pair as in the root POM so XML editors and schema tools recognize it accurately.

### 5.4. File `math-core/src/main/java/com/example/math/MathOps.java`

```java
package com.example.math;

public final class MathOps {
    private MathOps() {
    }

    public static int doubleValue(int value) {
        return value * 2;
    }
}
```

`MathOps` is **production code**. This class is compiled into `math-core/target/classes` and packaged into the primary JAR `math-core-1.0.0.jar`.

### 5.5. File `math-core/src/test/java/com/example/math/MathFixtures.java`

```java
package com.example.math;

public final class MathFixtures {
    private MathFixtures() {
    }

    public static int expectedDoubleOf(int value) {
        return value + value;
    }
}
```

`MathFixtures` is a **test helper/fixture**, not an executable JUnit test. It resides in the producer's `src/test/java`, so Maven compiles it into `target/test-classes`. When `jar:test-jar` runs, `MathFixtures.class` is placed into the `-tests.jar` JAR.

The example intentionally uses only the Java standard library in the fixture to keep the structure clear and avoid adding producer test-only dependencies. In real projects, helpers may depend on JUnit, AssertJ, or Mockito; in that case, the consumer must manage needed dependencies explicitly (see Section 8).

### 5.6. File `math-consumer/pom.xml` — Using Primary JAR and Test JAR

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example</groupId>
        <artifactId>attached-tests-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>math-consumer</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>math-core</artifactId>
            <version>1.0.0</version>
        </dependency>

        <dependency>
            <groupId>com.example</groupId>
            <artifactId>math-core</artifactId>
            <version>1.0.0</version>
            <type>test-jar</type>
            <classifier>tests</classifier>
            <scope>test</scope>
        </dependency>

        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

The crucial detail here is **two dependencies sharing `groupId/artifactId/version` with different variants**:

- The first dependency has no classifier and uses the default `compile` scope: it provides `MathOps` for the consumer's main and test code.
- The second dependency specifies **classifier `tests`**, type `test-jar`, scope `test`: it provides `MathFixtures` solely for compiling/running the consumer's tests.
- The `junit-jupiter` dependency provides JUnit 5 to write and execute `MathConsumerTest`. Because JUnit is directly used by the consumer's test source, declaring it directly is appropriate.

**Do not replace the primary dependency with only a `test-jar` dependency** if the consumer's `src/main/java` code still needs `MathOps`: the `-tests.jar` JAR does not package `src/main/java` classes.

### 5.7. File `math-consumer/src/main/java/com/example/consumer/App.java`

```java
package com.example.consumer;

import com.example.math.MathOps;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Double 7 = " + MathOps.doubleValue(7));
    }
}
```

`App.java` uses `math-core`'s **primary JAR**. Compiling main code does not need `MathFixtures`, consistent with the `test-jar` dependency having only `scope=test`.

### 5.8. File `math-consumer/src/test/java/com/example/consumer/MathConsumerTest.java`

```java
package com.example.consumer;

import com.example.math.MathFixtures;
import com.example.math.MathOps;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MathConsumerTest {
    @Test
    void comparesAgainstSharedFixture() {
        int input = 7;
        assertEquals(
            MathFixtures.expectedDoubleOf(input),
            MathOps.doubleValue(input)
        );
    }
}
```

This test uses:
- `MathFixtures` from the producer's **attached test JAR**;
- `MathOps` from the producer's **primary JAR**;
- `@Test` and `assertEquals` from **JUnit 5**, the consumer's own dependency.

When Surefire runs `MathConsumerTest`, the comparison is `14 == 14` and the test passes. There is no `System.out.println` in the test; do not assume it prints `14` to stdout.

### 5.9. Running Maven and Verifying Artifacts

At the **`attached-tests-demo` root directory**:

```bash
mvn -version
mvn -B -ntp clean verify
```

Maven uses the **reactor** to build the parent and two modules according to actual dependencies. `math-core` is built before `math-consumer`, including the `package` phase where the test JAR is attached. `math-consumer` then resolves the `tests` dependency and executes its own tests.

If the build succeeds, files to inspect include:

```text
math-core/target/math-core-1.0.0.jar
math-core/target/math-core-1.0.0-tests.jar
math-consumer/target/math-consumer-1.0.0.jar
math-consumer/target/surefire-reports/
```

Inspect **JAR contents** using the `jar` command bundled with the JDK:

```bash
jar tf math-core/target/math-core-1.0.0.jar
jar tf math-core/target/math-core-1.0.0-tests.jar
```

The primary JAR should contain `com/example/math/MathOps.class`. The test JAR should contain `com/example/math/MathFixtures.class`. Other manifest/metadata files may appear; do not predict the entire list.

Run the application from the root directory on Linux/macOS:

```bash
java -cp "math-consumer/target/classes:math-core/target/classes" com.example.consumer.App
```

**Exact stdout** of the `java` command:

```text
Double 7 = 14
```

On Windows PowerShell, the classpath separator is a **semicolon**, not a colon:

```powershell
java -cp "math-consumer\target\classes;math-core\target\classes" com.example.consumer.App
```

Because the example does not declare `Main-Class` in the manifest and `math-consumer` depends on `math-core`, do **not** assume `java -jar math-consumer/target/math-consumer-1.0.0.jar` runs on its own. Running with an appropriate classpath or configuring application distribution is a separate step.

## 6. Key Lifecycle Point: `test-jar` Is Attached at `package`

The `jar:test-jar` goal binds to the **`package`** phase by default. This leads to a consequence:

```text
test-compile -> test -> package
                         |
                         +--> jar:jar (primary JAR)
                         +--> jar:test-jar (classifier tests JAR)
```

This is a **simplified diagram**, omitting many intermediate phases. The goal is to show that after `test-compile` Maven has the test classes, yet the **attached test JAR is normally not ready until the `package` phase**.

| Command | Expected Result |
| --- | --- |
| `mvn test` in producer | Compiles and runs tests; **does not necessarily create `-tests.jar`** |
| `mvn package` in producer | Runs prior steps, produces primary JAR and test JAR if plugin is configured |
| `mvn install` in producer | Produces both JARs and installs them into the local repository |
| `mvn deploy` in producer | Produces and can publish attached artifacts to remote repo if config/credentials are valid |
| `mvn clean verify` at reactor root | Producer goes through `package`, then consumer can use the attached artifact |
| `mvn -pl math-consumer -am verify` | Selects consumer and needed modules, building through `verify` so producer has its test JAR |

A common mistake is running from the root:

```bash
mvn -pl math-consumer -am test
```

The command above **can fail when the `tests` artifact is needed**: the reactor only ran through `test` for the producer, while the `test-jar` execution bound to `package` has not run yet. When the consumer needs the classified artifact, Maven lacks the corresponding attached file. To build both producer and consumer with this setup, use `package`/`verify` or `install` as appropriate.

**Note:** if the test JAR was already installed into the local repository from a prior build, the behavior can differ, so when diagnosing run from a clean environment and check the exact artifact/version being resolved. Do not rely on stale cache to prove a reactor configuration is correct.

## 7. Installing and Using in Another Project

If the consumer is in a separate repository outside the reactor, ensure the producer **has published the artifact** where the consumer can resolve it.

Simple approach on the same machine: from the producer module run:

```bash
mvn -f math-core/pom.xml -B -ntp clean install
```

After success, two artifacts normally appear in the Maven local repository:

```text
~/.m2/repository/com/example/math-core/1.0.0/
    math-core-1.0.0.jar
    math-core-1.0.0-tests.jar
    math-core-1.0.0.pom
```

This is the **typical** default local repository path. If the user configures `settings.xml` or `-Dmaven.repo.local`, the location differs; if Maven Resolver uses a custom storage layout, do not manipulate files manually based on this layout.

You can test the consumer standalone:

```bash
mvn -f math-consumer/pom.xml -B -ntp clean verify
```

Because the producer was `install`ed beforehand, the consumer can resolve both the primary JAR and the test JAR at the same version. Installing the parent POM separately may also be necessary in other setups, though in this example the parent can still be found via `../pom.xml` while directories remain intact.

To use on another CI machine, you must **deploy** the producer to a remote repository and ensure the classified artifact is stored/shared with access permissions. Merely having the test JAR file in `target` on the producer's machine **is not enough** for another project to download it automatically with Maven.

If Maven reports missing `math-core:jar:tests:1.0.0`, do not manually rename JARs in `target`. Verify that the producer attached, installed/deployed that version, and the consumer uses the right classifier/type/version.

## 8. Important Limitation: Test Dependencies Are Not Automatically Propagated with a Test JAR

Suppose the producer's `src/test/java` uses JUnit, AssertJ, or Mockito. The producer may declare those dependencies with `<scope>test</scope>`.

When a consumer depends on `math-core-1.0.0-tests.jar`, the producer's test-only dependencies **are not automatically pulled across as a full set of transitive test dependencies**. Maven restricts transitivity of the `test` scope. This limitation is explicitly highlighted by Apache Maven in its guide on using attached test JARs.

Consequences:

- The consumer must directly declare libraries used by its tests/helpers, e.g., `org.junit.jupiter:junit-jupiter`.
- If a public helper from the producer has signatures containing types from a `test`-scoped library, the consumer must also supply the required library to compile/test.
- `jar:test-jar` only packages **test classes/resources**; it does not bundle JUnit/Mockito into the JAR and does not replace dependency management.
- Versions of test libraries must be managed explicitly to prevent classpath conflicts.

In the Section 5 example, `MathFixtures` does not depend on JUnit or Mockito, so the consumer only needs to add JUnit to **run the tests written by the consumer itself**, and needs no extra libraries to call the fixture.

### When Should You Create a Dedicated `test-support` Module?

If many modules depend on test helpers that have complex dependencies, a **dedicated module for test utilities** is usually easier to maintain:

```text
math-test-support/
└── src/main/java/com/example/testing/MathFixtures.java
```

Then:
- Helpers are compiled as **main code of the `test-support` module**;
- Libraries required for the helpers to work can be declared at appropriate scopes in that module;
- Consumers depend on `test-support` with normal `<scope>test</scope>`.

This is also the approach recommended by official Maven documentation when you want to reuse test classes while keeping transitive dependencies properly managed. **Trade-off:** adds one more Maven module/artifact, yet makes dependency boundaries much clearer.

## 9. Custom Classifiers and Other Attached Artifacts

Classifier `tests` is the default for the `jar:test-jar` goal, yet you can change the classifier in the goal configuration:

```xml
<execution>
    <id>attach-test-fixtures</id>
    <goals>
        <goal>test-jar</goal>
    </goals>
    <configuration>
        <classifier>test-fixtures</classifier>
    </configuration>
</execution>
```

This is an **execution snippet** to place inside the producer's Maven JAR Plugin, not a standalone POM file. If used instead of the `attach-tests` execution, the secondary JAR name may be `math-core-1.0.0-test-fixtures.jar`. The consumer must point to the exact variant:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>math-core</artifactId>
    <version>1.0.0</version>
    <type>jar</type>
    <classifier>test-fixtures</classifier>
    <scope>test</scope>
</dependency>
```

Here `type=jar` with an explicit classifier is used to precisely target the custom variant. **Do not keep the default `tests` classifier in the consumer if the producer changed it to `test-fixtures`.**

For secondary artifacts other than test classes, Maven JAR Plugin can also attach another JAR using the `jar:jar` goal with a separate execution and a classifier such as `client`. Do not arbitrarily swap the `test-jar` goal for `jar` if you actually want to package `target/test-classes`: the two goals have different default source directories.

A classifier **is not**:
- a Maven profile (not enabled with `-Ptests` unless the project itself declares a profile with that ID);
- a dependency scope;
- a file extension;
- a new version;
- a default classifier automatically generated by Maven for every project.

For a classified artifact to exist, **the producer must actually build and attach/publish it**. Simply writing `<classifier>tests</classifier>` in the consumer will not make the producer generate the corresponding JAR.

## 10. Managing Versions When Using Classifiers

When using `dependencyManagement`, Maven identifies a dependency variant by the combination of `groupId`, `artifactId`, `type`, and `classifier`. Therefore, a management entry for the primary JAR does not necessarily manage the test-JAR variant properly.

Example **XML snippet** in a parent POM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example</groupId>
            <artifactId>math-core</artifactId>
            <version>1.0.0</version>
            <type>test-jar</type>
            <classifier>tests</classifier>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Once proper version management is in place, the consumer can declare `test-jar` without repeating the version:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>math-core</artifactId>
    <type>test-jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
```

**These snippets only illustrate dependency management**; they neither add the dependency to the consumer automatically nor create the attached test artifact in the producer. The test JAR still must be produced by the appropriate plugin/lifecycle.

## 11. Does a Test JAR Automatically Make the Test Runner Scan and Run Packaged Tests?

**Do not assume so.** Under normal Maven Surefire configuration, the plugin focuses on finding tests in the compiled test classes output of **the project currently running**. A dependency JAR may be on the test classpath, yet `@Test` classes inside it are not automatically discovered and run as the consumer's tests.

When you actually want the consumer to **run tests located inside a dependency test JAR**, Maven Surefire supports the `dependenciesToScan` parameter (check exact version and syntax against your Surefire version):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <dependenciesToScan>
            <dependency>com.example:math-core:test-jar:tests</dependency>
        </dependenciesToScan>
    </configuration>
</plugin>
```

This is a **plugin snippet** to add inside `<build><plugins>` of the consumer if the goal changes to scanning tests inside a dependency. Do not insert a duplicate `<build>` block into the same POM.

In the runnable example of Section 5, we **do not need `dependenciesToScan`** because `MathFixtures` is only a helper, whereas `MathConsumerTest` is a test located in the consumer's `src/test/java` and discovered automatically by Surefire.

## 12. Common Mistakes and How to Investigate

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `Could not find artifact ...:jar:tests:...` | Producer has not attached/published `-tests.jar`, wrong version or classifier | Check `jar:test-jar` execution, run `package`/`install`, verify filenames and local/remote repo |
| Producer has `target/test-classes` yet lacks `-tests.jar` | Ran `test` without reaching `package`, or `test-jar` not configured | Run `mvn package` with proper plugin execution |
| Consumer imports `MathOps` yet cannot see `MathFixtures` | Consumer depends only on primary JAR, missing classifier `tests` | Add `test-jar` dependency with `test` scope and matching coordinates |
| Consumer sees `MathFixtures` yet `src/main/java` cannot import it | `test-jar` dependency has `scope=test` | Correct classpath boundary: test fixtures are not for main source |
| Consumer cannot see `MathOps` when adding only `test-jar` | Test JAR does not contain `src/main/java` code | Add primary JAR dependency if code needs it |
| `mvn -pl math-consumer -am test` fails | Test JAR attaches at `package` yet reactor only ran up to `test` | Use `-am verify`/`package`, or install producer artifact beforehand |
| Test helper lacks JUnit/Mockito when consumer compiles tests | Producer's `test` scope does not fully propagate via test JAR | Declare needed test dependencies in consumer |
| Test classes inside attached JAR are not executed | Surefire does not scan all dependency JARs by default | Consider `dependenciesToScan` if you genuinely need to re-run those tests |
| Consumer resolves stale classified JAR | Local repository has previously installed build with same version yet different output | Check reactor, artifact timestamp/hash, and versioning process; avoid republishing releases with changed contents |
| Secondary JAR has custom classifier yet consumer uses `tests` | Classifier mismatch between producer and consumer | Use matching classifier on both sides |
| Empty test JAR | No matching test classes/resources or test compilation was skipped | Check `src/test/java`, `target/test-classes`, skip settings, and `jar:test-jar` |
| Enabled `-Dmaven.test.skip=true` and test JAR is missing | Test compilation/`test-jar` may be skipped | Avoid skipping test compilation when packaging fixtures |
| `mvn deploy` does not publish secondary JAR | Artifact was not attached, or deploy config/permissions error | Check attached artifacts in build and target repository |

**Diagnostic workflow:**

1. Check whether the producer POM has `maven-jar-plugin` with the `test-jar` goal in `executions`.
2. Build the producer at least through `package`; look for `target/<artifactId>-<version>-tests.jar`.
3. Use `jar tf` to check that the file contains the expected `.class` files and test resources.
4. Check that the consumer dependency has the right `groupId`/`artifactId`/`version`/`classifier`/`type`/`scope`.
5. In a reactor build, verify the invoked phase reaches `package` for the producer before the consumer needs the attached JAR.
6. If there are classpath errors, inspect the dependency tree with `mvn dependency:tree` and review `test`-scoped dependencies that must be declared directly.
7. Once fixed, run `mvn -B -ntp clean verify`, inspect exit code, Surefire reports, and avoid mixing Maven logs with program stdout.

## 13. Self-Check Exercises

1. For project `com.example:math-core:1.0.0`, what are the filenames of the primary JAR and the JAR with classifier `tests`?
2. What two different things do `<classifier>tests</classifier>` and `<scope>test</scope>` determine?
3. Why might a module have `target/test-classes` yet not have `math-core-1.0.0-tests.jar`?
4. Which plugin configuration must be added for Maven to attach test classes as a secondary artifact during the `package` phase?
5. If `math-consumer` wants to call `MathOps` in main source and `MathFixtures` in tests, which dependencies does it need?
6. To what extension and classifier does Maven map `<type>test-jar</type>` by default?
7. When a producer has a `test`-scoped Mockito dependency, why shouldn't the consumer expect the test JAR to bring along all transitive dependencies?
8. Why can `mvn -pl math-consumer -am test` fail even when `mvn -pl math-consumer -am verify` succeeds?
9. Why does adding a test JAR to `<dependencies>` not mean Surefire will execute every test inside that JAR?
10. If helpers are widely reused and have many dependencies, what advantages does a separate `math-test-support` module provide?

**Conclusion:** Classifiers let Maven distinguish **multiple artifacts belonging to the same project/version**. For test classes, the producer uses `maven-jar-plugin` and the `test-jar` goal to create an **attached `-tests.jar`** artifact during the `package` phase; the consumer uses it via a dependency with classifier `tests` (usually alongside type `test-jar`) and `test` scope. Distinguish **artifact selection**, **classpath scope**, **when the artifact is created**, and the fact that **test dependencies do not automatically propagate in full**.

## Official Apache Maven Documentation

- [Maven JAR Plugin — How to create a JAR containing test classes](https://maven.apache.org/plugins/maven-jar-plugin/examples/create-test-jar.html)
- [Maven JAR Plugin — jar:test-jar goal and classifier/phase parameters](https://maven.apache.org/plugins/maven-jar-plugin/test-jar-mojo.html)
- [Apache Maven — Guide to using attached tests](https://maven.apache.org/guides/mini/guide-attached-tests.html)
- [Apache Maven — Dependency types, classifiers, and test-jar mapping](https://maven.apache.org/repositories/dependencies)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
