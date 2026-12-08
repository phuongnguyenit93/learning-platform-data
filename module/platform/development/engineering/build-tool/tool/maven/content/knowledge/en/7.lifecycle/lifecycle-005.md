# Maven Lifecycle: process-resources, compile, and process-classes

## 1. Three Consecutive Phases Solving Three Different Jobs

When Maven builds a Java project, `.java` source code and resources such as `.properties` do not go straight into a JAR. In the **default lifecycle**, the three phases `process-resources`, `compile`, and `process-classes` sit consecutively in that order and prepare outputs for the subsequent testing and packaging steps.

| Phase | Purpose | Typical Goal with `<packaging>jar</packaging>` | Default Output |
| --- | --- | --- | --- |
| `process-resources` | Copy and process application resources | `resources:resources` | Resources from `src/main/resources` placed into `target/classes` |
| `compile` | Compile main Java code | `compiler:compile` | `.class` files in `target/classes` |
| `process-classes` | Further process results after compilation, if needed by the project | **No default goal** with `jar` packaging | Not guaranteed to create new files; depends on goals you bind yourself |

Most common pitfall: **`process-classes` is a built-in phase, but it does not automatically “process bytecode” for every Java application.** To do work at this phase (for example bytecode instrumentation/enhancement, inspection, or generating metadata from compiled classes), the project must have a plugin goal actually bound to that phase.

After this lesson, you will know how to verify the order of these three phases in Maven 3.9.x with a runnable Java 17 project, inspect the contents of `target/classes`, see resource filtering in action, understand when `process-classes` is needed, and distinguish phase commands from direct plugin goal invocations.

## 2. Position in the default Lifecycle

Abbreviated Maven 3 sequence:

~~~text
validate
   |
initialize
   |
generate-sources -> process-sources -> generate-resources
   |
process-resources       resources:resources
   |                    copy/filter resources
   v
compile                 compiler:compile
   |                    Java source -> bytecode
   v
process-classes         custom-configured goal (if any)
   |                    post-processing after compilation
   v
generate-test-sources -> process-test-resources -> test-compile
   |
test                    surefire:test (with jar packaging)
   |
package                 jar:jar (with jar packaging)
~~~

The diagram is abbreviated to focus on the three phases: in practice there are also phases such as `process-test-sources`, `generate-test-resources`, `process-test-classes`, and `prepare-package`. In the default lifecycle, Maven runs phases in their defined order. When you invoke:

~~~bash
mvn process-resources
mvn compile
mvn process-classes
~~~

- `mvn process-resources` runs the default lifecycle **up to the end of process-resources**. With `jar` packaging, the default resources goal is invoked.
- `mvn compile` passes through `process-resources` and then `compile`. Hence, when compiling Java, needed resources have already had a chance to be copied beforehand.
- `mvn process-classes` runs through **both preceding phases** and then `process-classes`. If no goal is bound at `process-classes`, Maven can complete this phase without doing anything extra.
- `mvn package` runs the preceding phases, including these three, then continues to testing and packaging; in a normal `jar` project with tests, tests run before the JAR is created.

`clean` belongs to a different lifecycle. `mvn clean compile` means cleaning old outputs and then traversing the default lifecycle up to `compile`; it does not mean “run only a single compile goal”.

## 3. The process-resources Phase: Moving Resources onto the Classpath

### 3.1. What Are Resources, and Where Do They Live?

Maven treats `src/main/resources` as the application resource directory by default. Files that are not Java code yet are needed by the application at runtime are normally placed here, for example:

~~~text
src/main/resources/
├── application.properties
├── banner.txt
├── data/sample.json
└── templates/message.txt
~~~

With `<packaging>jar</packaging>`, Maven binds `maven-resources-plugin:resources` to `process-resources` by default. This goal copies selected resources to the output directory, typically `target/classes`, **preserving relative paths**:

~~~text
src/main/resources/application.properties  -> target/classes/application.properties
src/main/resources/data/sample.json        -> target/classes/data/sample.json
~~~

`target/classes` is a **classpath root**: Java can locate resources by relative name inside that directory without needing to adjust absolute paths based on where the program runs. During standard JAR packaging, the contents in `target/classes` are normally also the source packaged into the JAR.

