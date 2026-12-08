# Testing a Plugin Using a Sample Project and Verifying Invocation via Maven

> **Extending Maven — Maven Build Tool.** This lesson shows how to verify a custom Maven plugin by running **an independent consumer project**. Beyond unit-testing Java code, we inspect the plugin descriptor, invoke the goal directly with full coordinates, bind the goal to the lifecycle, verify injected parameters, verify output files, and automate with the Maven Invoker Plugin.

## 1. A Maven Plugin Must Be Tested in Layers

A Maven plugin is an artifact containing **Mojos** that Maven can execute. A Java class passing when JUnit calls it directly does not prove Maven can use that class. Maven also has to:

1. Resolve the artifact by **`groupId:artifactId:version`**.
2. Open the plugin JAR and read **`META-INF/maven/plugin.xml`**.
3. Identify the goal, parameters, and requirements.
4. Inject values from the POM, command line, and Maven project context.
5. Run the goal in the right phase/execution and consumer module.
6. Handle outputs and exit codes on success or failure.

| QA Layer | What It Verifies | What It Misses |
| --- | --- | --- |
| JUnit for helper | Formatting logic, Unicode, newlines | Metadata and Maven injection |
| Plugin descriptor | Maven recognizes goal/parameters | Whether goal produces right output |
| CLI goal invocation | Maven resolves plugin and runs real goal | Lifecycle binding |
| Consumer lifecycle test | Goal runs in right phase and output is asserted | All JDK/Maven versions |
| Invoker fixtures | Maven runs multiple sample projects automatically | Scenarios not yet written |

**Goal of this lesson:** prove Maven invokes the right goal from the right artifact, creates the expected file in the right project, and fails the build when input is invalid. **`BUILD SUCCESS`** alone is not enough.

## 2. Hands-On Project

Create a **`plugin-lab`** directory containing two independent Maven projects:

~~~text
plugin-lab/
├── demo-maven-plugin/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/lesson/plugin/
│       │   ├── EmitMojo.java
│       │   └── MessageText.java
│       └── test/java/dev/lesson/plugin/MessageTextTest.java
└── sample-consumer/
    ├── pom.xml
    └── src/
        ├── main/java/dev/lesson/consumer/ConsumerApp.java
        └── test/java/dev/lesson/consumer/PluginOutputTest.java
~~~

Plugin: **`dev.lesson:demo-maven-plugin:1.0.0`**. Goal: **`emit`**. When the consumer invokes the goal, the plugin writes **`sample-consumer/target/plugin-message.txt`** with UTF-8 content:

~~~text
PLUGIN_MESSAGE=Hello Maven
~~~

With a single trailing LF. The sample project must read that exact file rather than creating a file itself to pass the test.

**Requirements:** JDK 17, Maven 3.9.x (reference 3.9.16), Maven Central or an authorized mirror to resolve plugins/dependencies. The example only installs the plugin into a test local repository and does not publish to a remote server.

## 3. Complete Plugin POM

File **`demo-maven-plugin/pom.xml`**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>demo-maven-plugin</artifactId>
    <version>1.0.0</version>
    <packaging>maven-plugin</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <plugin.tools.version>3.16.0</plugin.tools.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-plugin-api</artifactId>
            <version>3.9.16</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.maven.plugin-tools</groupId>
            <artifactId>maven-plugin-annotations</artifactId>
            <version>${plugin.tools.version}</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
                <artifactId>maven-plugin-plugin</artifactId>
                <version>${plugin.tools.version}</version>
                <configuration>
                    <goalPrefix>demo</goalPrefix>
                </configuration>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### Why Is It Configured This Way?

- **`packaging=maven-plugin`** activates the Maven plugin lifecycle, including descriptor generation; do not use ordinary `jar` packaging.
- **`maven-plugin-api`** supplies `AbstractMojo`, `MojoExecutionException`, and `MojoFailureException`. **`provided`** scope fits because the Maven runtime supplies the API.
- **`maven-plugin-annotations`** lets Plugin Tools read `@Mojo` and `@Parameter`.
- **`maven-plugin-plugin` 3.16.0** generates the descriptor. Goal **`plugin:descriptor`** is already bound by plugin packaging, so do not add a duplicate descriptor execution.
- **`goalPrefix=demo`** documents the prefix. CLI prefix lookup still depends on `pluginGroups`; we prefer full `groupId`/`artifactId`/`version` invocation.
- JUnit Jupiter is used only in `test` scope.
- Compiler release 17 is the binary baseline. Never claim the plugin runs on Java 11 when compiled for Java 17.
- Per official guidance, **`prefix-maven-plugin`** is the standard format for plugins outside Apache Maven. **`maven-prefix-plugin`** is reserved for official Apache Maven plugins.

