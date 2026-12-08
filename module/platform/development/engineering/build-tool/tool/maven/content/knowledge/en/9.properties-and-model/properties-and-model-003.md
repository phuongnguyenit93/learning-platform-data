# `project.basedir`, `build.directory`, and Output Paths in Maven

## 1. Objectives

In Maven, the **project directory**, **source directory**, and **build output directory** are distinct concepts. Because simple projects are usually built right where `pom.xml` lives, beginners often assume all paths are resolved relative to the terminal, or think `target/` is a fixed location that cannot be changed.

This lesson helps you:

- Understand `project.basedir`, `project.build.directory`, and related output paths.
- Locate `target/classes`, `target/test-classes`, JARs, and packaged resources.
- Use `mvn help:evaluate` and `help:effective-pom` to inspect effective paths.
- Intentionally change `build.directory` or `finalName`, and know what **does not automatically change**.
- Handle relative paths when invoking `mvn -f`, running Java from another directory, using IDEs/CI, and working with multi-module projects.
- Create and run a Java 17 example with clearly verifiable results.

Assumes JDK 17+ and a compatible Maven installation. Before practicing, verify using `mvn --version`, `java -version`, and `javac -version` from the exact terminal you will use.

## 2. `project.basedir`: Root of the Maven Project

`project.basedir` is the root directory of the **Maven project being evaluated**, usually the directory containing the corresponding `pom.xml`. In the POM, you reference it with the expression `${project.basedir}`.

Example:

~~~text
work/
└── path-demo/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
~~~

For the `path-demo` project, the value of `project.basedir` is the `work/path-demo` directory once resolved by Maven to a real path. It might look like `/home/student/work/path-demo` on Linux/macOS or `C:\work\path-demo` on Windows; you should not hardcode one machine's path into a shared POM.

Example **configuration snippet** in the POM:

~~~xml
<properties>
    <input.file>${project.basedir}/data/input.txt</input.file>
</properties>
~~~

This only declares a property named `input.file`; it **does not automatically create or open** `data/input.txt`. A plugin or program must be configured to use the property for the file to be accessed.

### `basedir` Is Not Synonymous with Working Directory

| Concept | Determined By | Context |
| --- | --- | --- |
| `project.basedir` | The Maven project's POM | Anchor root for project paths. |
| Shell current directory | Terminal location when invoking the command | Used to find files via shell relative paths. |
| `System.getProperty("user.dir")` | Working directory of the running JVM | May be where the packaged application was launched, not the POM directory. |
| Git/repository root directory | Repository layout | May contain multiple Maven projects or modules. |

If you are standing in `work/` and run:

~~~bash
mvn -f path-demo/pom.xml validate
~~~

Maven selects the POM inside `work/path-demo`. The project's `project.basedir` **is still the directory containing the POM**, and does not turn into `work/` just because the terminal is there.

To prove it yourself:

~~~bash
mvn -f path-demo/pom.xml help:evaluate -Dexpression=project.basedir -q -DforceStdout
~~~

The printed value depends on the machine; verify that the end of the path points to `path-demo`. Paths with spaces should be enclosed in quotes, such as `-f "my projects/path-demo/pom.xml"`.

## 3. `project.build.directory`: Root of Build Outputs

In Maven 3.x, the default build path is usually equivalent to:

~~~text
${project.basedir}/target
~~~

The property to inspect is **`project.build.directory`**; whereas in `pom.xml`, you configure it using `<build><directory>...</directory></build>`. You do not need to declare it if you want to keep the default.

A project that has run `mvn package` might have:

~~~text
path-demo/
├── pom.xml
├── src/main/java/...
├── src/main/resources/...
└── target/
    ├── classes/
    ├── test-classes/
    └── path-demo-1.0-SNAPSHOT.jar
~~~

The tree above is simplified: not every directory appears in a project without tests; Maven/plugins may also generate other metadata and reports.

`target/` is **generated output**, not where original source code is stored. `mvn clean` normally deletes outputs according to the Maven Clean Plugin configuration. Do not put unique files, irreproducible documents, or user data inside the build directory.