If `src/main/resources` does not exist, Maven Resources Plugin can skip the non-existent directory; that is not automatically a build error. If you only have Java code and no resource files yet, the `process-resources` phase is still a real milestone in the lifecycle.

### 3.2. Default Verbatim Copy, Filtering Is Optional

By default, Maven **does not** automatically replace variable-like strings in resource files. Given a text resource:

~~~properties
message=@app.greeting@
~~~

if copied **without filtering**, the contents in `target/classes/application.properties` remain:

~~~properties
message=@app.greeting@
~~~

When configuring `<filtering>true</filtering>`, Resources Plugin can replace `@app.greeting@` with the `app.greeting` property from the POM, settings/filter files, or command line (depending on configuration and precedence). For example, if the POM has:

~~~xml
<properties>
    <app.greeting>Hello from resources</app.greeting>
</properties>

<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
~~~

Then after `process-resources`, the target file contains:

~~~properties
message=Hello from resources
~~~

Maven Resources Plugin supports `@...@` and `${...}` placeholder syntax. This lesson uses `@...@` to avoid confusion with runtime placeholders used by some frameworks. **Filtering is a build-time operation**, not something the Java program substitutes after the artifact has been distributed.

**Be careful with binary resources.** Do not enable filtering indiscriminately on images, fonts, zip files, certificates, or binary contents because filtering/transcoding can corrupt bytes. In real projects, restrict filtering to text files that need it, or separate directories of resources to filter from resources to copy verbatim. Do not put real passwords or tokens into resources that will be publicly packaged.

### 3.3. Resource Encoding Affects Results

If you filter Vietnamese text files, choose a consistent encoding. In particular, Java's `Properties.load(InputStream)` in traditional usage reads `.properties` as ISO-8859-1; whereas `ResourceBundle` on modern Java has different encoding rules. Distinguish **the encoding Resources Plugin uses when writing** from **how the Java API will read**. The hands-on example uses ASCII values throughout, avoiding encoding discrepancies and allowing exact observation.

With Maven Resources Plugin 3.3.1, you can configure `propertiesEncoding` for `.properties` files when you want explicit read/write rules; internationalized Java projects also need to consider character escaping per the file-reading API. Do not just look at `project.build.sourceEncoding=UTF-8` and conclude that every library/runtime always uses UTF-8 for `.properties`.

## 4. The compile Phase: From Java Source to Class Files

For a default `jar` project, the `compile` phase binds `maven-compiler-plugin:compile`. Compiler Plugin finds code in `src/main/java` (along with any configured source roots), uses the selected JDK/compiler, and writes bytecode into `target/classes`.

Example:

~~~text
src/main/java/vn/example/lifecycle/App.java
                       |
                       | mvn compile
                       v
target/classes/vn/example/lifecycle/App.class
~~~

Directories under `target/classes` mirror Java packages; therefore the `vn.example.lifecycle.App` class must be run using this fully qualified name:

~~~bash
java -cp target/classes vn.example.lifecycle.App
~~~

How Compiler Plugin compiles depends on configuration and tool versions. With Java 17, use the configuration:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

`release` instructs the compiler to use APIs/bytecode compatible with the requested Java version (when supported by the running JDK). This is **not** a way to automatically install or select JDK 17. Check the actual JDK with `mvn -version`/`./mvnw -version` and `JAVA_HOME` if you encounter `release version 17 not supported`.

Things to remember:

- `compile` compiles **application code**, not `src/test/java`. Test code is compiled in the `test-compile` phase afterward.
- `compile` does not automatically run the `main` method; to run the program, use `java` or an appropriate goal.
- `compile` does not automatically create a JAR. To package a `jar` project, run up to `package`.
- `process-resources` runs **before `compile`** when invoking a phase, so resources have already been copied to the output classpath. That does not mean Maven forces Java code to read resources at compile time.
- Compilation outputs may be cached/compared against inputs across runs by Maven; if you want to observe a clean build, use `mvn clean compile` to remove old files.

## 5. The process-classes Phase: A Spot to Post-Process Compiled Classes

By lifecycle definition, `process-classes` runs immediately after `compile` and before test preparation/compilation phases. It is useful when **bytecode or metadata only exists after classes have been compiled**.