**Warning:** Plugin API compatibility with the Maven runtime is a separate issue from Java bytecode target. To support multiple Maven versions, test a Maven/JDK compatibility matrix.

## 4. Java Code for the Plugin

File **`demo-maven-plugin/src/main/java/dev/lesson/plugin/MessageText.java`**:

~~~java
package dev.lesson.plugin;

final class MessageText {
    private MessageText() {
    }

    static String render(String message) {
        return "PLUGIN_MESSAGE=" + message + "\n";
    }
}
~~~

File **`demo-maven-plugin/src/main/java/dev/lesson/plugin/EmitMojo.java`**:

~~~java
package dev.lesson.plugin;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.apache.maven.plugin.AbstractMojo;
import org.apache.maven.plugin.MojoExecutionException;
import org.apache.maven.plugin.MojoFailureException;
import org.apache.maven.plugins.annotations.LifecyclePhase;
import org.apache.maven.plugins.annotations.Mojo;
import org.apache.maven.plugins.annotations.Parameter;

/**
 * Emits a UTF-8 file for the project invoking this Maven goal.
 */
@Mojo(
    name = "emit",
    defaultPhase = LifecyclePhase.GENERATE_RESOURCES,
    threadSafe = true
)
public final class EmitMojo extends AbstractMojo {

    @Parameter(property = "demo.message", defaultValue = "Hello Maven")
    private String message;

    @Parameter(
        defaultValue = "${project.build.directory}",
        readonly = true,
        required = true
    )
    private File buildDirectory;

    @Override
    public void execute()
            throws MojoExecutionException, MojoFailureException {
        if (message == null || message.isBlank()) {
            throw new MojoFailureException(
                "demo.message must not be blank");
        }

        Path output = buildDirectory.toPath()
                .resolve("plugin-message.txt");

        try {
            Files.createDirectories(output.getParent());
            Files.writeString(
                output,
                MessageText.render(message),
                StandardCharsets.UTF_8
            );
            getLog().info("WROTE plugin-message.txt");
        } catch (IOException e) {
            throw new MojoExecutionException(
                "Cannot write plugin-message.txt", e);
        }
    }
}
~~~

### Analyzing the Mojo

**`@Mojo(name="emit")`** sets the goal name. **`defaultPhase=GENERATE_RESOURCES`** is goal metadata; it **does not auto-bind** into every consumer project's lifecycle when the plugin is merely listed in `build/plugins`.

**`threadSafe=true`** is the author's commitment to safe parallel execution. The example uses each project's own build directory and has no shared mutable static state. Real plugins must audit race conditions before claiming this flag.

**`@Parameter(property="demo.message", defaultValue="Hello Maven")`** lets users pass **`-Ddemo.message=...`**. **`@Parameter(defaultValue="${project.build.directory}")`** receives the `target` directory of the project invoking the goal. That is why testing with a consumer POM is essential: instantiating `new EmitMojo()` in a unit test leaves these fields uninjected by Maven.

**`MojoFailureException`** describes invalid user input; **`MojoExecutionException`** wraps execution failures and I/O causes. **`getLog().info`** integrates with Maven logging. **`StandardCharsets.UTF_8`** and LF in `MessageText` enable exact content assertions.

The code writes only under the project's `target` directory and leaves consumer sources/POM untouched. If write permissions are lacking, the exception fails Maven as intended.

## 5. Plugin Unit Tests

File **`demo-maven-plugin/src/test/java/dev/lesson/plugin/MessageTextTest.java`**:

~~~java
package dev.lesson.plugin;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class MessageTextTest {

    @Test
    void formatsWithPrefixAndLf() {
        assertEquals(
            "PLUGIN_MESSAGE=Hello Maven\n",
            MessageText.render("Hello Maven")
        );
    }

    @Test
    void preservesVietnameseText() {
        assertEquals(
            "PLUGIN_MESSAGE=Chào Maven\n",
            MessageText.render("Chào Maven")
        );
    }
}
~~~

