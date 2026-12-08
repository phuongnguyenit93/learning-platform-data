# Controlling Working Directory, Environment, and Exit Codes of External Tools in Maven

## 1. Problem: external tools are also part of the build

A Maven build does not consist solely of `javac`, Surefire, and the JAR Plugin. Projects sometimes must invoke an external program to generate Java from schemas, produce resources, run a native compiler, check formatting, or use a CLI lacking a dedicated Maven plugin.

Example: before packaging the JAR, `BuildInfoGenerator` needs to read `inputs/label.txt`, obtain a mode from the environment, and generate `build-info.properties`. If the working directory is wrong, the tool cannot find its input. If the environment is wrong, the resource receives different values. If the tool fails yet Maven keeps going, the JAR can end up missing the resource.

Three aspects must be managed together:

1. **Working directory:** where does the child process run, and how are relative paths resolved?
2. **Environment and arguments:** which environment variables, executable version, arguments, and input data does the tool see?
3. **Exit codes and timeouts:** when the tool returns non-zero, fails to launch, or hangs, does Maven stop the build or continue?

This lesson uses the **MojoHaus Exec Maven Plugin** for illustration. The full example includes Maven 3.9+, JDK 17+, a Java tool run in a separate process, and an application consuming the generated resource. Plugin versions are pinned; if running without a local plugin/dependency cache, Maven requires an accessible repository.

## 2. The Maven process and child process are two separate boundaries

~~~text
Terminal / IDE / CI
    |
    v
Maven JVM: mvn clean package
    |
    +-- reads pom.xml and properties
    +-- builds execution plan
    |
    +-- exec-maven-plugin:exec
    |      |
    |      +-- executable + argument vector
    |      +-- working directory
    |      +-- environment variables
    |      +-- child stdout / stderr
    |      +-- child exit code / timeout
    |
    +-- resources:resources
    +-- compiler:compile
    +-- surefire:test
    +-- jar:jar
~~~

When Maven runs `exec:exec`, the plugin launches **a process outside the Maven JVM**. The child receives whatever the OS and plugin provide. Once the child terminates, the plugin inspects the outcome so Maven can either proceed or report a build failure.

Concepts to keep separate:

| Concept | Example | Meaning |
| --- | --- | --- |
| Terminal cwd | Directory before typing `mvn` | Can be workspace root or anywhere else |
| Module basedir | `${project.basedir}` | Project/module directory containing the POM |
| Build directory | `${project.build.directory}` | Typically `target`, holding build outputs |
| Child working directory | `<workingDirectory>` | Where the child process resolves relative paths |
| Maven property | `-Dresource.mode=ci` | Used by Maven when interpolating POM/plugin parameters |
| Child environment | `APP_MODE=ci` | Read by the tool via `System.getenv("APP_MODE")` |
| Child argument | `inputs/label.txt` | Part of argv passed directly to the executable |
| Maven command exit | Exit status of `mvn` | Reports overall success/failure to CI |
| Child exit | `System.exit(7)` | Status code chosen by the external tool |

**Changing the child's working directory does not change the terminal cwd and does not move Maven to another directory.** Adding `APP_MODE` inside Exec Plugin does not alter the parent shell's environment or other goals.

## 3. `exec:exec` and `exec:java` are not equivalent

The MojoHaus Exec Maven Plugin provides:

| Goal | Where does it run? | When to use it? |
| --- | --- | --- |
| `exec:exec` | **Separate OS process** | Java launcher outside Maven JVM, Node, `protoc`, native CLIs, generators |
| `exec:java` | **Inside Maven JVM** | Java utilities wanting Maven's project/plugin classpath without a separate OS process |

With `exec:exec`:

- You can specify an executable by name or path.
- You can control `<workingDirectory>`.
- You can supply child `<environmentVariables>`.
- You can capture/observe stdout/stderr and the child exit code.
- You can limit execution time with `<timeout>`.
- You can fail the build when the child fails.

With `exec:java`, the Java main method runs inside the Maven JVM, so it **does not have the same OS process/exit-status boundary**. Running Java code containing `System.exit(...)` requires consulting the plugin's safeguards, because it risks terminating or disrupting the Maven process. Do not switch between `exec:exec` and `exec:java` while assuming identical cwd/env/exit policies.

This lesson chooses **`exec:exec`** to examine the three core parameters clearly.

## 4. Which phase should the tool be bound to?

Maven's default lifecycle order (abbreviated to relevant phases):

~~~text
validate
  -> initialize
  -> generate-sources
  -> process-sources
  -> generate-resources
  -> process-resources
  -> compile
  -> generate-test-sources
  -> process-test-sources
  -> generate-test-resources
  -> process-test-resources
  -> test-compile
  -> test
  -> package
  -> verify
  -> install
  -> deploy
~~~

With `packaging=jar`, Maven binds `resources:resources` to **`process-resources`**, `compiler:compile` to **`compile`**, `surefire:test` to **`test`**, and `jar:jar` to **`package`** by default. **`generate-resources`** is usually the right place to generate resource files needed during `process-resources`.

For generators producing **Java sources**, typically pick **`generate-sources`**, register the generated sources directory, and compile in the later phase. For generators producing **resources**, typically pick **`generate-resources`**, declare the generated resource root, and let Resources Plugin copy during **`process-resources`**.