Some types of work that can be bound here when a project genuinely needs them:

- **Bytecode enhancement**: a tool enhancing or transforming bytecode for a framework, instrumentation, or specialized optimization.
- **Instrumentation/metadata**: generating descriptor files, analyzing/annotating classes after compilation, with a compatible plugin.
- **Class structure checks**: running inspection tools over `.class` files before testing/packaging, if the tool suits this phase.

These examples are **usage possibilities**, not Maven's default behavior. With `jar` packaging, the standard binding table **binds no goals to `process-classes`**. If the POM declares no execution for this phase, running `mvn process-classes` still executes preceding phases, yet generates no separate post-processing action.

### 5.1. How to Bind a Goal to a Phase

An execution in `pom.xml` typically looks like:

~~~xml
<plugin>
    <groupId>...</groupId>
    <artifactId>...</artifactId>
    <version>...</version>
    <executions>
        <execution>
            <id>ten-execution</id>
            <phase>process-classes</phase>
            <goals>
                <goal>ten-goal</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This is only a **configuration skeleton**, not a real plugin to copy verbatim. The plugin needs to provide the goal, compatible configuration, and perform suitable work at that point. `<phase>` specifies binding position; `<goal>` specifies what to do. Simply writing `<phase>process-classes</phase>` without a suitable goal does not define behavior.

In the hands-on exercise below, we use Maven AntRun Plugin to **create a marker file**. Writing this file is solely to visibly see that `process-classes` ran; it is not a way to enhance bytecode and is not a mandatory configuration for real projects.

### 5.2. process-classes Differs from test and package

`process-classes` is still a phase **before** `test-compile`, `test`, and `package`. Therefore:

- `mvn process-classes` does not by default compile or execute unit tests.
- `mvn process-classes` does not by default create a JAR file.
- Goals bound at `process-classes` still run when you invoke a **later** phase, such as `mvn test` or `mvn package`.
- If the post-processing goal fails, Maven can stop at this phase before tests are run. This order helps catch errors at the right milestone.

## 6. Full Practice: Comparing the Three Phases on the Same Project

The example uses **Maven 3.9.x, JDK 17, and JUnit Jupiter 5**. The project has one filtered resource file, one Java class reading the resource, one test suite, and one plugin creating a marker at `process-classes`.

### 6.1. Project Structure

Create the `lifecycle-demo` directory tree:

~~~text
lifecycle-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/vn/example/lifecycle/App.java
    │   └── resources/application.properties
    └── test/
        └── java/vn/example/lifecycle/AppTest.java
~~~

When running commands, always stand in the directory containing `pom.xml` or use `mvn -f <duong-dan-pom>`. Maven needs network access when plugins/dependencies are not yet in the local repository.

### 6.2. Complete POM: `lifecycle-demo/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>lifecycle-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <app.greeting>Hello from resources</app.greeting>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <propertiesEncoding>ISO-8859-1</propertiesEncoding>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>create-phase-marker</id>
                        <phase>process-classes</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <echo file="${project.build.directory}/process-classes.marker">process-classes completed</echo>
                            </target>
                        </configuration>
                    </execution>
                </executions>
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
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation of items affecting the three phases:

- `<resources>` enables filtering for `src/main/resources`. This example **only has one ASCII-text properties file**; the configuration needs to be restricted when a project has binary files.
- `maven-resources-plugin` is bound by default to `process-resources` by `jar` packaging; declaring it here pins the version and sets the encoding for properties files.
- `maven-compiler-plugin` is bound to `compile` by `jar` packaging; `maven.compiler.release=17` specifies the Java level.
- `maven-antrun-plugin` has an explicit execution `<phase>process-classes</phase>` and `<goal>run</goal>`. The Ant `echo` task writes a text file into `target/process-classes.marker`. **The marker file lies outside `target/classes`** so it does not automatically go into the JAR. This is a marker to observe the phase, not a built-in Maven build step.
- Surefire and JAR Plugin are for verifying testing/packaging later; those two plugins are not the core work of the three phases being studied.
- `<packaging>jar</packaging>` is a key underlying condition: with another packaging (for instance `pom` in a parent POM), default bindings may differ. Do not conclude that all Maven projects produce `.class` files.