### Distinguishing Model Fields

| Property | Typical Default Value | Purpose |
| --- | --- | --- |
| `project.basedir` | Directory containing the POM | Root anchor of the project. |
| `project.build.sourceDirectory` | `src/main/java` | Main Java sources. |
| `project.build.testSourceDirectory` | `src/test/java` | Java sources for tests. |
| `project.build.resources` | List of resources, defaulting to `src/main/resources` | Declares application resources. |
| `project.build.testResources` | List of resources, defaulting to `src/test/resources` | Declares test resources. |
| `project.build.directory` | `target` | Root build output directory. |
| `project.build.outputDirectory` | `target/classes` | Processed main bytecode and resources. |
| `project.build.testOutputDirectory` | `target/test-classes` | Test bytecode and resources. |
| `project.build.finalName` | `artifactId-version` | Base name of the build artifact. |
| `project.reporting.outputDirectory` | `target/site` | Commonly used site/reporting output. |

The values in the table are only **common defaults**: parent POMs, profiles, and plugins can change them. `resources` and `testResources` are collections of resource descriptors, not just a single path string. Each plugin may also have its own output parameter, so do not assume every file created by every plugin resides under a single directory.

### From Source to Output

~~~text
src/main/java/com/example/App.java
       │
       │ compiler:compile
       ▼
target/classes/com/example/App.class
       │
       │ jar:jar with packaging=jar
       ▼
target/path-demo-1.0-SNAPSHOT.jar

src/main/resources/messages/hello.txt
       │
       │ resources:resources
       ▼
target/classes/messages/hello.txt
       │
       │ packaged into JAR
       ▼
Entry in JAR: messages/hello.txt
~~~

**Maven does not compile in-place where source code resides.** Compilation and resource-processing goals write results to the output directory; the packaging goal uses those outputs to produce the JAR. When changing where outputs are written, source directories do not necessarily change.

## 4. How Do `finalName` and Artifact Name Differ from `build.directory`?

With coordinates:

~~~xml
<groupId>org.example</groupId>
<artifactId>path-demo</artifactId>
<version>1.0-SNAPSHOT</version>
<packaging>jar</packaging>
~~~

The JAR created in the default output directory is usually named:

~~~text
target/path-demo-1.0-SNAPSHOT.jar
~~~

Maven usually derives the base name from `project.build.finalName`, which defaults to `${project.artifactId}-${project.version}`. Changing `<finalName>demo-app</finalName>` inside `<build>` can make the JAR file become `target/demo-app.jar`, **but the Maven coordinates remain `org.example:path-demo:1.0-SNAPSHOT`**.

The filename inside `target/` does not determine how the artifact is named in the local repository or a remote Maven repository. During `mvn install` or publishing, Maven uses the artifact coordinates and the repository's storage layout rules. Do not confuse `finalName` with `artifactId`, and do not confuse it with a directory path.

## 5. Complete Hands-On: Java 17 with Default Paths

Let's create the `path-demo` project with one Java class and one classpath resource. Required directory tree:

~~~text
path-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/
        │       └── example/
        │           └── App.java
        └── resources/
            └── messages/
                └── hello.txt
~~~

**Bash on Linux/macOS:**

~~~bash
mkdir -p path-demo/src/main/java/com/example
mkdir -p path-demo/src/main/resources/messages
cd path-demo
~~~

**PowerShell on Windows:**

~~~powershell
New-Item -ItemType Directory -Force -Path "path-demo\src\main\java\com\example" | Out-Null
New-Item -ItemType Directory -Force -Path "path-demo\src\main\resources\messages" | Out-Null
Set-Location path-demo
~~~

These commands only create directories. Create the contents of the three files below using a UTF-8 editor.

### 5.1. The `pom.xml` File

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>path-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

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
        </plugins>
    </build>
</project>
~~~