These are two fast unit tests. They catch formatting and Unicode bugs, yet **cannot prove the descriptor was generated, the goal resolves, Maven injects fields, or the goal runs in the right phase**.

## 6. Building the Plugin and Installing into an Isolated Local Repository

From the **`plugin-lab`** root, Bash:

~~~bash
REPO="$(pwd)/.m2-lab"
mvn -B -ntp -Dmaven.repo.local="$REPO" \
  -f demo-maven-plugin/pom.xml clean install
~~~

PowerShell, written on a single line to avoid shell line-continuation differences:

~~~powershell
$repo = Join-Path (Get-Location).Path ".m2-lab"
mvn -B -ntp "-Dmaven.repo.local=$repo" -f demo-maven-plugin/pom.xml clean install
~~~

Expected steps:

1. Maven compiles Java 17.
2. Maven Plugin Plugin processes Mojo annotations and generates the descriptor.
3. Surefire runs `MessageTextTest`.
4. Maven packages the plugin JAR.
5. Installs the plugin artifact into **`.m2-lab`**, without publishing remotely.

Expected local Maven repository layout:

~~~text
.m2-lab/dev/lesson/demo-maven-plugin/1.0.0/
    demo-maven-plugin-1.0.0.jar
    demo-maven-plugin-1.0.0.pom
~~~

The **`install`** command is not **`deploy`**. No repository publish URL or credentials are needed. Passing **`maven.repo.local`** does not enable offline mode; on first run Maven can still fetch artifacts from authorized sources.

### Checking the Plugin Descriptor Inside the JAR

~~~bash
jar tf demo-maven-plugin/target/demo-maven-plugin-1.0.0.jar
~~~

The listing must include:

~~~text
META-INF/maven/plugin.xml
~~~

And typically a copy of the descriptor exists at:

~~~text
demo-maven-plugin/target/classes/META-INF/maven/plugin.xml
~~~

Illustrative descriptor excerpt:

~~~xml
<mojo>
    <goal>emit</goal>
    <implementation>dev.lesson.plugin.EmitMojo</implementation>
</mojo>
~~~

This is only a fragment, **not the complete XML to copy**. The real descriptor includes metadata for goals and parameters. If the descriptor is missing, inspect packaging, annotations, Plugin Plugin version, and `plugin:descriptor` logs; never assume passing unit tests is enough.

## 7. Consumer Project POM

File **`sample-consumer/pom.xml`**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>sample-consumer</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
        <plugins>
            <plugin>
                <groupId>dev.lesson</groupId>
                <artifactId>demo-maven-plugin</artifactId>
                <version>1.0.0</version>
                <executions>
                    <execution>
                        <id>emit-consumer-message</id>
                        <phase>generate-resources</phase>
                        <goals>
                            <goal>emit</goal>
                        </goals>
                    </execution>
                </executions>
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
                <configuration>
                    <systemPropertyVariables>
                        <demo.output.file>${project.build.directory}/plugin-message.txt</demo.output.file>
                    </systemPropertyVariables>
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
~~~

**Explanation:**

- The custom plugin is declared under **`build/plugins`**, not Java application `dependencies`.
- Plugin version and GAV match the installed build.
- Execution ID **`emit-consumer-message`** identifies the invocation inside the consumer.
- Phase **`generate-resources`** runs before compile/test, ensuring the file exists before consumer JUnit reads it.
- Surefire passes system property **`demo.output.file`** to JUnit so the test locates the target file. This is a property for **the test**, distinct from **`demo.message`**, which is input to the Mojo.
- The POM does not hardcode a message, so the default is **`Hello Maven`**.

## 8. Consumer Code and Test Verifying Real Output

File **`sample-consumer/src/main/java/dev/lesson/consumer/ConsumerApp.java`**:

~~~java
package dev.lesson.consumer;

public final class ConsumerApp {
    private ConsumerApp() {
    }

    public static String status() {
        return "CONSUMER_OK";
    }

    public static void main(String[] args) {
        System.out.println(status());
    }
}
~~~

File **`sample-consumer/src/test/java/dev/lesson/consumer/PluginOutputTest.java`**:

~~~java
package dev.lesson.consumer;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;