**Never bind a tool arbitrarily to `package`** if its output must exist before compilation or resource processing. A consumer running ahead of the producer will miss the file or pick up a stale file from a previous build.

## 5. Configuring `exec:exec`: `executable`, `workingDirectory`, `arguments`

Example configuration snippet:

~~~xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>exec-maven-plugin</artifactId>
    <version>3.7.0</version>
    <executions>
        <execution>
            <id>generate-build-resource</id>
            <phase>generate-resources</phase>
            <goals>
                <goal>exec</goal>
            </goals>
            <configuration>
                <executable>java</executable>
                <workingDirectory>${project.basedir}</workingDirectory>
                <arguments>
                    <argument>${project.basedir}/tools/BuildInfoGenerator.java</argument>
                    <argument>inputs/label.txt</argument>
                    <argument>${project.build.directory}/generated-resources</argument>
                </arguments>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin snippet** placed under `<build><plugins>` in the POM. A complete POM is provided in the hands-on section.

**`executable`** specifies the OS program to invoke. Writing just `java` relies on plugin resolution/PATH/toolchain discovery. If PATH resolves a different executable than expected, the build may run the wrong Java version or native tool version.

**`workingDirectory`** sets the child process's current directory. Per Exec Plugin docs, when omitted it defaults to **basedir**. However, **stating `${project.basedir}` explicitly** documents the contract and prevents wrong assumptions about the terminal cwd.

**`arguments`** holds an argument list; each `<argument>` is one argv element. No shell is needed in between just to split strings. A path with spaces passes cleanly as a single argument in list configuration.

**`id` and `phase`** identify a named Maven execution running at a specific phase. In a JAR project, Exec Plugin does not run your generator automatically; you must bind the goal to the lifecycle or invoke it directly with appropriate configuration.

### Which working directory do relative paths resolve against?

If the child runs in `basedir`:

~~~text
cwd = /workspace/external-tool-demo
argument #1 = inputs/label.txt
~~~

then `Path.of("inputs/label.txt")` inside the Java tool refers to the file under the **module root**. If `workingDirectory` changes to `tools/`, that relative path resolves to `tools/inputs/label.txt` and can fail.

Two ways to reduce risk:

- Set cwd explicitly to match the external tool's conventions.
- Pass absolute paths supplied by Maven for inputs/outputs when the tool supports them.

Never rely implicitly on where the user happens to stand when invoking Maven via an IDE or `-f`.

## 6. Controlling the child environment with `environmentVariables`

Add to the Exec Plugin configuration:

~~~xml
<environmentVariables>
    <APP_MODE>${resource.mode}</APP_MODE>
</environmentVariables>
~~~

with the POM property:

~~~xml
<properties>
    <resource.mode>demo</resource.mode>
</properties>
~~~

When invoking:

~~~bash
mvn -Dresource.mode=ci clean package
~~~

Maven applies CLI user property `resource.mode=ci`, the plugin interpolates it into `"ci"`, and the child receives environment variable `APP_MODE=ci`. The Java tool reads it via:

~~~java
String mode = System.getenv("APP_MODE");
~~~

This is an **explicit mapping**. Without the mapping, `-Dresource.mode=ci` does not appear automatically in `System.getenv("APP_MODE")`.

### Distinguishing three kinds of `-D` and environment variables

| Passing mechanism | Example | Consumer |
| --- | --- | --- |
| Maven user property | `mvn -Dresource.mode=ci package` | Maven POM/plugin configuration |
| Child OS env | `<APP_MODE>${resource.mode}</APP_MODE>` | Child's `System.getenv` |
| Java child JVM system property | `<argument>-Dapp.mode=ci</argument>` before class or `-jar` | `System.getProperty` inside Java child |
| App command-line argument | `<argument>ci</argument>` after program name | `String[] args` |

**`MAVEN_OPTS`** configures the JVM running Maven; it is not passed by default as JVM arguments to a Java child launched via `<executable>java</executable>`. To give a child `-Xmx512m` or a JVM system property, pass them inside **the child's `<arguments>` before the main class or JAR**.

### Inherited vs. overridden environment variables

The child generally inherits environment variables from the Maven process; entries in `<environmentVariables>` add or override specific values for the child. Consequently:

- `PATH`, `JAVA_HOME`, `HOME`, proxy settings, locale, and timezone can affect results.
- Never assume a developer's environment matches CI.
- Never inject unnecessary credentials into a tool's environment.
- Never dump the entire environment into logs, as that can leak tokens or sensitive info.

To reference an existing shell environment variable in the POM, Maven generally exposes `${env.NAME}`. If it might be unset, provide a default or validation; never assume every `env` variable exists on every platform.

## 7. `PATH`, `JAVA_HOME`, and tool version consistency

`<executable>java</executable>` is simple yet can pick a different Java launcher than the JVM running Maven. Check:

~~~bash
mvn -version
java -version
~~~

If the local terminal prints Java 17 yet CI's `PATH` puts Java 11 first, **a source-file generator using Java 17 APIs can fail** even if the main project compiler targets Java 17.

For stable builds:

1. Pin the JDK in CI images or toolchains.
2. Verify the actual executable version the plugin invokes.
3. When needed, configure an absolute path to an environment-managed JDK.
4. Never hardcode personal paths like `C:\Users\someone\...` in a shared POM.
5. For native CLIs, document supported versions and how to install/resolve them.

An option to consider:

~~~xml
<executable>${java.home}/bin/java</executable>
~~~

`${java.home}` is a Java system property of the Maven JVM. On Windows this may need `java.exe` or appropriate toolchain setup; this example path is not guaranteed to work on every JDK installation/distribution. The demo project uses `java` on `PATH` and states Java 17+ as an explicit prerequisite.

## 8. Return codes: `0`, non-zero, launch failures

External tools should follow a clear exit contract:

- **`0`**: success, output files meet requirements.
- **Non-zero**: error or special status defined by the tool's documentation.
- **Launch failure**: invalid executable path, missing execute permissions, missing interpreter, OS error; the tool might never return an exit code.
- **Timeout**: tool killed for exceeding the time limit; plugin fails.

In Exec Plugin:

~~~xml
<successCodes>
    <successCode>0</successCode>
</successCodes>
~~~

permits **only code `0`** as success. By default in standard usage, exit `0` is treated as success; `successCodes` lets you add codes that **genuinely indicate success** under a specific executable's contract.

For example, a tool returning `2` for "no changes, result valid" might require:

~~~xml
<successCodes>
    <successCode>0</successCode>
    <successCode>2</successCode>
</successCodes>
~~~

**This example only illustrates the mechanism.** Do not apply it to the generator below: our generator uses code **`2` to report an invalid argument count**, so only `0` is accepted.

### Child exit code is not the Maven command exit code

When the Java child calls `System.exit(7)`, the plugin receives code `7` and fails the goal. The shell/CI receives a **Maven command** exiting non-zero, not necessarily `7`. Pipelines should therefore check Maven success/failure and inspect logs to see which code the child tool returned.

Never "fix" a red build by adding every non-zero code to `successCodes`. Doing so can ship a JAR missing generated resources that breaks only after deployment.

### Exit code `0` is still not complete output validation

A tool that writes an empty file and exits `0` still lets Maven pass the `exec` step. Verify that generated files exist and have valid schemas/contents; add unit/integration tests or validation goals when the data is mandatory.

## 9. `timeout` and `async` govern the producer-consumer relationship

A generator can hang due to networking, file locks, or internal bugs. Exec Plugin supports:

~~~xml
<timeout>30000</timeout>
~~~

Values are in **milliseconds**, i.e., 30 seconds. `0` means Exec Plugin enforces no timeout via this parameter. If the tool exceeds a positive timeout, the plugin attempts to terminate the process and marks the goal failed.

When downstream phases need the tool's output, keep:

~~~xml
<async>false</async>
~~~

`async=false` is the normal default for `exec:exec`. Enabling `async=true` lets Maven move forward while the tool is still running; `process-resources` could copy an empty folder or partially written file. **Never use `async` for generators required before compile or package.**

Wrapper scripts can spawn descendant processes, making timeout cleanup complex. Never assume Exec Plugin's process timeout reliably kills every descendant on every OS.

### `stdout`/`stderr` and logging

Options like `outputFile`, `inheritIo`, `useMavenLogger`, and `quietLogs` affect how child output is displayed. When debugging:

- `stdout` usually holds normal output/run info.
- `stderr` usually holds errors or warnings.
- **The exit code** remains the primary signal per process contract.
- `outputFile` redirects output to a file, which can reduce terminal visibility.
- `stdout`/`stderr` have separate buffering, so line ordering across them is not strictly guaranteed.
- Never dump secrets or full `printenv` output for CI diagnostics.

## 10. Full demo: generating a resource with Java 17 in a child process

The hands-on lab uses **one complete Maven project**. The generator tool lives outside `src/main/java`, runs via the Java launcher's **source-file mode** (supported since Java 11), and has its own working directory and environment.

### 10.1. Directory structure

~~~text
external-tool-demo/
├── pom.xml
├── inputs/
│   └── label.txt
├── tools/
│   └── BuildInfoGenerator.java
└── src/
    ├── main/
    │   └── java/com/example/tooling/App.java
    └── test/
        └── java/com/example/tooling/AppTest.java
~~~

`tools/BuildInfoGenerator.java` is a **build tool**, not application Java source. The plugin runs `java path/to/BuildInfoGenerator.java ...` directly; Java 17 compiles and executes this source file in the child process without requiring a separate generator module.

### 10.2. File `inputs/label.txt`

Create a UTF-8 text file:

~~~text
Hello Maven
~~~

The tool calls `.strip()` to trim leading/trailing whitespace. Keep the label simple ASCII so the example does not need complex `.properties` escaping.

