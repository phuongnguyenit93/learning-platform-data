# Convention over Configuration in Maven Project Design

## 1. Core Idea

**Convention over Configuration (CoC)** is a design principle: when many projects do the same task in a common way, the tool provides that way out of the box as the default. Developers only need to declare what differs from the defaults or information truly specific to their project.

Maven applies this principle to **directory structure, project model, build lifecycle, and binding plugins to build phases**. Instead of writing a custom script to locate sources, compile, run tests, and package, a project following conventions can run familiar targets such as **mvn test** or **mvn package**.

CoC does not mean "zero configuration." Maven still needs project identifiers, dependencies, appropriate tool versions, and any intentional overrides. The goal is to **keep configuration concise, predictable, and explicit where it affects reproducibility**.

## 2. What Does Maven Infer by Default from a Minimal POM?

The **pom.xml** file in the root directory describes the Project Object Model. For a simple standalone project, a POM can start like this:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>maven-convention-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
</project>
```

The three coordinates **groupId:artifactId:version** identify the artifact. Because **packaging** is omitted, Maven defaults to **jar**. With this packaging type, Maven has default plugin bindings across the lifecycle: processing resources, compiling Java, running tests, and creating a JAR at the corresponding phases.

The minimal POM above **illustrates the defaults**; it does not yet guarantee compiling for a specific Java version or running tests with a given framework. The hands-on example in Section 5 explicitly declares Java 17 and the test tooling.

## 3. Directory Structure Convention

```text
maven-convention-demo/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/              # Application source code
│   │   └── resources/         # Configuration and data shipped with the app
│   └── test/
│       ├── java/              # Test source code
│       └── resources/         # Test resources
└── target/                    # Build outputs; created by Maven as needed
```

By default, Maven reads application Java code from **src/main/java**, test code from **src/test/java**, copies application resources into **target/classes**, and copies test resources into **target/test-classes**. Main compiled classes also go into **target/classes**; compiled test classes go into **target/test-classes**. Packaged artifacts typically appear under **target/**.

Placing Java classes according to their package also matters. For instance, the class **vn.example.Greeting** resides at **src/main/java/vn/example/Greeting.java**. Maven does not require declaring this path in the POM when the project follows convention.

**Project design benefit:** newcomers opening the repository can immediately find application code, tests, and resources; IDEs, CI, and standard Maven plugins also recognize the structure consistently. The **target/** directory holds build-generated outputs and is normally added to **.gitignore**.

## 4. Build Lifecycle: Invoke a Phase, Maven Executes Preceding Steps

Maven has three commonly referenced built-in lifecycles: **default** (building the project), **clean** (cleaning build outputs), and **site** (generating a project information site). Each lifecycle consists of ordered phases; running a phase executes all phases preceding it **within the same lifecycle**.

| Command / phase | Practical meaning |
| --- | --- |
| **mvn validate** | Validates basic project information and structure. |
| **mvn compile** | Runs phases prior to **compile**, processes resources, and compiles main sources according to project-type bindings. |
| **mvn test** | Compiles test code and executes tests recognized by the test plugin; does not package a JAR. |
| **mvn package** | Runs up to the **package** phase, including the prior test step; with **jar** packaging, creates a JAR file. |
| **mvn verify** | Runs up to **verify**, executing checks bound to relevant phases; does not automatically provide every check type unless the corresponding plugin is configured. |
| **mvn install** | Runs up to **install**, putting the artifact into the local Maven repository for other projects to consume. |
| **mvn deploy** | Runs up to **deploy**; publishing to a remote repository requires appropriate URL and credentials configuration. |
| **mvn clean package** | Runs the **clean** phase of the clean lifecycle, then runs up to **package** of the default lifecycle. |

**A phase is distinct from a plugin goal.** For example, **package** is a phase; **jar:jar** is a goal of the Maven JAR Plugin. For a project with **jar** packaging, Maven binds default goals to phases such as **resources**, **compile**, **test**, and **package**. Changing packaging to **war** or **pom** changes the applicable behavior/bindings; you cannot assume every project always creates a JAR.

Maven follows conventions **for build ordering and invocation**, whereas concrete results depend on the effective POM, packaging, plugins, versions, profile configurations, and execution environment.

## 5. Complete Example: A Java 17 Project with Tests

Goal: build a simple application and a test using JUnit Jupiter. We **keep all default paths**, while declaring what Maven cannot infer: Java 17, the JUnit dependency, and the plugin versions needed to compile and run JUnit 5 reliably.

**Step 1 — pom.xml**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>maven-convention-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

There is no **sourceDirectory**, **testSourceDirectory**, **outputDirectory**, or manual configuration for the **jar:jar** goal: Maven uses convention. The **maven.compiler.release** property targets Java 17 APIs/bytecode; the environment running Maven must have a JDK supporting release 17. The JUnit dependency is only needed in **test** scope, and the specified Maven Surefire Plugin version supports running JUnit Platform tests.

**Step 2 — src/main/java/vn/example/Greeting.java**

```java
package vn.example;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Xin chào, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(message("Maven"));
    }
}
```

**Step 3 — src/test/java/vn/example/GreetingTest.java**

```java
package vn.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Xin chào, Maven!", Greeting.message("Maven"));
    }
}
```

The name **GreetingTest** matches the default test naming pattern recognized by Surefire. Run from the directory containing the POM, with Maven and JDK 17+ installed:

```bash
mvn clean verify
java -cp target/maven-convention-demo-1.0.0-SNAPSHOT.jar vn.example.Greeting
```

The first Maven command cleans the build directory, compiles sources, compiles/runs tests, and creates the JAR; **verify** completes successfully when all configured steps pass. The second Java command runs the class with the **main** method inside the JAR. **The output of that second Java command alone** is:

```text
Xin chào, Maven!
```

Do not use **java -jar** for this example: the default JAR does not have a **Main-Class** attribute declared in its manifest. To launch via **java -jar**, you need to configure the manifest/plugin or an appropriate packaging method.

## 6. When to Keep Defaults vs. Configure Explicitly?

| Component | Maven convention | When explicit configuration is needed |
| --- | --- | --- |
| Source and test code | **src/main/java**, **src/test/java** | Legacy projects forced to keep another layout; consider migrating to standard if possible. |
| Resources | **src/main/resources**, **src/test/resources** | Token filtering, selecting extra resources, or special processing is needed. |
| Packaging | **jar** when omitted | Web projects need **war**, aggregator/parent projects typically use **pom**. |
| Build outputs | **target/** directory, artifact name from coordinates | Different output naming or paths are required. |
| Java release | Cannot reliably infer desired Java version from installed JDK | Declare release/toolchain matching the target product and CI. |
| Dependencies | Maven downloads and resolves transitive dependencies | Must explicitly declare direct dependencies, versions/version management, and required scopes. |
| Testing | Test phases and plugins have discovery conventions | Need frameworks, supporting plugins, integration tests, or coverage policies. |
| Artifact distribution | **install** into the local repository | **deploy** to an organizational repository requires configuration and credentials. |

A project can be **properly configured** while still following CoC. The example above only declares the Java release, JUnit, and plugin versions; most of the build workflow is still inferred from convention.

In multi-module projects, the parent POM can manage dependency and plugin versions. **dependencyManagement** specifies versions/settings for dependencies where they are declared; it does not automatically add dependencies to every module's classpath. **pluginManagement** supplies versions/configurations when plugins are used or bound to the lifecycle; a custom goal will not run automatically simply by appearing in pluginManagement. Child modules should still follow the **src/main** and **src/test** layout unless there is a compelling reason not to.

## 7. Common Mistakes

1. **Placing source code in src/ or source/ and wondering why Maven does not compile it.** Maven looks in **src/main/java** by default. The preferred fix is moving files to the standard directory; only edit **build/sourceDirectory** when you genuinely must preserve a legacy layout.
2. **Assuming Maven automatically picks the right Java release on every machine.** The JDK running Maven and the target bytecode version are two separate decisions. Declare a compatible release, manage plugins, and verify on CI.
3. **Assuming mvn test is equivalent to mvn package.** The test phase runs before package, but invoking **test** does not execute subsequent phases.
4. **Assuming every Java test runs simply because it sits in the test directory.** You need a matching framework/engine, a test class name recognized by the plugin, and compatible Surefire/settings. Integration tests may need Failsafe with separate bindings.
5. **Confusing dependencyManagement with dependencies.** Declaring version management is not the same as declaring library usage; likewise, importing a package in source code does not make Maven download the dependency.
6. **Confusing the default JAR with an executable/fat JAR.** Packaging as a JAR does not automatically add **Main-Class** or bundle all dependent libraries. Running directly or building an uber JAR requires corresponding packaging configuration.
7. **Copying default plugin configurations into every POM.** Duplicating default path, execution, and output settings makes projects harder to maintain, especially across Maven/plugin upgrades. However, plugin versions, release requirements, and mandatory checks should still be controlled explicitly.
8. **Putting repository access secrets in the POM.** Credentials belong in environment/user **settings.xml** or CI secret management; a POM is not the place to store passwords.

## 8. How to Check Which Defaults Maven Is Actually Using

Instead of guessing why Maven runs a goal or picks a value, inspect the **effective POM**: the model resulting from merging the project POM, inheritance from parent/Super POM, and active profiles.

```bash
mvn help:effective-pom
mvn help:effective-settings
mvn -X test
```

- **help:effective-pom** helps compare POM settings after merging and inheritance.
- **help:effective-settings** lets you inspect effective settings (be careful when sharing output because environment settings may contain sensitive info).
- **-X** enables diagnostic debug logs to check which plugins/goals actually run; logs can be verbose and include environment details.

When tools or packaging approaches change, re-verify actual lifecycle behavior and plugin versions. For teams, you can commit **Maven Wrapper** into the repository to standardize the Maven version across developer machines and CI; the wrapper must be added to the project—it does not appear automatically from a minimal POM.

## 9. Applying CoC When Designing a New Maven Project

Start with a **pom.xml** with clear coordinates, choose the packaging matching your target, and create the standard source/test directories. Next, declare dependencies, Java version, test/plugin settings, and reproducibility requirements; keep sensible defaults intact and only add configuration for justified needs. Run **mvn clean verify** in CI to validate the entire path from compilation to testing and packaging.

When inheriting an existing project, compare each POM customization against Maven conventions: if a configuration merely repeats defaults, it can be simplified; if it reflects real business or technical requirements, keep it and document why briefly. The ultimate goal is **a project where others can accurately predict how it builds from its structure and POM**, while every important exception stands out clearly.
