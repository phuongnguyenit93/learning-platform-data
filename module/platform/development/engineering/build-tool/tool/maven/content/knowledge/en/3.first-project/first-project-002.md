# Generating a Project from a Maven Archetype and Understanding the Scaffolding

## 1. Why Do You Need Scaffolding When Starting a Java Project?

Even a small Java project needs more than a single `App.java` file: it needs a directory layout that the build tool understands, Maven configuration, source code, tests, and a packaging setup. When creating each piece manually, beginners easily forget `pom.xml`, place tests in the wrong directory, use inconsistent Java versions, or end up with projects that have different layouts.

**Maven Archetype** helps initialize those starter files from a prebuilt **project template**. It saves repetitive setup steps while also giving you a chance to learn what components Maven expects in a project.

Lesson objectives:

1. Distinguish between an **archetype** (a template for generating a project) and the **build lifecycle** (the process of compiling, testing, and packaging).
2. Run the command to generate a Java project using `maven-archetype-quickstart`.
3. Understand the roles of `pom.xml`, `src/main/java`, `src/test/java`, `.mvn/`, and `target/`.
4. Update the scaffolded code for Java 17 and JUnit 5, run Maven, and verify the results.
5. Recognize the limitations of an archetype and the adjustments needed before building a real production application.

## 2. What Is an Archetype Really?

An **archetype** is a project template package that the Maven Archetype Plugin can read to generate directories/files and fill in details such as project name, package, and version. A template may contain:

- A `pom.xml` with group/artifact/version, dependencies, and build plugins;
- Java source structure, test directory, and sample classes;
- Initial Maven configuration or resource files;
- Parameter variables substituted into file contents and paths when the project is generated.

The `archetype:generate` goal belongs to the **Maven Archetype Plugin**. It is an *initialization step*; the generated project becomes your own source code, which you can modify as needed. You do not need to call `archetype:generate` every time you compile or run tests.

Comparison:

| Task | Typical command | Result |
| --- | --- | --- |
| Generate a new scaffold | `mvn archetype:generate` | Creates a new project with `pom.xml`, `src/...`, and sample files |
| Compile | `mvn compile` | Produces compiled classes in `target/classes` |
| Run unit tests | `mvn test` | Compiles tests and runs configured tests |
| Package | `mvn package` | Typically produces a JAR/WAR depending on `packaging` |
| Verify build | `mvn verify` | Runs the lifecycle up to the `verify` phase, including configured checks |

**An archetype is not a runtime framework or a dependency that a Java application imports.** Once generated, `pom.xml`, your code, tests, and any subsequent changes determine how the project is built.

Archetypes are especially useful when a team wants new projects to share a consistent foundation. Even so, a template that "runs out of the box" does not automatically mean it has the right architecture, security, tests, and release process for every problem.

## 3. Preparing Before Running the Command

You need JDK 17 or newer, Maven accessible from the terminal, and access to repositories so Maven can download plugins/archetypes on the first run. The example uses **Apache Maven Quickstart Archetype version 1.5**; this template includes configuration suited for Java 17 and JUnit Jupiter.

Check your environment:

```bash
java -version
javac -version
mvn -version
```

Pay attention to **`mvn -version`, which shows the JDK that Maven is actually running on**. If you just installed JDK 17 but Maven still points to an older JDK, check `JAVA_HOME` and `PATH`. On Windows, PowerShell, CMD, or an IDE's integrated terminal may pick up different environment variables.

Navigate to a **parent** directory intended for learning projects. For example, `projects/` is where you want the `first-maven-app/` subdirectory to be created. You do not need to create a POM or a Maven project in that subdirectory beforehand.

## 4. Generating a Project with `maven-archetype-quickstart`

### 4.1. Full Project Generation Command

Run the following as **a single line** in the parent directory. Wrapping each `-D...` argument in double quotes avoids certain argument-parsing issues in PowerShell on Windows while working across common shells:

```bash
mvn archetype:generate "-DarchetypeGroupId=org.apache.maven.archetypes" "-DarchetypeArtifactId=maven-archetype-quickstart" "-DarchetypeVersion=1.5" "-DgroupId=com.example" "-DartifactId=first-maven-app" "-Dversion=1.0-SNAPSHOT" "-Dpackage=com.example.first" "-DjavaCompilerVersion=17" "-DinteractiveMode=false"
```

After the command succeeds, Maven creates the `first-maven-app/` directory directly under your current location. On the first run, you may see Maven download plugins and artifacts from repositories. `BUILD SUCCESS` at the **generate** step only confirms that **scaffolding generation** succeeded; you must run test/build phases separately to verify that the sample code works.