In this POM, `directory`, `outputDirectory`, `sourceDirectory`, and `finalName` **are not declared**. Maven will use the corresponding baseline configuration. We only pin the parameters needed for Java 17 and the two core plugins in the example. The default `jar` packaging can be inferred even if `<packaging>jar</packaging>` is omitted, though writing it explicitly helps learning.

### 5.2. The Java File `src/main/java/com/example/App.java`

~~~java
package com.example;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        try (InputStream input =
                     App.class.getResourceAsStream("/messages/hello.txt")) {
            if (input == null) {
                throw new IllegalStateException("Missing classpath resource");
            }
            String message =
                    new String(input.readAllBytes(), StandardCharsets.UTF_8).strip();
            System.out.println(message);
        }
    }
}
~~~

This is a complete Java 17 program with no dependencies outside the JDK. It intentionally reads the resource via the **classpath**, because when running from a JAR the resource is no longer a file in `src/main/resources` on the deployment machine.

### 5.3. The File `src/main/resources/messages/hello.txt`

~~~text
Maven output paths are clear!
~~~

The sample text has only one line. Trailing newline characters (if any) are removed by `String.strip()` in the example.

### 5.4. Build and Run from Default Output

Standing inside `path-demo/`, run:

~~~bash
mvn clean package
~~~

When Maven downloads the required plugins and compiles successfully, the log ends with `BUILD SUCCESS`. Key files will appear:

~~~text
target/
├── classes/
│   ├── com/example/App.class
│   └── messages/hello.txt
└── path-demo-1.0-SNAPSHOT.jar
~~~

This is not an exhaustive listing of every generated file. Test the classpath with the command:

~~~bash
java -cp target/classes com.example.App
~~~

**Exact stdout:**

~~~text
Maven output paths are clear!
~~~

Run from the newly built JAR:

~~~bash
java -cp target/path-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout is also:**

~~~text
Maven output paths are clear!
~~~

Use `-cp` instead of `java -jar`, because the example does not configure `Main-Class` in the manifest. Running successfully from both `target/classes` and the JAR proves the resource was copied and packaged properly.

List entries in the JAR if needed:

~~~bash
jar tf target/path-demo-1.0-SNAPSHOT.jar
~~~

In the output, look for `com/example/App.class` and `messages/hello.txt`. JAR entries do not have the `src/main/resources` prefix.

## 6. Inspecting Paths with `help:evaluate` and `effective-pom`

The Maven Help Plugin helps inspect **effective values**, rather than guessing from directory names. Inside `path-demo/`, run each command independently:

~~~bash
mvn help:evaluate -Dexpression=project.basedir -q -DforceStdout
mvn help:evaluate -Dexpression=project.build.directory -q -DforceStdout
mvn help:evaluate -Dexpression=project.build.outputDirectory -q -DforceStdout
mvn help:evaluate -Dexpression=project.build.testOutputDirectory -q -DforceStdout
mvn help:evaluate -Dexpression=project.build.finalName -q -DforceStdout
~~~

Conceptual values to observe:

~~~text
<project-directory>
<project-directory>/target
<project-directory>/target/classes
<project-directory>/target/test-classes
path-demo-1.0-SNAPSHOT
~~~

These five lines are **an illustration from five separate invocations**, not a single unified transcript. Path separators and absolute paths on your machine may differ.

To see the POM model combining source configuration, Super POM, parent, and profiles:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Find `<directory>`, `<outputDirectory>`, `<testOutputDirectory>`, `<sourceDirectory>`, and `<finalName>` in the generated file. If supported by the Help Plugin, try:

~~~bash
mvn help:effective-pom -Dverbose=true -Doutput=effective-pom-verbose.xml
~~~

Verbose mode can include origin annotation information. `effective-pom.xml` is a **report file**, not a place to edit project configuration. Depending on Maven/Help Plugin, network access may be needed to download the plugin on the first run.

Remember: a plugin can have its own output parameter. If the model specifies one location but files appear elsewhere, inspect the **plugin log** and the corresponding plugin configuration.

## 7. Changing `build.directory` to Another Directory