### 10.3. `tools/BuildInfoGenerator.java`

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class BuildInfoGenerator {
    private BuildInfoGenerator() {
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println("ERROR: expected INPUT and OUTPUT_DIRECTORY");
            System.exit(2);
            return;
        }

        String mode = System.getenv("APP_MODE");
        if (mode == null || !mode.matches("[A-Za-z0-9_-]+")) {
            System.err.println(
                    "ERROR: APP_MODE must match [A-Za-z0-9_-]+");
            System.exit(7);
            return;
        }

        try {
            String label = Files.readString(
                    Path.of(args[0]), StandardCharsets.UTF_8).strip();

            if (!label.matches("[A-Za-z0-9 ]+")) {
                System.err.println(
                        "ERROR: label must contain letters, numbers or spaces");
                System.exit(8);
                return;
            }

            Path outputDirectory = Path.of(args[1]);
            Files.createDirectories(outputDirectory);

            String content =
                    "mode=" + mode + "\n"
                    + "label=" + label + "\n";

            Files.writeString(
                    outputDirectory.resolve("build-info.properties"),
                    content,
                    StandardCharsets.UTF_8);

            System.out.println(
                    "Generator: mode=" + mode + ", label=" + label);
        } catch (IOException ex) {
            System.err.println(
                    "ERROR: cannot read/write resource: " + ex.getMessage());
            System.exit(9);
        }
    }
}
~~~

**Complete Java 17 code:** no external libraries; `Files.readString`, `Files.writeString`, `Path`, and `.strip()` are all supported by JDK 17.

How it works:

1. `args[0]`: input file path; if relative, resolved against child cwd.
2. `args[1]`: output directory; the tool creates it if missing.
3. `System.getenv("APP_MODE")`: reads the child's environment.
4. `mode` is restricted to `[A-Za-z0-9_-]+`.
5. `label` is restricted to `[A-Za-z0-9 ]+`, avoiding newlines and special characters in `.properties`.
6. Output content is deterministic: `mode` + `label` + two LF lines.
7. On success, `main` returns normally and the process exits `0`.
8. Bad invocation: `System.exit(2)`; invalid mode: `7`; invalid label: `8`; I/O error: `9`.

**Do not extend this naive string concatenation to arbitrary Unicode inputs** without `.properties` escaping rules: the demo chooses ASCII for exact, easily verifiable output. For production generators, validate, escape, and ensure no secrets are written into outputs.

### 10.4. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>external-tool-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <resource.mode>demo</resource.mode>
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
                <filtering>false</filtering>
            </resource>
            <resource>
                <directory>${project.build.directory}/generated-resources</directory>
                <filtering>false</filtering>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.7.0</version>
                <executions>
                    <execution>
                        <id>generate-build-resource</id>
                        <phase>generate-resources</phase>
                        <goals>
                            <goal>exec</goal>
                        </goals>
                        <configuration>
                            <executable>java</executable>
                            <workingDirectory>${project.basedir}</workingDirectory>

                            <arguments>
                                <argument>${project.basedir}/tools/BuildInfoGenerator.java</argument>
                                <argument>inputs/label.txt</argument>
                                <argument>${project.build.directory}/generated-resources</argument>
                            </arguments>

                            <environmentVariables>
                                <APP_MODE>${resource.mode}</APP_MODE>
                            </environmentVariables>

                            <successCodes>
                                <successCode>0</successCode>
                            </successCodes>
                            <timeout>30000</timeout>
                            <async>false</async>
                        </configuration>
                    </execution>
                </executions>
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
                <version>3.5.2</version>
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

**Reading the POM against the lesson's goals:**

- `exec-maven-plugin` version is pinned rather than floating.
- Execution `generate-build-resource` runs only in `generate-resources`.
- `executable=java` requires a suitable Java 17+ in the environment.
- `workingDirectory=${project.basedir}` fixes the child's cwd.
- The Java source path is passed as a dedicated `<argument>`; `inputs/label.txt` resolves relative to cwd.
- Output goes to `${project.build.directory}/generated-resources` instead of polluting the project root.
- `environmentVariables` maps Maven property `resource.mode` to child `APP_MODE`.
- `successCodes` permits only `0`; if the generator fails, Maven fails.
- `timeout=30000` prevents a small generator from hanging indefinitely.
- `async=false` ensures the generator completes before Maven advances to the next phase.
- `<resources>` includes standard `src/main/resources` **and** the generated directory; declaring custom `<resources>` without the default resource root would drop source-tree resources.
- With `jar` packaging, the Resources Plugin already has a **default binding** at `process-resources`; we pin its version without adding a redundant `resources:resources` execution.
- Compiler/Surefire/JAR also use default bindings; no need to copy all lifecycle bindings.

This is a **generate → copy → compile → test → package** build, with no external deployment.

### 10.5. `src/main/java/com/example/tooling/App.java`

~~~java
package com.example.tooling;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Properties;

public final class App {
    private App() {
    }