class PluginOutputTest {

    @Test
    void pluginCreatedFileInConsumerTarget() throws IOException {
        String fileName = System.getProperty("demo.output.file");
        assertNotNull(fileName, "Missing Surefire output property");

        Path output = Path.of(fileName);
        assertTrue(Files.isRegularFile(output));

        assertEquals(
            "PLUGIN_MESSAGE=Hello Maven\n",
            Files.readString(output, StandardCharsets.UTF_8)
        );
    }

    @Test
    void ordinaryJavaCodeRuns() {
        assertEquals("CONSUMER_OK", ConsumerApp.status());
    }
}
~~~

The first test **does not create the generated file**. It catches errors if the Mojo was never called, wrote to the wrong `target`, used the wrong UTF-8 encoding, or produced wrong content. You must run **`clean verify`** to wipe old files; otherwise a stale file from a prior run could yield a false green even when the goal is disabled.

## 9. Verifying Direct Goal Invocation with Maven

From the **`plugin-lab`** root, after installing the plugin:

~~~bash
REPO="$(pwd)/.m2-lab"
mvn -B -ntp -Dmaven.repo.local="$REPO" \
  -f sample-consumer/pom.xml \
  dev.lesson:demo-maven-plugin:1.0.0:emit
~~~

Fully-qualified syntax:

~~~text
groupId : artifactId : version : goal
dev.lesson : demo-maven-plugin : 1.0.0 : emit
~~~

Maven resolves the exact plugin, reads the descriptor, injects parameters, and calls **`EmitMojo.execute()`** in the consumer context.

Expected log excerpt:

~~~text
[INFO] --- demo-maven-plugin:1.0.0:emit (default-cli) @ sample-consumer ---
[INFO] WROTE plugin-message.txt
[INFO] BUILD SUCCESS
~~~

**`default-cli`** is typically the execution ID when a goal is invoked directly. Read the output:

~~~bash
cat sample-consumer/target/plugin-message.txt
~~~

Displayed result:

~~~text
PLUGIN_MESSAGE=Hello Maven
~~~

The file has a trailing LF. Note: **a direct goal invocation does not automatically run the full lifecycle** through compile/test. This checks goal invocation, not full consumer QA.

In PowerShell:

~~~powershell
$repo = Join-Path (Get-Location).Path ".m2-lab"
mvn -B -ntp "-Dmaven.repo.local=$repo" -f sample-consumer/pom.xml dev.lesson:demo-maven-plugin:1.0.0:emit
Get-Content -Encoding UTF8 sample-consumer/target/plugin-message.txt
~~~

## 10. Verifying the Goal Through the Lifecycle

From the **`plugin-lab`** root:

~~~bash
REPO="$(pwd)/.m2-lab"
mvn -B -ntp -Dmaven.repo.local="$REPO" \
  -f sample-consumer/pom.xml clean verify
~~~

What must occur:

1. `clean` removes consumer `target`.
2. Phase `generate-resources` runs **`emit-consumer-message`**.
3. The plugin writes `plugin-message.txt`.
4. Compiler processes Java sources and tests.
5. Surefire runs `PluginOutputTest`, verifying the output file.
6. Maven advances to `verify` if tests pass.

Illustrative log:

~~~text
[INFO] --- demo-maven-plugin:1.0.0:emit (emit-consumer-message) @ sample-consumer ---
[INFO] WROTE plugin-message.txt
[INFO] --- maven-surefire-plugin:3.5.2:test (default-test) @ sample-consumer ---
[INFO] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
~~~

To conclude the plugin works, you need **both the goal banner and the output assertion**. Seeing `BUILD SUCCESS` without the goal banner may mean the plugin was never invoked.

After building, Java main:

~~~bash
java -cp sample-consumer/target/classes dev.lesson.consumer.ConsumerApp
~~~

Exact stdout:

~~~text
CONSUMER_OK
~~~

That is the Java app's stdout, **distinct from Maven Mojo logging**.

## 11. Testing Parameter Configuration

The Mojo declares:

~~~java
@Parameter(property = "demo.message", defaultValue = "Hello Maven")
private String message;
~~~

Invoke the goal with a CLI property:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" \
  -f sample-consumer/pom.xml \
  "-Ddemo.message=Chào Maven" \
  dev.lesson:demo-maven-plugin:1.0.0:emit