### 6.3. Input Resource

File `src/main/resources/application.properties`:

~~~properties
message=@app.greeting@
~~~

At this stage the **source** file still retains the placeholder. After Resources Plugin filters it, the **target file** `target/classes/application.properties` will contain:

~~~properties
message=Hello from resources
~~~

If after a build you see the source file altered to the final value, another operation likely modified the source by mistake. Resources Plugin in the example reads from `src/main/resources` and writes to `target/classes`; it does not need to edit the source file.

### 6.4. Java 17: Reading the Resource and Executing Compiled Code

File `src/main/java/vn/example/lifecycle/App.java`:

~~~java
package vn.example.lifecycle;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static int sum(int left, int right) {
        return Math.addExact(left, right);
    }

    public static String readMessage() {
        Properties properties = new Properties();

        try (InputStream input = App.class.getClassLoader()
                .getResourceAsStream("application.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing application.properties");
            }
            properties.load(input);
        } catch (IOException exception) {
            throw new IllegalStateException("Cannot read application.properties", exception);
        }

        return properties.getProperty("message");
    }

    public static void main(String[] args) {
        System.out.println("Resource: " + readMessage());
        System.out.println("Sum: " + sum(2, 3));
    }
}
~~~

The program uses a classpath resource from `target/classes` or the JAR. `getResourceAsStream` uses a path relative to the classpath root (not `src/main/resources` when running post-build), so the program does not depend on the working directory if packaged properly.

With the filtered resource value and runnable bytecode, exact stdout is:

~~~text
Resource: Hello from resources
Sum: 5
~~~

`Math.addExact` uses a method built into Java 17 and throws an exception on `int` overflow. The output above is the result from `main`; it **does not** include Maven build logs.

### 6.5. Unit Tests to Observe the Boundary Before and After process-classes

File `src/test/java/vn/example/lifecycle/AppTest.java`:

~~~java
package vn.example.lifecycle;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void sumsNumbers() {
        assertEquals(5, App.sum(2, 3));
    }

    @Test
    void readsFilteredResource() {
        assertEquals("Hello from resources", App.readMessage());
    }
}
~~~

This class belongs to `src/test/java`. When running only up to `process-classes`, Maven **has not yet** run the default test-compile/surefire goals; when invoking `mvn test` or `mvn package`, Maven continues through the compilation and test-execution phases. With the POM above, there are two tests to run.

## 7. Experiment A: Stopping at process-resources

First check the JDK Maven is using:

~~~bash
java -version
mvn -version
~~~

Then, from the `lifecycle-demo` directory:

~~~bash
mvn clean process-resources
~~~

`clean` deletes old outputs. The default lifecycle up to `process-resources` invokes Resources Plugin with the POM's resource filtering. Open the file:

~~~text
target/classes/application.properties
~~~

Expected content:

~~~properties
message=Hello from resources
~~~

**Things not yet created by this clean build:** `target/classes/vn/example/lifecycle/App.class`, `target/process-classes.marker`, `target/test-classes/.../AppTest.class`, and `target/lifecycle-demo-1.0.0.jar`.

Why is `App.class` not there yet? Because the command stopped at `process-resources`; the `compile` phase comes **after**. If you try running:

~~~bash
java -cp target/classes vn.example.lifecycle.App
~~~

the `App` class cannot be found from this build, because only resources were copied and there is no application bytecode yet. Do not conclude the resources failed just because the program cannot run at this milestone.

You can try a change **taking effect only at build time**:

~~~bash
mvn -Dapp.greeting=CLI_OK clean process-resources
~~~

Read `target/classes/application.properties` again:

~~~properties
message=CLI_OK
~~~

The `-Dapp.greeting=CLI_OK` option supplies a Maven property for the filtering step. It does not modify the `app.greeting` value in `pom.xml` and is not automatically passed to a Java process launched afterward. **When finished with the experiment, re-run the command without `-D`** to restore default outputs for subsequent steps.

## 8. Experiment B: Stopping at compile

Run:

~~~bash
mvn clean compile
~~~

After clean, Maven executes up to `process-resources` and then `compile`. Inspect the two groups of files:

~~~text
target/
└── classes/
    ├── application.properties
    └── vn/
        └── example/
            └── lifecycle/
                └── App.class
~~~

`target/classes/application.properties` still holds the filtered value from the default property:

~~~properties
message=Hello from resources
~~~

`App.class` appears because Compiler Plugin compiled `App.java`. Now you can run:

~~~bash
java -cp target/classes vn.example.lifecycle.App
~~~

Stdout:

~~~text
Resource: Hello from resources
Sum: 5
~~~

From the **`clean compile`** build, `target/process-classes.marker` has not appeared yet, because the `process-classes` phase has not run. `target/test-classes` and test reports have also not been created by this clean build; the JAR file does not exist yet.

Important relationship: **resources and classes share the same classpath root**. Java can load `application.properties` because `process-resources` copied it before `compile` finished. Compiler Plugin itself does not perform filtering for `.properties` files in the example; that is Resources Plugin's responsibility.

## 9. Experiment C: Stopping at process-classes

Run:

~~~bash
mvn clean process-classes
~~~

From the declared POM, the observed goal order is:

~~~text
resources:resources  -> process-resources
compiler:compile     -> compile
antrun:run           -> process-classes (bound by the POM itself)
~~~

Goal names may include plugin prefix and version in the log (e.g. `antrun:3.1.0:run`); the important point is that `antrun:run` appears **after compiler**. After this command, check:

~~~text
target/
├── classes/
│   ├── application.properties
│   └── vn/example/lifecycle/App.class
└── process-classes.marker
~~~

The `target/process-classes.marker` file contains:

~~~text
process-classes completed
~~~

This is a marker created by the **AntRun Plugin configured in the POM**. If you delete the entire `maven-antrun-plugin` plugin block from the POM and re-run `mvn clean process-classes`, the phases still run up to that point yet **there is no marker file**, because Maven has no default goal bound at `process-classes` for `jar` packaging.

At the `process-classes` milestone, the example has still **not** compiled/run `AppTest` or created the JAR. If you run `mvn test`/`mvn package` afterward, Maven passes through `process-classes` and creates the marker before executing the test and packaging tasks. Do not assume `process-classes` is another name for `test`.

## 10. Direct Comparison of the Three Clean Runs

| Observation After Command | `mvn clean process-resources` | `mvn clean compile` | `mvn clean process-classes` |
| --- | --- | --- | --- |
| Filtered `target/classes/application.properties` | Yes | Yes | Yes |
| `target/classes/.../App.class` | Not yet | Yes | Yes |
| `target/process-classes.marker` created by AntRun | Not yet | Not yet | Yes |
| `target/test-classes/.../AppTest.class` | Not yet | Not yet | Not yet |
| `target/surefire-reports/` from tests | Not yet | Not yet | Not yet |
| `target/lifecycle-demo-1.0.0.jar` | Not yet | Not yet | Not yet |
| Running `java -cp target/classes vn.example.lifecycle.App` | Cannot run yet | Runnable | Runnable |

The table applies to the **POM with the AntRun plugin declared in section 6**, and each run starts with `clean`. Plugins may create additional metadata, caches, or directories in `target/`; the table only considers the outputs under inspection.

A useful exercise is to **execute each command, capture the `target/` tree at all three milestones, and explain the differences**. Remember to read `BUILD SUCCESS`/`BUILD FAILURE` and goal logs; inspecting files present after a **non-clean** command can mislead you because stale files remain.

## 11. Relationship to test, package, and JAR

To see how the phases just learned contribute to the JAR, run from the start with:

~~~bash
mvn clean test
mvn clean package
~~~

`mvn clean test` still passes through `process-resources`, `compile`, and `process-classes`, then compiles/runs `AppTest`. With the example above, the expected result is **2 tests PASS**, with reports in `target/surefire-reports`. After this command from a clean state, the JAR has not been created yet.

`mvn clean package` proceeds to `package`; if both tests pass, Maven creates:

~~~text
target/lifecycle-demo-1.0.0.jar
~~~

Use JDK `jar` to inspect the JAR:

~~~bash
jar tf target/lifecycle-demo-1.0.0.jar
~~~

In the entry list, you should find (order may differ):

~~~text
application.properties
vn/example/lifecycle/App.class
~~~