The specific archetype here is `org.apache.maven.archetypes:maven-archetype-quickstart:1.5`. Specifying the exact version is helpful in learning materials so the project does not unexpectedly change due to a different archetype version. In particular, `javaCompilerVersion` is a parameter supported by **quickstart 1.5**; do not assume it is a universal parameter for every archetype.

### 4.2. Explaining the Parameters and the Two Sets of Coordinates

| Parameter | Role |
| --- | --- |
| `archetypeGroupId=org.apache.maven.archetypes` | Group publishing the **archetype** |
| `archetypeArtifactId=maven-archetype-quickstart` | Artifact name of the **archetype** |
| `archetypeVersion=1.5` | Version of the **archetype** |
| `groupId=com.example` | Group identifier of the **new project** |
| `artifactId=first-maven-app` | Artifact name and usually the project directory name |
| `version=1.0-SNAPSHOT` | Version of the **new project** |
| `package=com.example.first` | Java package used when generating source/test files |
| `javaCompilerVersion=17` | Sets the Java compilation level for the quickstart 1.5 template |
| `interactiveMode=false` | Disables prompting the user for each value during generation |

The three values `groupId:artifactId:version` are commonly called **GAV**. This lesson involves two independent GAVs:

- **Archetype:** `org.apache.maven.archetypes:maven-archetype-quickstart:1.5` — used as the template.
- **Generated project:** `com.example:first-maven-app:1.0-SNAPSHOT` — the future artifact identity of your project.

`package=com.example.first` does not have to equal `groupId=com.example`. It determines the `package com.example.first;` statement in Java and the corresponding `com/example/first` directory path. In practice, following a consistent naming convention for packages helps reduce confusion.

### 4.3. Why Are There Interactive and Non-Interactive Modes?

If you run only:

```bash
mvn archetype:generate
```

the Maven Archetype Plugin can display a catalog of templates and prompt you to choose an archetype, enter GAV and package, and confirm. This is convenient for exploring new templates, but hard to document with uniform results or integrate into automated scripts.

With `-DinteractiveMode=false`, you supply the required properties upfront. If an archetype requires additional properties that have no default values, the command may report missing parameters; read the error and supply them rather than assuming every archetype uses the exact same list of options.

Beyond quickstart, there are archetypes for Maven plugins, web applications, or organization-specific templates. **Choose the template suited to your goal**, because a Java console template does not automatically include a REST API, Spring Boot framework, or production operations setup.

## 5. Reading the Generated Structure and the Role of Each File

With quickstart 1.5 and `package=com.example.first`, the main part of the scaffold looks like:

```text
first-maven-app/
├── .mvn/
│   ├── jvm.config
│   └── maven.config
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── first/
    │                   └── App.java
    └── test/
        └── java/
            └── com/
                └── example/
                    └── first/
                        └── AppTest.java
```

**Key parts to distinguish:**

- **`pom.xml`:** the Project Object Model file, describing project identity, dependencies, versions, properties, and tasks Maven must execute.
- **`src/main/java`:** where Java code built into the application/library lives. `App.java` is a sample class that can be renamed and replaced with business code.
- **`src/test/java`:** where test code lives. `AppTest.java` is a sample test, helping establish the habit of running tests from the start.
- **`.mvn/maven.config`:** where project-level default Maven CLI options can be set. **`.mvn/jvm.config`** is for JVM options used when running Maven. Do not confuse these two files with the Maven Wrapper; the wrapper adds its own scripts/files.
- **`src/main/resources` and `src/test/resources`:** *conventional* directories for application/test resources when needed, even if quickstart does not pre-create empty directories.

The `package com.example.first;` statement and the `com/example/first` path are directly tied together. If you change the package in source files, you must update tests, imports, directory paths, and class names used when running where applicable.

### 5.1. Why Is `target/` Not There Yet?

An archetype generates **input source code and configuration**. Only when you run `mvn compile`, `mvn test`, or `mvn package` does Maven create intermediate outputs and artifacts under `target/`, such as:

```text
first-maven-app/
└── target/
    ├── classes/
    ├── test-classes/
    ├── surefire-reports/
    └── first-maven-app-1.0-SNAPSHOT.jar
```

`target/classes` holds compiled main classes; `target/test-classes` holds compiled test classes; `target/surefire-reports` holds test results when Surefire runs; the JAR file appears when packaging succeeds. These are **generated outputs** and are normally excluded from Git. Exact contents can vary depending on the phase and plugins.

### 5.2. Illustrating the Path from Archetype to Build Output

```text
Quickstart archetype 1.5
        |
        v
mvn archetype:generate
        |
        v
pom.xml + src/main/java + src/test/java + .mvn
        |
        v
You edit source, tests, and POM configuration
        |
        v
mvn clean verify
        |
        v
Compile -> Unit test -> Package -> Verify
        |
        v
target/classes + test reports + JAR
```