~~~

Expected file content:

~~~text
PLUGIN_MESSAGE=Chào Maven
~~~

To supply the message from the POM, add this fragment inside the consumer's plugin declaration:

~~~xml
<configuration>
    <message>Chào từ POM</message>
</configuration>
~~~

The corresponding file will contain:

~~~text
PLUGIN_MESSAGE=Chào từ POM
~~~

**Test warning:** The consumer JUnit test asserts **`Hello Maven`**. If you change the message and run **`verify`**, update the expected value or test configuration to match the new case. Never delete assertions just to make a build green.

### Negative Test with Blank Input

In Bash:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" \
  -f sample-consumer/pom.xml \
  "-Ddemo.message=   " \
  dev.lesson:demo-maven-plugin:1.0.0:emit
~~~

When the CLI passes spaces only, **`String.isBlank()`** returns `true`, the Mojo throws **`MojoFailureException`**, and Maven is expected to report:

~~~text
demo.message must not be blank
~~~

This is an **expected failure**. In CI, assert a non-zero exit code and the right error category; never treat an unrelated network or permission failure as a passing negative test.

If the output directory is unwritable, **`IOException`** is preserved as cause inside **`MojoExecutionException`**; do not break host filesystem permissions to simulate this—use an isolated test sandbox.

## 12. Inspecting the Plugin Descriptor with the Maven Help Plugin

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" \
  -f sample-consumer/pom.xml \
  org.apache.maven.plugins:maven-help-plugin:3.5.2:describe \
  -Dplugin=dev.lesson:demo-maven-plugin:1.0.0 \
  -Dgoal=emit -Ddetail=true
~~~

This command verifies Maven understands the **`emit`** goal and its parameters in the descriptor. It **does not run `emit` logic**. Thus direct invocation or consumer lifecycle tests are still required.

### Short Prefix vs. Fully-Qualified Goal

The command:

~~~bash
mvn demo:emit
~~~

can fail with **`No plugin found for prefix 'demo'`** if custom groupId **`dev.lesson`** is not yet in plugin-group lookup. Settings can declare the fragment:

~~~xml
<pluginGroups>
    <pluginGroup>dev.lesson</pluginGroup>
</pluginGroups>
~~~

However, during QA, invoking **`dev.lesson:demo-maven-plugin:1.0.0:emit`** is simpler: no guessing prefix metadata and no modifying global settings.

### Declaring a Plugin Does Not Mean Running Its Goal

| Scenario | Does the Goal Run? |
| --- | --- |
| Plugin only in `build/plugins`, no execution | Not automatically |
| Only in `pluginManagement` | No |
| `@Mojo` has `defaultPhase` yet consumer has no execution | Not automatically |
| Consumer binds `emit` at `generate-resources`, runs `verify` | Yes |
| Direct invocation of fully-qualified goal | Yes |
| Only runs `validate`, goal bound at `generate-resources` | Phase not reached |

Execution ID in the consumer and goal name are two different things. **`emit`** is the goal; **`emit-consumer-message`** is the execution ID users see in the log.

## 13. Automating with the Maven Invoker Plugin

To test multiple Maven consumers in CI, Maven provides **`maven-invoker-plugin` 3.10.1**. Its goals:

- **`invoker:install`** stages the plugin artifact in an IT repository.
- **`invoker:integration-test`** executes the Maven test projects.
- **`invoker:verify`** verifies results.
- **`invoker:run`** executes and verifies a set of fixtures in one goal.

This is an **optional advanced addition** to the plugin project. Directory layout:

~~~text
demo-maven-plugin/
└── src/it/
    └── emit-basic/
        ├── pom.xml
        ├── invoker.properties
        └── verify.bsh
~~~