`process-classes.marker` is **not** inside the JAR because the lesson created it at `target/`, **not** inside `target/classes`. If a post-processing plugin actually modifies `.class` files in `target/classes` at `process-classes`, JAR Plugin can subsequently package the transformed bytecode. That is why this phase sits before `package`.

Run from the JAR on the classpath (do not use `java -jar` when the POM has not declared `Main-Class` in the manifest):

~~~bash
java -cp target/lifecycle-demo-1.0.0.jar vn.example.lifecycle.App
~~~

Result:

~~~text
Resource: Hello from resources
Sum: 5
~~~

Both outputs appear together here because the JAR contains **both the filtered resource** and **compiled bytecode**. The input resource still resides in `src/main/resources/application.properties` with the placeholder; the build produces the copy used at runtime.

## 12. Calling a Phase vs. Calling a Plugin Goal Directly

Compare the commands:

~~~bash
mvn process-resources
mvn resources:resources

mvn compile
mvn compiler:compile

mvn process-classes
mvn antrun:run
~~~

The left column (phase commands) asks Maven to execute **preceding phases in the lifecycle** and the specified phase. The right column (goals) requests **a specific plugin task**, which may not invoke preceding phases; a goal can also have its own lifecycle fork/requirements per the plugin descriptor.

Specifically, invoking `mvn antrun:run` directly does not guarantee using the same `create-phase-marker` execution configured for `process-classes`; Maven may pick a default execution for the CLI call. **To test the lesson's marker execution accurately, run `mvn process-classes`.**

Do not use `mvn compiler:compile` as a way to verify the entire resource + compilation workflow: when you invoke the compiler goal directly from a clean state, Resources Plugin might not have copied resources. Running `mvn compile` ensures the default lifecycle traverses `process-resources` beforehand in standard order.

## 13. Practical Configuration: When to Keep, When to Drop Goals at process-classes?

The marker example demonstrates execution, not a reason to add AntRun to every project. In real projects, only use `process-classes` when a tool needs **`.class` files** or already-compiled structures as inputs.

Some criteria when choosing a phase:

1. **If you only need to copy/filter resource files:** use `process-resources` and Resources Plugin; no bytecode processing needed.
2. **If you need to generate Java code before the compiler runs:** many code-generation tools suit `generate-sources` (and registering source roots) better than `process-classes`, because code must exist **before `compile`**.
3. **If you need to manipulate bytecode of main classes:** `process-classes` is usually more sensible than pre-`compile` phases, provided the plugin is compatible and keeps classes valid.
4. **If you need to modify/inspect test class files:** `process-test-classes` is a separate phase occurring after `test-compile`; do not confuse it with `process-classes` for production code.
5. **If you need to package an artifact:** use `package`/the corresponding packaging plugin; do not package inside `process-classes` by default.
6. **If the action only serves demonstration purposes:** keep it in learning projects, and do not bring markers or AntRun into a real system just to “fill every phase”.

**Plugin/extension choices affect downstream phases.** If the post-processing goal is bytecode transformation, outputs must reside where the compiler/JAR Plugin uses them; writing files outside `target/classes` will not transform the packaged classes. Conversely, to verify a phase via a marker, writing files outside `target/classes` prevents carrying experimental files into the production JAR.

## 14. Common Errors

| Symptom | Possible Cause and How to Verify |
| --- | --- |
| No `App.class` after `mvn process-resources` | Expected on a clean build: compile phase has not run yet |
| No JAR file after `mvn compile` | Expected: packaging sits after compile; run `mvn package` when a JAR is needed |
| Resource has literal `@app.greeting@` | Filtering not enabled, file not in processed resources, misspelled property, or wrong goal/config invoked |
| Resource has garbled Vietnamese characters | Encoding mismatch during filtering or in Java properties-reading API; check encoding on both sides |
| `App.class` exists yet program reports `Missing application.properties` | Resource file was not copied to classpath root, wrong path, or run with classpath missing resources |
| `process-classes` ran yet marker is missing | AntRun execution not declared/activated; check `<phase>`, `<goals>`, `<configuration>` |
| Maven errors while running AntRun Plugin | Plugin/dependency not downloaded, XML/Ant target syntax error, or lacking write permission to output directory |
| Marker exists yet JAR lacks marker | Marker was created outside `target/classes`; this is an intentional choice |
| No test report after `process-classes` | Normal, `test` phase has not run; invoke `mvn test` |
| Tests or JAR exist after running `mvn compile` | Possibly stale outputs from a previous build; compare after `mvn clean compile` |
| `release version 17 not supported` | Maven is using an older JDK; check `mvn -version` and `JAVA_HOME` |
| Binary resource corrupted when packaged | Filtering was applied to non-text files; limit filtered file set or separate directories |
| Build fails only in CI | Compare JDK, Maven/plugin versions, encoding, resource files, path case-sensitivity, and permissions on CI |