Suppose you want build outputs to reside in `build-output/`. **Replace the entire `<build>` element** in the POM from section 5 with:

~~~xml
<build>
    <directory>build-output</directory>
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
    </plugins>
</build>
~~~

This is a **replacement configuration snippet**, not a complete POM. Do not create two `<build>` tags at the same level in one project.

Run:

~~~bash
mvn clean package
mvn help:evaluate -Dexpression=project.build.directory -q -DforceStdout
mvn help:evaluate -Dexpression=project.build.outputDirectory -q -DforceStdout
~~~

With the sample project, key outputs will move to:

~~~text
build-output/
├── classes/
│   ├── com/example/App.class
│   └── messages/hello.txt
└── path-demo-1.0-SNAPSHOT.jar
~~~

Run the JAR at the new path:

~~~bash
java -cp build-output/path-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout:**

~~~text
Maven output paths are clear!
~~~

### What Changed and What Stayed the Same?

- `project.build.directory` changed from `target` to `build-output`.
- `project.build.outputDirectory` defaults based on the build directory, so it usually changes to `build-output/classes`.
- Main resource output goes along with output classes under the default Maven Resources Plugin configuration.
- `src/main/java`, `src/main/resources`, and `project.basedir` **do not automatically move**.
- Coordinates `org.example:path-demo:1.0-SNAPSHOT` do not change.
- `target/` from the previous build **may still exist**. `mvn clean` after a configuration change does not automatically scan previously used output directories. Do not accidentally run the old JAR and think the new configuration had no effect.

When old files need cleanup, verify the directory's origin and scope before deleting manually.

## 8. Changing `outputDirectory` and `finalName` Individually

Changing `build.directory` changes the output root. Maven also lets you adjust individual components, provided you understand the consequences.

### 8.1. `outputDirectory` — Where Main Classes/Resources Live

This is an XML snippet **placed inside `<build>`**:

~~~xml
<outputDirectory>${project.build.directory}/bytecode</outputDirectory>
~~~

If the build directory remains the default, the class output path will usually become `target/bytecode`. Compilation/packaging plugins follow the appropriate model fields unless configured separately. Changing `outputDirectory` **does not automatically change** `src/main/java`, the test output directory, or the JAR name.

For projects with specialized plugins, check the plugin's own output parameters to avoid assuming all files move together.

### 8.2. `finalName` — Name of the Packaged Product File

This is also a configuration snippet **inside `<build>`**:

~~~xml
<finalName>demo-app</finalName>
~~~

With `jar` packaging and the default build directory, the main JAR is usually named `target/demo-app.jar`. If the build directory was changed to `build-output`, the corresponding file is usually at `build-output/demo-app.jar`. However, **`artifactId` and `version` remain unchanged**.

Do not treat `finalName` as an absolute path to the JAR. It is a **base name**; the packaging plugin determines the extension, classifier, and output destination per configuration.

### 8.3. Checking Which Configurations Are Affected

~~~text
project.basedir                   = <project-directory>
project.build.directory           = <project-directory>/target
project.build.outputDirectory     = <project-directory>/target/classes
project.build.testOutputDirectory = <project-directory>/target/test-classes
project.build.finalName           = path-demo-1.0-SNAPSHOT
~~~

A `<directory>build-output</directory>` snippet usually pulls along paths that depend on `project.build.directory`. An `<outputDirectory>...</outputDirectory>` snippet directly affects class/resource output, not the entire system. A `<finalName>...</finalName>` snippet primarily changes the artifact filename.

## 9. Relative Paths, Absolute Paths, and Portability

### 9.1. Using Relative Paths with Clear Anchors

Inside `<build>`, the configuration:

~~~xml
<directory>build-output</directory>
~~~

typically lets each checkout use its own output directory beneath `basedir`. An explicitly anchored declaration is:

~~~xml
<directory>${project.basedir}/build-output</directory>
~~~