`App.java` and `AppTest.java` **are not mandatory Maven class names**. They are simply two sample classes from the template. What matters more is following the source/test directory layout and providing proper plugin and dependency configuration.

## 6. Understanding the Generated `pom.xml`

In the POM, the three fields representing project identity look like:

```xml
<groupId>com.example</groupId>
<artifactId>first-maven-app</artifactId>
<version>1.0-SNAPSHOT</version>
```

This is only an **excerpt**, not a complete standalone `pom.xml`. A real POM requires the `<project>` root element, `modelVersion`, and the appropriate configurations generated by the archetype.

Sections worth inspecting when first opening the POM:

1. **GAV and `packaging`:** identifies the artifact to be built. For a typical project, `packaging` defaults to `jar` if omitted.
2. **`properties`:** contains properties such as Java version, encoding, dependency versions, or shared configuration variables.
3. **`dependencies`:** declares libraries needed by main code or tests. Quickstart 1.5 uses JUnit Jupiter for tests; a dependency with `test` scope is normally not on the application's runtime classpath.
4. **`build/plugins`:** declares plugins directly for the build; **`pluginManagement`** manages plugin versions/configurations (not every plugin listed there executes automatically unless bound to a lifecycle or declared appropriately).

Scaffolding avoids writing a POM from scratch, but you still must review dependencies, plugins, Java release, repositories, and application requirements before long-term use. `javaCompilerVersion=17` configures the target Java output of **template 1.5**; it does not install JDK 17 automatically and does not enable an older JDK to compile Java 17 code.

Templates may include metadata or placeholder files that are not yet production-ready. Understand them before editing, especially when changing GAV or package, since those changes affect artifact filenames and fully qualified class names at runtime.

## 7. Java 17 Practice: Editing Sample Code, Running Tests, and Running the JAR

Work in the newly generated project. Completely replace the contents of the **two files** below; each code block is a standalone Java file at the stated path. Quickstart 1.5 already includes JUnit Jupiter for sample unit tests.

### 7.1. File `src/main/java/com/example/first/App.java`

```java
package com.example.first;

public final class App {
    private App() {
    }

    public static String greeting() {
        return "Hello from Maven!";
    }

    public static void main(String[] args) {
        System.out.println(greeting());
    }
}
```

The `App` class has a `greeting()` method for testing the return value and `main()` for printing the result. This is a valid Java 17 program; in fact, this code does not require Java 17-specific language features, but the project is configured to build targeting Java 17.

### 7.2. File `src/test/java/com/example/first/AppTest.java`

```java
package com.example.first;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void greetingReturnsExpectedText() {
        assertEquals("Hello from Maven!", App.greeting());
    }
}
```

`@Test` comes from JUnit Jupiter; `assertEquals(expected, actual)` verifies that the actual result matches the expected string. The name `AppTest` matches the naming pattern Maven Surefire normally scans for tests. The test shares the same package as the main source, so it can call `App.greeting()`.

### 7.3. Building and Running from the Right Directory

From the **parent directory** containing `first-maven-app/`:

```bash
cd first-maven-app
mvn clean verify
java -cp target/first-maven-app-1.0-SNAPSHOT.jar com.example.first.App
```

After `mvn clean verify` succeeds, main and test sources have been compiled, tests have run, the JAR has been created, and the lifecycle has reached the `verify` phase. This assumes dependencies/plugins can be downloaded and the archetype configuration was not mis-edited.

**Exact output of the final Java command**:

```text
Hello from Maven!
```

Do not expect identical full stdout for `mvn clean verify`: Maven prints plugin info, test summaries, total duration, and download messages depending on the environment. You can inspect the unit test reports under `target/surefire-reports/`.

**Why use `java -cp ... com.example.first.App`?** The default JAR in this example does not necessarily have `Main-Class` in its manifest to run via `java -jar`. `-cp` explicitly specifies where classes are located, followed by the fully qualified class name. For programs with runtime dependencies outside the JDK, you must add them to the classpath or configure an appropriate packaging approach, rather than assuming a basic JAR bundles all dependencies.

To keep the phases straight: `mvn test` compiles and runs unit tests; `mvn package` executes earlier phases (usually including tests) and then packages; `mvn verify` runs up to the `verify` phase with configured checks; `mvn clean verify` clears previous outputs before rebuilding. `generate` and `verify` solve two different tasks.

## 8. What Does Scaffolding Help With, and What Must You Still Decide?

Scaffolding provides **a consistent starting point**:

- Beginners know where to put main code, where to put tests, and which command to run to build.
- IDEs and Maven understand the same structure, reducing manual classpath assembly or custom compilation rules.
- `pom.xml` centralizes configuration so others can open the project and run builds without copying JARs by hand.
- A sample test is included, making it easier to build the habit of verifying changes.
- With shared team templates, new projects can be initialized following organizational conventions.