    private static Properties readBuildInfo() {
        try (InputStream input =
                App.class.getResourceAsStream("/build-info.properties")) {

            if (input == null) {
                throw new IllegalStateException(
                        "Missing /build-info.properties");
            }

            Properties properties = new Properties();
            properties.load(input);
            return properties;

        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    public static String mode() {
        return readBuildInfo().getProperty("mode", "missing");
    }

    public static String label() {
        return readBuildInfo().getProperty("label", "missing");
    }

    public static void main(String[] args) {
        System.out.println("Mode: " + mode());
        System.out.println("Label: " + label());
    }
}
~~~

`App` reads the resource **on the classpath**, independent of workspace paths. When the JAR is moved elsewhere, it still reads the packaged resource.

`Properties.load(InputStream)` follows Java Properties rules; demo values are pure ASCII, so encoding poses no issue. Do not treat this reader as a general-purpose UTF-8 parser for arbitrary files.

### 10.6. `src/test/java/com/example/tooling/AppTest.java`

~~~java
package com.example.tooling;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class AppTest {

    @Test
    void generatedResourceHasExpectedLabel() {
        assertEquals("Hello Maven", App.label());
        assertFalse(App.mode().isBlank());
    }
}
~~~

The test confirms the file was copied onto the test runtime classpath, `label` matches, and `mode` is non-blank. It does not hardcode `"demo"` so it still passes when CI selects `"ci"`.

If the generator fails to create the file while exiting `0`, the test catches the missing resource; that is why you should not rely solely on exit codes.

### 10.7. Running a normal build

From `external-tool-demo`:

~~~bash
mvn -version
java -version
mvn -B clean package
~~~

The generator prints one line from its Java code:

~~~text
Generator: mode=demo, label=Hello Maven
~~~

Surrounding Maven logs include plugin headings and version-dependent output. The tool creates:

~~~text
target/generated-resources/build-info.properties
~~~

with exact content:

~~~properties
mode=demo
label=Hello Maven
~~~

The Resources Plugin copies it to:

~~~text
target/classes/build-info.properties
~~~

After the build succeeds, run:

~~~bash
java -cp target/external-tool-demo-1.0.0.jar com.example.tooling.App
~~~

**Exact stdout of `App`:**

~~~text
Mode: demo
Label: Hello Maven
~~~

The demo POM does not add `Main-Class` to the manifest, so use `java -cp ... com.example.tooling.App` rather than assuming `java -jar` knows the main class.

You can inspect the JAR:

~~~bash
jar tf target/external-tool-demo-1.0.0.jar
~~~

The output must contain these entries (not an exhaustive list):

~~~text
build-info.properties
com/example/tooling/App.class
~~~

### 10.8. Changing mode via Maven CLI

~~~bash
mvn -B -Dresource.mode=ci clean package
java -cp target/external-tool-demo-1.0.0.jar com.example.tooling.App
~~~

Generator stdout inside the Maven log:

~~~text
Generator: mode=ci, label=Hello Maven
~~~

App stdout:

~~~text
Mode: ci
Label: Hello Maven
~~~

Value propagation chain:

~~~text
-Dresource.mode=ci
      |
      v
Maven property resource.mode
      |
      v
Exec plugin environmentVariables
      |
      v
Child OS environment APP_MODE=ci
      |
      v
BuildInfoGenerator.java -> target/generated-resources
      |
      v
resources:resources -> target/classes -> JAR
~~~

This demonstrates a **build-time resource variant**. Two JARs for `dev` and `ci` can share the same GAV coordinates yet have different bytes. If the goal is merely switching endpoints or secrets at deployment time, prefer **runtime configuration** to follow the build-once, deploy-many model.

### 10.9. Testing exit code `7` failure

In this demo without external side effects, run:

~~~bash
mvn -B -Dresource.mode=invalid.mode clean package
~~~

`invalid.mode` contains a dot and is rejected by the Java generator. **Exact stderr line from the generator**:

~~~text
ERROR: APP_MODE must match [A-Za-z0-9_-]+
~~~

The generator calls `System.exit(7)`. Since `successCodes` allows only `0`, Exec Plugin fails the goal and Maven aborts before downstream phases consume the resource. The Maven command returns a non-zero status to the shell/CI; it **does not necessarily return `7` itself**.

Maven's log may report that the process exited with error `7` or an equivalent message depending on version. Only the stderr line above is fixed verbatim by the demo code.

The command includes `clean` so old build outputs do not hide failures. Never treat the output of a failed run as a valid artifact.

### 10.10. Input errors and timeouts

If you delete `inputs/label.txt` in a **copy of the demo**, the generator hits an I/O error, prints a message starting with `ERROR: cannot read/write resource:`, and exits with code `9`. Exception details vary by OS, so exact full stderr wording is not fixed.

If a tool truly runs past 30 seconds, Exec Plugin times out and fails Maven. Small demos finish quickly; the timeout is a CI safety policy, not something to benchmark artificially.

When finished experimenting, restore the input file and run `clean package` for valid output.

## 11. `mvn -f` and module `basedir`

Suppose the directory layout is:

~~~text
workspace/
  external-tool-demo/
    pom.xml
    inputs/label.txt
    tools/BuildInfoGenerator.java
~~~

When standing in `workspace`, run:

~~~bash
mvn -f external-tool-demo/pom.xml clean package
~~~

The terminal cwd stays `workspace`, yet the module's `${project.basedir}` is `workspace/external-tool-demo`. Therefore, `workingDirectory` is set properly and the tool still reads `inputs/label.txt`.

If you write a shell script that implicitly runs `cd inputs`, or if a tool resolves `.` from the terminal location without understanding the module root, builds easily break under `-f` or inside IDEs.

**A module should never depend on "developers always running Maven from directory X"** unless the workflow is explicitly designed and enforced that way.

## 12. Multi-module builds and parallel builds

In a reactor:

~~~text
root/
├── pom.xml
├── service-a/
│   ├── pom.xml
│   └── inputs/label.txt
└── service-b/
    ├── pom.xml
    └── inputs/label.txt
~~~

When an execution is inherited by both modules, `${project.basedir}` differs per module. This works if each module has its own tool and output, yet fails if the tool exists only at the root.

Questions to answer:

- Does the execution run at the **parent**, **child**, or each module?
- Does the tool executable/script live per module or at the root?
- Is `inherited=false` needed on a parent-only execution?
- Does each module have its own output directory?
- Are there shared files, native caches, or licensing resources needing serialization?
- Could Reactor `-T` launch two child processes concurrently?

Even if the Exec Plugin supports parallel Maven builds, **external executables and the files they write are not automatically thread-safe**.

Avoid having two modules write to a hardcoded path like `/tmp/generated.properties`. Use each module's `${project.build.directory}` or a clearly locked/partitioned output scheme.

## 13. Do not invoke a shell unless necessary

A safe, easily verifiable configuration:

~~~xml
<executable>java</executable>
<arguments>
    <argument>tools/BuildInfoGenerator.java</argument>
    <argument>inputs/label.txt</argument>
    <argument>target/generated-resources</argument>
</arguments>
~~~

Each argument is discrete. There is no need to join the entire command into `sh -c` or `cmd /c`.

Using a shell:

~~~text
sh -c "tool --input $USER_INPUT | tee generated.log"
~~~

introduces extra issues:

- Shells differ across Windows, Linux, and macOS.
- Escaping, quoting, and special characters differ.
- Unescaped user input leads to shell injection.
- Pipelines may mask failing exit statuses of earlier commands unless `pipefail`/exit policies are handled.
- `cd` inside a subshell does not change the Maven process's cwd.
- Wrapper scripts spawn multiple child processes, complicating timeouts and cleanup.

A version-controlled script can be appropriate when a tool genuinely needs shell semantics, provided inputs/outputs and exit codes have clear contracts. Never use a shell merely to "save typing `<argument>` tags."

## 14. Resource output and Java source output are not the same

The demo's **generated resource**:

~~~text
target/generated-resources/build-info.properties
~~~

is copied by `maven-resources-plugin` into `target/classes` via `<build><resources>`. The compiler does not need to treat the resource as a Java source root.

**Generated Java source**:

~~~text
target/generated-sources/my-generator/com/example/Generated.java
~~~

must be generated before `compile` and recognized by the compiler as a source root—typically via a generator plugin that handles source roots or `build-helper-maven-plugin:add-source`. **Do not merely add a generated Java directory to `<resources>`**, because that copies `.java` files as resources instead of compiling them.

If a tool needs to inspect compiled project classes, it cannot naturally bind at `generate-sources` and expect `target/classes` to exist; separate producer/consumer into distinct modules or appropriate phases.

If a tool only checks the quality of the packaged artifact, `verify` can suit better than `generate-resources`. Always pick phases based on **required prior data and produced downstream data**.

## 15. Stale output and clean builds

An easily overlooked failure mode:

1. The generator runs once, creating `target/generated-resources/build-info.properties`.
2. Later, a developer disables the generator or a plugin skips the goal.
3. Maven runs without `clean` and the stale file remains.
4. The Resources Plugin copies the stale file into the JAR.
5. The build is green, yet the artifact does not reflect current inputs.

To detect this, run:

~~~bash
mvn -B clean package
~~~

Then inspect:

~~~text
target/generated-resources/build-info.properties
target/classes/build-info.properties
target/external-tool-demo-1.0.0.jar
~~~

Do not commit build outputs from `target/` as a workaround if they can be regenerated during builds. Putting outputs under `${project.build.directory}` lets `mvn clean` manage their lifecycle.

A good generator writes **deterministic** output and exits non-zero if output creation fails. A test reading the generated resource, like `AppTest`, catches tools that exit `0` without writing files.

## 16. Environment portability: Windows, Linux, and CI

Differences that can arise:

| Factor | Example difference | Risk mitigation |
| --- | --- | --- |
| Executable name | `java` / `java.exe`, native tool extensions | Pin tool paths/versions, test on target OSes |
| Path separator | `/`, `\` | Use Maven/Java `Path` APIs; avoid manual string concatenation |
| PATH | Different tool version or missing | Check executable resolution |
| Shell | Bash, PowerShell, `cmd.exe` | Pass `<arguments>` instead of shell strings whenever possible |
| Encoding | Differing default locales | Read/write files explicitly as UTF-8 |
| Locale | Differing decimal/date formats | Use fixed locale or invariant formatting |
| Timezone | Differing clocks | Avoid baking random timestamps into artifacts |
| Permissions | File/script not executable | Set appropriate ACLs/`chmod` |
| Filesystem | Case sensitivity, locking | Avoid hardcoded casing assumptions or unsafe caching |
| CI environment | Credentials/proxies/temp paths | Least privilege and input validation |
| Multi-module | Basedir differs per module | Use `${project.basedir}` in proper scope |

Maven properties like `${project.basedir}` and `${project.build.directory}` help standardize layouts across environments. They do not substitute for the tool itself supporting the target OS.

### Maven's JVM and the child JVM are not guaranteed to match

In the example, `mvn -version` may report one JDK while `<executable>java</executable>` finds another Java on `PATH`. If CI requires exactly Java 17, control the toolchain/`PATH` directly instead of assuming `maven.compiler.release=17` forces external generators to run on Java 17.

## 17. Exit codes and output validation must be combined

| Scenario | Child status | Output file | What should the build do? |
| --- | --- | --- | --- |
| Valid generator | `0` | Exists, valid contents | Proceed |
| Invalid mode | `7` | No valid new file should exist | Fail immediately |
| Missing input | `9` in demo | Not created | Fail immediately |
| Tool exits `0` without creating output | `0` | Missing | Validation/test must fail |
| Tool times out | No normal completion | Possibly partial | Fail, do not package |
| Executable not found | Failed to spawn | None | Fail on launch error |
| Async generator still running | No final exit status | Incomplete output | Do not run consumer yet |

**Exit code alone does not guarantee valid output data; output existence does not guarantee it came from fresh inputs; checksum/output validation does not replace trusting the executable.** Serious build engineering requires all three layers of control.

For tools with external side effects such as deployments or database migrations, never blindly re-run them in CI just because retries are convenient. Enforce idempotency, sandboxing, and explicit deployment permissions.

## 18. Security considerations when executing external tools

An external executable is **code running with the build process's privileges**. It can read the workspace, environment variables, and any secrets accessible to the runner.

Required practices:

1. Pin executable versions and verify download origins.
2. Never run untrusted scripts with artifact-publishing privileges.
3. Run build workers with least privilege.
4. Never embed passwords/tokens in committed POMs.
5. Never write credentials into `build-info.properties` or JARs.
6. Never interpolate user input unescaped into `sh -c` or `cmd /c`.
7. Never log the full CI environment.
8. Restrict broad network access for generators when unneeded.
9. Verify hashes, signatures, and provenance per repository policy.
10. When runtime config varies by environment, inject at runtime rather than rebuilding JARs with secrets.

The demo reads only `APP_MODE` and an ASCII label, requiring neither secrets nor network access. That choice intentionally keeps focus on working directory, environment, and exit codes.

## 19. Common errors and fixes

| Symptom | Common cause | Check / fix |
| --- | --- | --- |
| Tool reports missing input | cwd differs from module root | Set `workingDirectory`, verify paths |
| Works in IDE, fails with `-f` | Relies on terminal cwd | Use `project.basedir` and absolute arguments |
| Output written outside `target/` | Tool writes to `.` | Pass build directory explicitly |
| Resource missing from JAR | Missing `<resources>` or wrong phase | Add `generated-resources` to resource roots |
| `mvn generate-resources` passes yet `App` can't read it | `process-resources` hasn't run | Run next phase or `package` |
| Tool gets default mode despite `-D` | Maven property not mapped to child env | Configure `environmentVariables` |
| Child Java uses wrong JDK | `PATH` differs from Maven JVM | Verify which Java launcher is invoked |
| Tool times out | Hung process or threshold too low | Debug root cause, pick justified timeout |
| Tool errors yet Maven passes | Overly broad `successCodes` or `async=true` | Allowlist genuine success codes only, run sync |
| Tool exits `0` yet output missing | Weak tool contract, no output QA | Add resource validation/tests |
| Two modules write to same file | Hardcoded shared output path | Use each module's `project.build.directory` |
| Shell error on Windows | POSIX-only script | Use cross-platform executable or OS-specific script |
| Arguments merged wrongly | Incorrect `commandlineArgs`/quoting | Use discrete `<argument>` elements |
| `mvn compile tool:goal` runs twice | Invoked both phase and direct goal | Invoke only the needed phase |
| Stale file hides generator failure | Skipped `clean` | Use clean builds to verify |
| Logs lack child output | `outputFile`/`inheritIo`/logger routing | Check logging config |
| Generator embeds secrets into JAR | Uncontrolled environment values | Allowlist only non-sensitive generated fields |
| CI still uses stale artifact after build fails | Pipeline didn't stop or clean | Abort pipeline on Maven non-zero, verify artifact provenance |
| Maven reports child exit `7`, CI sees Maven exit `1` | Two distinct exit-status layers | CI acts on Maven status; logs reveal child code |

## 20. Short, repeatable debugging workflow

**Step 1:** verify the exact tool and JDK:

~~~bash
mvn -version
java -version
~~~

**Step 2:** inspect effective POM and config:

~~~bash
mvn help:effective-pom
mvn help:active-profiles
~~~

Look for Exec Plugin, execution ID, phase, `executable`, `workingDirectory`, `environmentVariables`, `arguments`, `timeout`, `successCodes`, and active profiles.

**Step 3:** verify the producer in isolation:

~~~bash
mvn -B clean generate-resources
~~~

In the demo, `target/generated-resources/build-info.properties` must appear. Do not expect `target/classes` to contain the resource yet at this phase.

**Step 4:** run the full producer → consumer flow:

~~~bash
mvn -B clean package
~~~

Check files in `target/generated-resources`, `target/classes`, and inside the JAR. Read test reports if Surefire fails.

**Step 5:** trigger an intentional error on the demo:

~~~bash
mvn -B -Dresource.mode=invalid.mode clean package
~~~

You must see the generator's stderr and a Maven build failure. **Do not add code `7` to `successCodes` just to make the test pass.**

**Step 6:** test invoking Maven from another directory:

~~~bash
mvn -f external-tool-demo/pom.xml clean package
~~~

Run this from the project's parent directory; verify the child still reads `inputs/label.txt` properly.

**Step 7:** never share logs containing secrets. When failures occur in CI, compare tool versions, `PATH`, Maven properties, permissions, environment allowlists, and output paths; avoid changing multiple variables at once.

## 21. Self-check questions

**Question 1.** Why is `${project.basedir}` more reliable for `workingDirectory` than relying on where `mvn` is typed?

**Answer:** `project.basedir` always points to the module's POM directory, remaining accurate when IDEs, `mvn -f`, or reactors use a different terminal cwd.

**Question 2.** Can a child read Maven CLI property `-Dresource.mode=ci` via `System.getenv("APP_MODE")` without mapping it first?

**Answer:** No. You need `<environmentVariables><APP_MODE>${resource.mode}</APP_MODE></environmentVariables>` or another explicit passing mechanism.

**Question 3.** Do both `exec:java` and `exec:exec` always spawn a Java child OS process?

**Answer:** No. `exec:exec` spawns a separate process; `exec:java` runs inside the Maven JVM.

**Question 4.** A tool exits with code `7` when only code `0` is allowed. Does Maven continue to `package`?

**Answer:** No under standard configuration; Exec Plugin fails the goal and Maven aborts the lifecycle.

**Question 5.** Is the Maven command's exit status guaranteed to equal the child's exit code?

**Answer:** No. Maven returns its own command status, typically non-zero when a goal fails; read the logs to see the child's exit code.

**Question 6.** Why is `async=true` unsuitable for a generator whose files are needed by later phases?

**Answer:** Maven can advance before the generator finishes writing files, causing race conditions or missing resources.

**Question 7.** How long is `timeout=30000`?

**Answer:** 30 seconds, because the unit is milliseconds.

**Question 8.** `mvn generate-resources` created the file, yet it is still missing from the classpath. Is something broken?

**Answer:** Not necessarily. `process-resources` has not run yet to copy resources into `target/classes`.

**Question 9.** If a generator produces `.java` files, is declaring them under `<resources>` enough to compile them?

**Answer:** No. Generated Java must be registered as a source root for the compiler; normally bind the generator at `generate-sources` and register the appropriate source root.

**Question 10.** Same POM, yet CI and a laptop produce different JARs. What can cause that?

**Answer:** Tool/executable versions, environment, locale, timezone, input files, profiles, or snapshot dependencies may differ. Pin those inputs.

**Question 11.** Should `successCodes` allow every non-zero code to avoid red builds?

**Answer:** No. Include only codes whose tool documentation explicitly defines them as valid success outcomes.

**Question 12.** Is putting a real token into `<environmentVariables>` committed in the POM safe?

**Answer:** No. Use CI secret management, least privilege, avoid logging, and never embed tokens in artifacts.

## 22. CI adoption checklist

1. Prefer a dedicated plugin when suitable, or `exec:exec` when running a general CLI.
2. Pin versions of Exec Plugin and executables.
3. Configure an explicit `workingDirectory`, typically `${project.basedir}`.
4. Pass explicit input/output paths; output into `${project.build.directory}` whenever possible.
5. Pass discrete arguments rather than uncontrolled shell strings.
6. Supply only needed child environment variables; avoid exposing secrets.
7. Map Maven properties to environment variables/args explicitly.
8. Define allowed exit codes; for mandatory generators, usually only `0`.
9. Set an appropriate timeout and fail the build on timeout.
10. Keep `async=false` when downstream phases consume the output.
11. Bind the generator to the exact producer phase.
12. Register generated resource/source roots so consumers can find them.
13. Verify outputs exist, have valid contents, and are not stale.
14. Test clean builds with `mvn clean package`.
15. Test invocation via `mvn -f` and on target OS/CI runners.
16. Manage multi-module inheritance and output paths during parallel builds.
17. Avoid duplicating default resource/compile executions unnecessarily.
18. Never embed runtime secrets into generated files.
19. Log sufficient stdout/stderr and child exit status for debugging, with redaction.
20. Ensure tool failures halt the pipeline so stale/broken artifacts are never published.

## Official references

- [MojoHaus Exec Maven Plugin — Introduction](https://www.mojohaus.org/exec-maven-plugin/)
- [MojoHaus Exec Maven Plugin — exec:exec parameters](https://www.mojohaus.org/exec-maven-plugin/exec-mojo.html)
- [MojoHaus Exec Maven Plugin — Usage](https://www.mojohaus.org/exec-maven-plugin/usage.html)
- [MojoHaus Exec Maven Plugin — exec:java](https://www.mojohaus.org/exec-maven-plugin/java-mojo.html)
- [MojoHaus Exec Maven Plugin — Running Java programs with exec:exec](https://www.mojohaus.org/exec-maven-plugin/examples/example-exec-for-java-programs.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven Resources Plugin — resources goal](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html)
- [Java 17 — Java Launcher](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