Both express the intent to place output inside the project when resolved normally by Maven. Avoid writing machine-dependent absolute paths like `C:\Users\someone\Desktop\project\target` or `/home/someone/project/target` into a shared POM, unless there is a specific environmental requirement.

The `${project.basedir}` syntax is a **Maven expression in the POM**, not shell variable expansion. To represent an `&` character inside XML content, escape it as `&amp;`.

### 9.2. With `mvn -f`, the Java Launcher Still Has Its Own Working Directory

If you are in the project's parent directory:

~~~bash
mvn -f path-demo/pom.xml package
~~~

Maven builds the `path-demo` project into the **project's** configured output. However, afterward:

~~~bash
java -cp target/path-demo-1.0-SNAPSHOT.jar com.example.App
~~~

may fail because the Java launcher resolves `target/...` relative to the **JVM's working directory at runtime**. While still standing in the parent directory, use:

~~~bash
java -cp path-demo/target/path-demo-1.0-SNAPSHOT.jar com.example.App
~~~

If the project changed its build directory, replace `target` with `build-output`. Rule: `-f` selects the POM for Maven, but **does not make the Java launcher automatically aware of Maven's basedir**.

### 9.3. In Multi-Module Projects

A repository might look like this:

~~~text
repo/
├── pom.xml
└── modules/
    ├── api/
    │   └── pom.xml
    └── service/
        └── pom.xml
~~~

If each module uses default outputs and the reactor is properly configured, directories are usually separate:

~~~text
repo/target/
repo/modules/api/target/
repo/modules/service/target/
~~~

`project.basedir` in each module corresponds to that module's own directory. It is **not always the Git root, nor always the aggregator's basedir**. A parent/aggregator with `pom` packaging may not produce a JAR, whereas `jar` modules produce their own artifacts.

Example from `repo/`:

~~~bash
mvn -pl modules/api -am package
~~~

The command selects the module and the reactor projects it needs via Maven's mechanism; it **does not change the `api` module's basedir** to the root project. Avoid forcing multiple modules to write to the same absolute output directory, as this risks overwriting each other's `classes`, reports, and plugin metadata, especially during parallel builds.

## 10. `target` vs. `~/.m2/repository`

This is a common confusion when learning Maven.

| Directory | Role |
| --- | --- |
| `target/` or `build-output/` | Build output right inside the project workspace. |
| `~/.m2/repository/` | Cache and Maven local repository, where dependencies are stored/installed; location is configurable. |
| Maven remote repository | Server for downloading dependencies or target for publishing artifacts per separate configuration. |

`mvn package` creates the artifact inside the build output directory; `mvn install` also places the artifact/POM into the local Maven repository by project coordinates. For example, a local repository might contain:

~~~text
~/.m2/repository/
└── org/
    └── example/
        └── path-demo/
            └── 1.0-SNAPSHOT/
                ├── path-demo-1.0-SNAPSHOT.jar
                └── path-demo-1.0-SNAPSHOT.pom
~~~

The illustrative tree omits auxiliary metadata files. `mvn clean` **does not delete the local repository**, and changing `build.directory` does not move this repository either. Changing the local repository location via Maven settings or `maven.repo.local` is a separate configuration.

## 11. Debugging When Output Paths Are Unexpected

Follow this order to avoid making wrong fixes:

1. **Check where the command is running:** look at the terminal's current directory (Bash: `pwd`; PowerShell: `Get-Location`) and whether `-f` is used.
2. **Identify Maven/JDK:** run `mvn --version`, noting that Maven Wrapper/IDE/CI may pick different versions.
3. **Query the effective model:** `help:evaluate` for `project.basedir`, `project.build.directory`, `project.build.outputDirectory`, and `project.build.finalName`.
4. **Inspect the merged POM:** `help:effective-pom`, parent, profiles, `pluginManagement`, and specific plugin configurations.
5. **Check the requested phase:** `mvn compile` compiles but does not necessarily create a JAR; `mvn package` reaches the packaging phase.
6. **Read plugin logs:** the actual goal may have its own `outputDirectory` or separate parameters.
7. **Verify actual files:** check the location and name of the new JAR to avoid using stale artifacts left over from a previous configuration.