However, **an archetype cannot decide for developers** how to organize business packages, unit/integration test scope, application architecture, deployment mechanisms, security controls, and library version choices. After generating a project, you should:

1. Replace the sample code with real functionality and add meaningful tests.
2. Adjust GAV/package names for your organization from the beginning; changing them later after code is written requires updating every related import and class name.
3. Review/pin appropriate plugin versions, dependencies, and Java release; check security and licenses.
4. Set up the Maven Wrapper when consistent Maven versions are needed across developer machines and CI; the wrapper does not install or synchronize the JDK.
5. Add a project README, Git ignore rules for `target/`, CI, and environment configuration as needed.
6. Never regenerate an archetype directly over a project directory that already has substantial changes; generate into a separate location and selectively import content if needed.

For a Spring Boot application, the quickstart archetype is **a minimal Java template**, and does not automatically configure Spring Boot, starters, REST APIs, or server applications. Choose a dedicated initializer or specialized archetype if your real target is Spring Boot, and then inspect the generated POM and classes.

## 9. Common Errors and How to Identify Them

| Symptom | How to identify / resolve |
| --- | --- |
| `mvn` is not recognized | Check Maven/`PATH` or wrapper; verify with `mvn -version` |
| `mvn -version` shows the wrong JDK | Check `JAVA_HOME` and the actual terminal/IDE being used |
| `Could not resolve artifact` or Archetype Plugin download error | Check network, Maven Central or mirror, proxy, and archetype coordinates/version |
| Plugin still prompts interactively | Check `-DinteractiveMode=false` and other required parameters |
| Windows shell misparses `-D...` arguments | Wrap each parameter in double quotes as shown and run on a single line |
| Project not found after generation | Check the current directory before running the command; the project lives under the `artifactId` name |
| `The goal ... requires a project` when running a build | Did you `cd` into the directory containing `pom.xml`? |
| `invalid target release: 17` | Check the actual JDK in `mvn -version` and the POM's Java target |
| `target/` not visible after generate | You must run `mvn compile`, `mvn test`, or `mvn package/verify` |
| Tests run in the IDE but Maven does not detect them | Check `src/test/java` path, `AppTest` naming, JUnit Jupiter, Surefire, and test reports |
| `ClassNotFoundException` | Verify package, fully qualified class name, `target/classes`, or selected JAR |
| `no main manifest attribute` with `java -jar` | No entry point set in manifest; use `java -cp` or configure the appropriate plugin |
| Regenerating hits an existing directory | Do not overwrite modified sources; choose a different `artifactId` or parent directory |

When an error occurs, read the end of the Maven log and the first relevant root cause. Avoid deleting the entire `~/.m2/repository`, skipping tests, or disabling security checks just because of a single download or build failure.

## 10. Self-Check and Extension Exercises

**Exercise 1 — explain the scaffolding.** After generating the project, locate and describe `pom.xml`, `App.java`, `AppTest.java`, and `.mvn/`, then explain why `target/` appears after a build. Write down the **archetype** GAV and the **project** GAV side by side to see how they differ.

**Exercise 2 — verified modification.** Change `greeting()` to return a different string, update the corresponding assertion in `AppTest`, run `mvn clean verify`, and run `App` from the JAR. The output must match the new string.

**Exercise 3 — observe a failing test.** Temporarily change the expected value in `AppTest` to `"Wrong text"`, run `mvn test`, and inspect the report; then restore it. This exercise helps distinguish "scaffolding generated successfully" from "current code passes tests."

**Self-assessment questions:**

- When should you call `archetype:generate` again, and when do you only need `mvn test/package/verify`?
- Why does the command have both `archetypeArtifactId` and `artifactId` parameters?
- Which file describes how to build, which directory holds sources, and which directory holds outputs?
- Why does having `AppTest.java` in the scaffold not guarantee that the future application is adequately tested?
- When changing `package`, which paths, imports, and execution commands must you check?

If you can complete the exercises and explain these questions, you have understood the true role of an archetype: **creating a consistent starting point for a Maven project**, and then taking ownership of and growing that scaffold using Maven's lifecycle, source code, and real tests.

### Official Documentation

- [Maven in 5 Minutes — Quickstart 1.5 and building](https://maven.apache.org/guides/getting-started/maven-in-five-minutes.html)
- [Maven Quickstart Archetype — structure and specific parameters](https://maven.apache.org/archetypes/maven-archetype-quickstart/)
- [Introduction to Archetypes — concepts and templates](https://maven.apache.org/guides/introduction/introduction-to-archetypes.html)
- [Create a Project from an Archetype — Batch Mode](https://maven.apache.org/archetype/maven-archetype-plugin/specification/generate.html)
- [Introduction to the Build Lifecycle — phase/goal](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