Add the following fragment to **`build/plugins`** of the plugin POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-invoker-plugin</artifactId>
    <version>3.10.1</version>
    <configuration>
        <projectsDirectory>src/it</projectsDirectory>
        <cloneProjectsTo>${project.build.directory}/it</cloneProjectsTo>
        <localRepositoryPath>${project.build.directory}/it-repo</localRepositoryPath>
        <postBuildHookScript>verify</postBuildHookScript>
    </configuration>
    <executions>
        <execution>
            <id>plugin-it</id>
            <goals>
                <goal>install</goal>
                <goal>run</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Fixture **`src/it/emit-basic/pom.xml`**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.lesson.it</groupId>
    <artifactId>emit-basic-fixture</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <build>
        <plugins>
            <plugin>
                <groupId>dev.lesson</groupId>
                <artifactId>demo-maven-plugin</artifactId>
                <version>1.0.0</version>
                <executions>
                    <execution>
                        <id>emit-fixture-message</id>
                        <phase>generate-resources</phase>
                        <goals>
                            <goal>emit</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Fixture **`src/it/emit-basic/invoker.properties`**:

~~~properties
invoker.goals = generate-resources
invoker.buildResult = success
~~~

Fixture **`src/it/emit-basic/verify.bsh`**:

~~~java
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

File output = new File(basedir, "target/plugin-message.txt");

if (!output.isFile()) {
    throw new java.io.FileNotFoundException(
        "Missing plugin output: " + output
    );
}

String actual = new String(
    Files.readAllBytes(output.toPath()),
    StandardCharsets.UTF_8
);

if (!"PLUGIN_MESSAGE=Hello Maven\n".equals(actual)) {
    throw new IllegalStateException("Unexpected output: " + actual);
}

return true;
~~~

**`verify.bsh` is a BeanShell hook script**, not a standalone Java class compiled by `javac`. Invoker supplies the **`basedir`** variable. The hook verifies the file and its contents; throwing an exception fails the integration test.

After adding the configuration and fixtures:

~~~bash
mvn -B -ntp -Dmaven.repo.local="$REPO" \
  -f demo-maven-plugin/pom.xml clean verify
~~~

Invoker can save logs at **`demo-maven-plugin/target/it/emit-basic/build.log`** per `cloneProjectsTo`. Inspect both goal invocations and hook results. If the goal fails to write the file yet Maven exits cleanly, the hook must catch the failure—that is the value of integration verification.

### What Else Can Invoker Verify?

Additional fixtures you can add:

- Default message.
- CLI/POM override with Unicode.
- Invalid input and expected build failure.
- Multi-module reactor verifying output in each module's own `target`.
- Parallel build if the plugin declares `threadSafe`.
- Windows/Linux and supported Maven/JDK versions.

Each fixture must assert **actual output or failure reason**, not just build exit code 0.

## 14. Plugin Testing Harness: How Does It Differ from Invoker?

Apache Maven also provides the **Maven Plugin Testing Harness** to test Mojos with context and injected parameters without spawning a child Maven process per case. Older APIs used **`MojoRule`**, while newer ones offer **`@MojoTest`/`@InjectMojo`** with JUnit Jupiter. Choose the exact API matching your pinned version.

| Approach | Best Used to Verify |
| --- | --- |
| JUnit unit tests | Pure Java logic, validation, formatting |
| Plugin Testing Harness | Mojo injection/behavior inside a test context |
| Consumer Maven project | GAV resolution, descriptor, CLI invocation, lifecycle, file output |
| Maven Invoker Plugin | Automating many consumer project tests in CI |

**Do not skip consumer/Invoker tests just because unit coverage is high.** The Maven lifecycle and plugin metadata are two surfaces helper unit tests cannot observe.

## 15. Common Errors and How to Investigate

| Symptom | Likely Root Cause | Check Step |
| --- | --- | --- |
| JAR lacks `plugin.xml` | Wrong packaging/descriptor generation | `maven-plugin` packaging, plugin-plugin logs |
| `Could not find goal emit` | Annotation/descriptor or version mismatch | `@Mojo` name, `plugin.xml`, GAV |
| Plugin not found | Not installed or different local repo | Use same `-Dmaven.repo.local` |
| `No plugin found for prefix demo` | Custom plugin group not in lookup | Invoke fully-qualified GAV |
| Consumer `BUILD SUCCESS` yet no output | Missing execution or phase not reached | `build/plugins/executions` and goal banner |
| File written to wrong `target` | Hardcoded path or broken injection | `project.build.directory` |
| Consumer test reads stale file | Forgot `clean` | Run `clean verify` |
| Unicode/EOL mismatch | Unclear charset/newline | Assert UTF-8 and LF |
| Override ignored | Wrong property or POM config takes precedence | `@Parameter`, `help:describe` |
| Blank input accepted | Validation skipped or message overridden | `MojoFailureException` and CLI property |
| Vague I/O error | Lost exception cause | `MojoExecutionException(message, cause)` |
| API/class version error | Incompatible Maven/JDK runtime | `mvn -version`, Java target |
| Invoker passes yet file wrong | Missing verify hook | Assert exact content |
| CI runs stale plugin artifact | Repo cache or version mismatch | Isolated repo and pinned GAV |
| Parallel build race | Shared state/path | Multi-module/parallel fixtures |