If detailed logs are needed:

~~~bash
mvn -X package
~~~

`-X` prints debug information, which can expose paths, environment variables, and sensitive configuration. Share only reviewed log excerpts.

### Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `target/` missing after `mvn package` | `build.directory` was overridden or build did not succeed. | Query `project.build.directory` and read the log. |
| `ClassNotFoundException` after successful build | `java -cp` points to wrong dir/JAR or wrong fully qualified class name. | Check `outputDirectory`, `basedir`, and `com.example.App`. |
| `mvn -f` works but `java -cp target/...` fails | Java's CWD differs from the POM's basedir. | Adjust classpath relative to Java's working directory. |
| No JAR after `mvn compile` | `package` phase was not run. | Run `mvn package`. |
| Changed `finalName` but Maven coordinates stay the same | `finalName` only changes the base name of the build output. | Change GAV separately if you truly want to change artifact identity. |
| Both `target` and `build-output` exist | Old directory was not cleaned up after changing `directory`. | Use current output; delete old directory only after confirming it is safe. |
| Test report appears in an unexpected location | Test/reporting plugin has its own output parameter. | Check plugin config and goal log generating the report. |
| Resource exists in source but not in JAR | Resources not processed, excluded by `excludes`, or custom plugin. | Check `target/classes`, `jar tf`, and resource configuration. |
| Modules overwrite each other's files | Multiple modules assigned the same output path. | Separate output per module. |
| `mvn clean` does not clean a directory | Clean applies to current output and plugin configuration. | Inspect model and Maven Clean Plugin before editing. |
| IDE build works but CLI differs | Different Maven/JDK, working directory, profile, or settings. | Compare invocation/effective POM between environments. |

## 12. Hands-On Exercises and Acceptance Criteria

Follow sequentially:

1. Create the `path-demo` project and the three files from section 5.
2. Check `mvn --version` and run `mvn clean package`; note the actual output in `target/`.
3. Run `java -cp target/path-demo-1.0-SNAPSHOT.jar com.example.App` and confirm the single line `Maven output paths are clear!`.
4. Use `help:evaluate` to inspect `project.basedir`, `project.build.directory`, `project.build.outputDirectory`, and `project.build.finalName`.
5. Change `<directory>` to `build-output` per section 7; build and run using the new JAR path.
6. From the parent directory, run `mvn -f path-demo/pom.xml help:evaluate -Dexpression=project.basedir -q -DforceStdout`; confirm `basedir` still points to `path-demo`.
7. Run Java from the parent directory using a classpath prefixed with `path-demo/build-output/`.
8. Add `<finalName>demo-app</finalName>` inside `<build>` and observe the JAR filename changing while `groupId:artifactId:version` stays the same.
9. Give two reasons why multiple modules in a multi-module reactor should not share a single absolute output directory.

**Self-check:** How does `project.basedir` differ from `user.dir`? Is `build.directory` synonymous with `outputDirectory`? Why doesn't `mvn clean` delete `~/.m2/repository`? Does changing `finalName` change the artifact coordinates? Why can Maven `-f` build successfully while the Java launcher fails to find the class?

### Key Takeaways

**`project.basedir` defines the project root; `project.build.directory` defines the output root; `project.build.outputDirectory` defines where main bytecode/resources live; `project.build.finalName` defines the base name of the packaged artifact.** Maven resolves configuration via the effective POM and plugins, while the JVM needs a classpath aligned with the current working directory.

When encountering an unexpected path, **ask Maven for the effective value, check which plugin creates the file, and verify the real artifact**, instead of assuming a fixed `target` directory.

## Official Documentation

- Maven POM Reference: https://maven.apache.org/pom.html
- Maven Introduction to the POM: https://maven.apache.org/guides/introduction/introduction-to-the-pom.html
- Maven Help Plugin — `help:evaluate`: https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html
- Maven Help Plugin — `help:effective-pom`: https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html