**How to read logs:** look for plugin lines like `resources:3.3.1:resources`, `compiler:3.14.1:compile`, and `antrun:3.1.0:run`; they tell you which goals were invoked. When Maven stops at `process-resources`, do not edit Java code if the actual error is failing to read/copy resources. When it stops at `compile`, read the compiler messages. When it stops at `process-classes`, inspect the post-processing execution/plugin you configured.

In multi-module projects, the order **between modules** is decided by the reactor and dependency graph. Inside each module, phase order still follows the lifecycle. Do not equate “`app` builds after `core`” with “`process-classes` runs after `compile`”: one relationship is between projects, while the other is between build steps of an individual project.

## 15. End-of-Lesson Exercises and Self-Check Criteria

**Exercise A — Predict outputs:** Without looking at the table in section 10, write three predictions for `mvn clean process-resources`, `mvn clean compile`, and `mvn clean process-classes`: whether filtered `application.properties` exists, whether `App.class` exists, and whether `process-classes.marker` exists. Run them one by one and compare.

**Exercise B — Override property at build time:** Run `mvn -Dapp.greeting=CLI_OK clean process-resources` and open the target file. Explain why `src/main/resources/application.properties` still keeps `@app.greeting@`. Re-run the command without `-D` and verify the value returns to default.

**Exercise C — Resource on classpath:** After `mvn clean compile`, run `java -cp target/classes vn.example.lifecycle.App`. If you intentionally rename the resource to `application-other.properties`, describe why Java throws `IllegalStateException`. Restore the right filename and re-run to see standard stdout.

**Exercise D — Prove process-classes works via execution:** Temporarily remove only the AntRun execution from the POM and run `mvn clean process-classes`. The marker does not appear while classes and resources still exist. Restore the execution, re-run, and find the marker. This proves **the phase still exists even without a default goal**.

**Exercise E — Distinguish main/test/package:** Run `mvn clean process-classes` then `mvn clean test`, comparing `target/test-classes` and `target/surefire-reports`. Finally run `mvn clean package`, and use `jar tf` to see which files from `target/classes` were packaged.

**Exercise F — Intentional error fix:** Try putting `@app.greting@` (misspelled) in the resource and run `mvn clean compile`. Observe which part of the output is incorrect and explain why that is a resource-filtering error rather than necessarily a Java compilation error. Restore the correct `@app.greeting@`.

You achieve the objective when you can state accurately:

- **`process-resources`** prepares resources in the runtime/classpath location, with optional filtering when configured.
- **`compile`** compiles Java into main bytecode and comes after `process-resources`.
- **`process-classes`** is a hook to post-process classes **after compilation**, yet performs no work unless a goal is bound to it.
- All three occur **before unit tests and package** in the Maven 3 default lifecycle.
- Reliable evidence is **goals invoked in the log and files generated from a clean build**, not just phase names.

## 16. Official Documentation

- [Introduction to the Build Lifecycle – Apache Maven](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phase ordering and default bindings for `jar`.
- [Apache Maven Resources Plugin – Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html): property sources, `@...@`/`${...}` placeholders, and binary filtering warnings.
- [Apache Maven Resources Plugin – Filtering Properties Files](https://maven.apache.org/plugins/maven-resources-plugin/examples/filtering-properties-files.html): encoding of `.properties` during filtering.
- [Apache Maven Compiler Plugin – Setting the Release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): compiler release and corresponding Java APIs.
- [Apache Maven AntRun Plugin 3.1.0 – Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html): `antrun:run` with `<target>` and execution.