**For deeper logs**, use **`mvn -e`** to inspect the cause chain and **`mvn -X`** to inspect plugin resolution/parameters. Debug logs can reveal internal URLs, paths, and sensitive details; redact before sharing.

A Maven **`Failed to execute goal`** error should be traced with **`plugin:version:goal`, execution ID, and project `artifactId`**, rather than just noting `BUILD FAILURE`.

## 16. Checklist for Taking a Maven Plugin to CI/Release

- [ ] POM uses `packaging=maven-plugin` and plugin name follows convention.
- [ ] Maven API, Plugin Tools, compiler, and JDK versions are pinned.
- [ ] JUnit unit tests exist for pure Java logic.
- [ ] Plugin JAR contains `META-INF/maven/plugin.xml`.
- [ ] Descriptor contains expected goal/parameter names.
- [ ] Plugin installed into an isolated local repository for integration QA.
- [ ] Consumer POM declares exact GAV/version and `build/plugins/executions`.
- [ ] Direct CLI goal runs and logs expected version/goal/module.
- [ ] Lifecycle goal runs in expected phase and execution ID.
- [ ] Consumer `clean verify` checks fresh files, not stale output.
- [ ] Tests verify UTF-8, LF, content, and output directory.
- [ ] Defaults, CLI overrides, and POM config are tested independently.
- [ ] Blank/invalid input triggers Maven failure with the right reason.
- [ ] I/O errors preserve cause with no silent success.
- [ ] Invoker fixtures or consumer verification script runs in CI.
- [ ] Short plugin prefix is not used in place of GAV during initial QA.
- [ ] Maven/JDK compatibility tested against published baselines.
- [ ] Multi-module/parallel behavior tested if `threadSafe` is declared.
- [ ] Untrusted plugin code never runs alongside release credentials.
- [ ] Never use `-fn` or skip quality gates for a fake green build.
- [ ] Publish plugin only after QA reports and review.

**Conclusion:** A Maven plugin is only truly verified when **Maven locates the right plugin artifact, reads its descriptor, runs the goal in a sample project, and produces asserted results**. Unit tests matter yet are insufficient; consumer POMs and Maven Invoker fixtures test the behavior real users experience.

## Official Sources

- [Apache Maven — Guide to Developing Java Plugins](https://maven.apache.org/guides/plugin/guide-java-plugin-development.html)
- [Maven Plugin Plugin — Java Annotations](https://maven.apache.org/plugin-tools/maven-plugin-plugin/examples/using-annotations.html)
- [Maven Plugin Plugin — descriptor goal](https://maven.apache.org/plugin-tools/maven-plugin-plugin/descriptor-mojo.html)
- [Apache Maven — Plugin Prefix Resolution](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html)
- [Apache Maven — Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Invoker Plugin — Overview](https://maven.apache.org/plugins/maven-invoker-plugin/)
- [Maven Invoker Plugin — Usage](https://maven.apache.org/plugins/maven-invoker-plugin/usage.html)
- [Maven Invoker Plugin — Pre/Post Build Scripts](https://maven.apache.org/plugins/maven-invoker-plugin/examples/pre-post-build-script.html)
- [Maven Plugin Testing Harness — Getting Started](https://maven.apache.org/plugin-testing/maven-plugin-testing-harness/getting-started/index.html)
- [Apache Maven — Plugin Compatibility Plan](https://maven.apache.org/developers/compatibility-plan.html)

*This lab uses Java 17, Maven 3.9.x, Maven Plugin Plugin/Annotations 3.16.0, Maven Plugin API 3.9.16, Maven Invoker Plugin 3.10.1, Compiler Plugin 3.13.0, Surefire 3.5.2, and JUnit Jupiter 5.11.4. Commands and outputs are examples for hands-on practice; no claim is made that Maven was compiled or executed during authoring.*