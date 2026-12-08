# Choosing the Right Phase for a New Automation Step in Maven

## 1. Why Does Phase Choice Matter?

Suppose you need to add an automation step to a Maven build. That step might generate Java code, produce configuration files, enforce conventions, validate a packaged JAR, or start an environment for integration tests. The exact same plugin goal **placed in different phases can yield completely different results**:

- Placing a **resource-generation** step after Maven has already copied resources: the file gets generated yet is missing from the application classpath.
- Placing a **JAR verification** step before packaging: the build fails because no JAR exists yet, even though the source code is completely valid.
- Placing a policy check in `verify` when it could fail fast in `validate`: wastes compile/test time unnecessarily.
- Placing integration-test cleanup in a phase the pipeline does not reach: leaves containers, ports, or temporary resources behind.
- Placing a step with side effects like uploading in `package`: every time a developer merely packages locally, they accidentally call APIs or publish data.
- Declaring a plugin only in `<pluginManagement>` and forgetting to configure an actual execution: thinking automation is enabled when the goal has never run.

**Core rule:** Do not start by asking "which goals does this plugin have?". Start with **what inputs the automation step needs, what outputs it produces, and which downstream step needs those outputs ready**. Choose the phase from that before–after relationship.

In Maven, a **phase** is a milestone in a lifecycle, a **goal** is a specific plugin task, and an **execution binding** attaches a goal to a phase.

## 2. Mental Model: Inputs → New Step → Outputs → Next Step

Consider three scenarios:

~~~text
Scenario A — generating Java sources
   model / schema
         |
         v
  [generate-sources]  generates *.java
         |
         v
  [compile]           javac reads registered sources

Scenario B — generating resources
   build metadata
         |
         v
  [generate-resources] generates build-info.properties
         |
         v
  [process-resources]  copies into target/classes
         |
         v
  [test/package]       app/tests read the resource

Scenario C — verifying the artifact
   sources and tests
         |
         v
  [package]           produces JAR/WAR
         |
         v
  [verify]            verifies artifact and quality gates
         |
         v
  [install/deploy]    publishes artifact to local/remote repository
~~~

Choosing the right phase means ensuring **outputs of the new step appear before another goal needs them**, while **not running too early before prerequisites exist**.

Do not use "it worked once on my laptop" as the standard. Caches, leftover `target` files, or a different Maven command can hide ordering bugs. An automation step must work **from a clean state**, in CI, and across all modules where it is meant to apply.

## 3. Lifecycle and Phase: Grasp the Framework First

Maven has three built-in lifecycles: `default`, `clean`, and `site`.

- **Default lifecycle**: preparing, compiling, testing, packaging, verifying, installing, and deploying artifacts.
- **Clean lifecycle**: removing build-generated outputs.
- **Site lifecycle**: generating and publishing project site/reports.

Below are notable milestones of the **default lifecycle** in basic order:

~~~text
validate
initialize
generate-sources
process-sources
generate-resources
process-resources
compile
process-classes
generate-test-sources
process-test-sources
generate-test-resources
process-test-resources
test-compile
process-test-classes
test
prepare-package
package
pre-integration-test
integration-test
post-integration-test
verify
install
deploy
~~~

The list above does not enumerate every intermediate phase, yet shows the key milestones for placing automation.

### 3.1. Invoking a phase differs from invoking a goal directly

~~~bash
mvn compile
mvn compiler:compile
~~~

In Maven 3 with standard `jar` packaging:

- `mvn compile` tells Maven to traverse phases from the start of the default lifecycle through `compile`, running goals bound to those phases.
- `mvn compiler:compile` invokes the Compiler Plugin goal directly, **without automatically executing all preceding phases**.

A special goal can fork a lifecycle per its own metadata; therefore, it is also inaccurate to claim every direct goal absolutely never runs any extra phases.

### 3.2. Invoking a higher target phase pulls in preceding phases

~~~bash
mvn clean verify
~~~

Maven runs the clean lifecycle through `clean`, then the default lifecycle through `verify`. There is no need to specify `compile test package verify` as a separate chain. If a pipeline needs pre-release verification, `verify` is usually the appropriate milestone, **provided the plugins/checks are actually bound**.

### 3.3. Important note on Maven 3 vs. Maven 4

The hands-on examples below use **Maven 3.9.x + JDK 17** as the baseline for explaining phase ordering. Maven 4 documentation introduces changes around `before:`/`after:` phases and behavior when invoking certain intermediate phases. For instance, in Maven 4, invoking `compile` can include `process-classes` goals after it; invoking `prepare-package` may already produce the JAR; and invoking `integration-test` may handle cleanup that Maven 3 does not automatically run when stopping at that milestone.

Therefore, **do not turn a Maven 3-specific rule of thumb into an absolute claim for all of Maven 4**. Choosing by input/output data remains a sound principle in both, yet you must check the version and actual lifecycle execution plan:

~~~bash
mvn -version
~~~

## 4. Decision Table: Where Should the New Automation Step Go?

| What Does the New Step Need to Do? | Usually Appropriate Phase | Why? |
| --- | --- | --- |
| Validate JDK/Maven versions, baseline project policies | `validate` | Fail fast before compile/test cost |
| Initialize properties or prepare shared build state | `initialize` | Ready before source/resource generation steps |
| Generate Java code from schema, OpenAPI, or model | `generate-sources` | Code is generated before `compile` |
| Transform Java sources before compiling | `process-sources` | Processes inputs after generation, before compiler |
| Generate config files or data needed in packaging | `generate-resources` | Files exist before `process-resources` |
| Copy/filter resources and prepare classpath resources | `process-resources` | Places files into output directory |
| Transform classes/bytecode after compilation | `process-classes` | Only runs once `.class` files exist |
| Generate code used only in unit tests | `generate-test-sources` | Ready before `test-compile` |
| Generate test resources | `generate-test-resources` | Ready before `process-test-resources` |
| Copy/filter test resources | `process-test-resources` | Places test data onto test classpath |
| Run unit tests | `test` | Main and test classes are compiled |
| Arrange/prepare contents before packaging | `prepare-package` | Files prepared right before artifact creation |
| Build the distributable artifact | `package` | Maven packaging plugin builds JAR/WAR |
| Start services for integration tests | `pre-integration-test` (Maven 3), or Maven 4 equivalent hook | Environment exists before integration tests |
| Run integration tests against the started system | `integration-test` | Artifact/environment ready |
| Clean up services, collect data after integration tests | `post-integration-test` (Maven 3), or Maven 4 equivalent hook | Runs after tests |
| Check test results, artifact, and quality gates after packaging | `verify` | Fail before `install`/`deploy` |
| Install artifact into local Maven repository | `install` | Only when needed by other local projects |
| Publish artifact to remote repository | `deploy` | Only in authorized release workflows |

This table is a **starting point**, not a rigid law for every goal. A plugin goal can have another default phase or run preparatory steps itself. If a check needs only POM metadata, `validate` makes sense; if a check needs the packaged JAR file, choose a point after the real artifact exists.

## 5. Five Questions Before Choosing a Phase

Before adding an execution, write down:

1. **What are the inputs?** POM metadata, Java sources, generated sources, test classes, JAR/WAR, or a started service?
2. **Who produces those inputs?** Which goal/plugin, in which phase? Could it be skipped under another profile or packaging?
3. **What are the automation's outputs?** Files, source roots, test reports, auxiliary artifacts, verification results, or external side effects?
4. **Who consumes the outputs and when?** Compiler, Resources Plugin, Surefire, JAR Plugin, Failsafe, or deploy?
5. **What happens if run twice from the same state?** Will it overwrite, corrupt files, depend on machine-specific paths, leak secrets, or cause side effects?

A complete sample answer:

> "I need to create `build-info.properties` for the program to read from the classpath. It takes build properties, writes a text file under `target/generated-resources/...`, and Maven Resources Plugin must copy that file into `target/classes` before compile/test/package. Therefore, bind the generation step at `generate-resources`, then configure `<resources>` so Resources Plugin picks up that directory in `process-resources`."

This answer is grounded in **dependency relationships between steps**, not merely matching the word "resources".

## 6. Java 17 Example: Generating a Resource Before Maven Copies Resources

We build a project with **two automation steps**:

- Step A: generate `build-info.properties` at `generate-resources`.
- Step B: at `verify`, check that the resource file was copied onto the classpath and the JAR was created.

The project has a Java class reading the resource and a JUnit test confirming the outcome. This example uses Maven AntRun Plugin to illustrate timing with simple Ant tasks; real projects should prefer dedicated plugins when available.

### 6.1. Project structure

~~~text
phase-choice-lab/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/demo/phase/App.java
    │   └── resources/app.properties
    └── test/
        └── java/demo/phase/AppTest.java
~~~

Do not create `src/main/resources/build-info.properties` manually. This file is **generated inside `target`** by Maven.

### 6.2. Complete POM: `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.phase</groupId>
    <artifactId>phase-choice-lab</artifactId>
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
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
            </resource>
            <resource>
                <directory>${project.build.directory}/generated-resources/demo</directory>
                <filtering>false</filtering>
            </resource>
        </resources>

        <plugins>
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
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>generate-build-info</id>
                        <phase>generate-resources</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}/generated-resources/demo"/>
                                <echo
                                    file="${project.build.directory}/generated-resources/demo/build-info.properties"
                                    message="channel=generated"
                                    encoding="UTF-8"/>
                            </target>
                        </configuration>
                    </execution>
                    <execution>
                        <id>verify-outputs</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <available
                                    file="${project.build.outputDirectory}/build-info.properties"
                                    property="resource.ready"/>
                                <fail unless="resource.ready"
                                      message="Copied build-info.properties is missing"/>
                                <available
                                    file="${project.build.directory}/${project.build.finalName}.jar"
                                    property="jar.ready"/>
                                <fail unless="jar.ready"
                                      message="Expected JAR is missing"/>
                                <echo message="VERIFY: generated resource and JAR exist"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Important design points:**

- `<packaging>jar</packaging>` gives Maven default bindings for a JAR project.
- `generate-build-info` binds to `generate-resources`: creates the file before Resources Plugin runs at `process-resources`.
- `<resources>` declares **both** the standard resource directory and the generated directory under `target`. If you only declare the generated directory and forget `src/main/resources`, you can accidentally drop standard source resources from the build.
- `maven-resources-plugin` is pinned at version 3.3.1; goal `resources:resources` is bound by Maven per packaging at `process-resources`.
- `verify-outputs` binds at `verify`: checks **after** the `package` phase. The checks inspect `target/classes/build-info.properties` and the built JAR.
- Ant tasks `mkdir`, `echo`, `available`, and `fail` are standard Ant tasks. `echo` writes ASCII content; specifying UTF-8 clarifies intent if non-ASCII characters are added later.
- Two executions have distinct IDs, making logs easy to follow and allowing direct invocation via `goal@executionId` when diagnosing.

This is a complete POM needing no custom parent or hypothetical repository. Plugins and JUnit at the specified versions are resolved by Maven from a valid repository (typically Maven Central).

### 6.3. Source resource `src/main/resources/app.properties`

~~~properties
app.name=phase-lab
~~~

This file exists before the build. Maven Resources Plugin copies it to `target/classes/app.properties`.

### 6.4. `src/main/java/demo/phase/App.java`

~~~java
package demo.phase;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String get(String resource, String key) throws IOException {
        Properties values = new Properties();

        try (InputStream input =
                     App.class.getResourceAsStream("/" + resource)) {
            if (input == null) {
                throw new IOException("Resource not found: " + resource);
            }
            values.load(input);
        }

        String result = values.getProperty(key);
        if (result == null) {
            throw new IOException("Property not found: " + key);
        }
        return result;
    }

    public static void main(String[] args) throws IOException {
        System.out.println("app=" + get("app.properties", "app.name"));
        System.out.println("channel=" + get("build-info.properties", "channel"));
    }
}
~~~

This class uses the Java standard library and compiles on Java 17. `Properties.load(InputStream)` is suitable for the two ASCII files in the example. If storing UTF-8 Vietnamese Unicode values later, use `Properties.load(Reader)` with an `InputStreamReader(..., UTF_8)` to control encoding explicitly.

**Java does not invoke Maven automatically** when running `main`. The app only sees resources that Maven already copied onto the artifact classpath or `target/classes`.

### 6.5. `src/test/java/demo/phase/AppTest.java`

~~~java
package demo.phase;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void readsStandardResource() throws IOException {
        assertEquals("phase-lab", App.get("app.properties", "app.name"));
    }

    @Test
    void readsGeneratedResource() throws IOException {
        assertEquals("generated",
                     App.get("build-info.properties", "channel"));
    }
}
~~~

The second test is educationally valuable: if the wrong phase is chosen so the generated resource has not been copied, Surefire catches it with `Resource not found: build-info.properties` instead of letting the bug reach production.

## 7. Running the Correct Setup: `clean verify`

From the `phase-choice-lab` directory:

~~~bash
mvn -version
mvn -B -ntp clean verify
~~~

On **Maven 3.9.x** with the demo project, the primary sequence is:

~~~text
[clean]                  deletes target from previous build
[generate-resources]     antrun:run (generate-build-info)
[process-resources]      resources:resources (default-resources)
[compile]                compiler:compile (default-compile)
[process-test-resources] resources:testResources
[test-compile]           compiler:testCompile
[test]                   surefire:test
[package]                jar:jar
[verify]                 antrun:run (verify-outputs)
~~~

This is an **execution order diagram**, not a verbatim log copy. Empty phases may not appear in the log; Maven/plugin versions and auxiliary goals can change output details.

Expected artifacts:

~~~text
target/
├── generated-resources/
│   └── demo/
│       └── build-info.properties
├── classes/
│   ├── app.properties
│   ├── build-info.properties
│   └── demo/phase/App.class
├── test-classes/demo/phase/AppTest.class
└── phase-choice-lab-1.0.0.jar
~~~

**Two JUnit tests** PASS. AntRun at `verify` prints a line to the effect of:

~~~text
[echo] VERIFY: generated resource and JAR exist
~~~

This is an **AntRun log**, not Java `main` stdout. Once the build succeeds, run separately:

~~~bash
java -cp target/classes demo.phase.App
~~~

Exact program stdout:

~~~text
app=phase-lab
channel=generated
~~~

You can inspect the final JAR:

~~~bash
jar tf target/phase-choice-lab-1.0.0.jar
~~~

The entry list should include `app.properties`, `build-info.properties`, and `demo/phase/App.class`. The demo project's JAR is a normal JAR; JUnit and AntRun Plugin do not need to be bundled at runtime.

## 8. Intentionally Choosing the Wrong Phase: What Happens?

### 8.1. If generating the resource at `process-resources`

Suppose `generate-build-info` is moved from `generate-resources` to `process-resources` with no other changes. In Maven 3 with `jar` packaging, the default binding `resources:resources` normally runs **before** POM-added goals in the same phase.

The consequence can be:

1. Maven Resources Plugin scans `target/generated-resources/demo` before the file has been generated.
2. AntRun creates the file afterwards in the same phase.
3. The generated file exists in `target/generated-resources/demo` yet **was not copied** into `target/classes`.
4. The unit test reading `build-info.properties` fails.

Therefore, do not think "putting it in the same phase as Resources Plugin is enough." If a new step **produces inputs for** `resources:resources`, place it **in an earlier phase**, such as `generate-resources`.

There are techniques to control execution order within one phase, yet when a natural producer phase exists, using the **earlier phase** is clearer and less order-sensitive.

### 8.2. If generating the resource at `compile`

`compiler:compile` expects sources and classpath to be prepared. Resources Plugin normally processes main resources before compilation. Generating a resource at `compile` can be too late for getting the resource into `target/classes` before test/package, unless you manually add another copy step. **Choose `generate-resources` for resource creation, rather than relying on `compile` just because it runs in every Java build.**

### 8.3. If verifying the JAR at `validate`

At `validate`, no packaged artifact from the **current clean build** exists yet. Checking `target/phase-choice-lab-1.0.0.jar` will fail even though the project is healthy. Without `clean`, a stale JAR could cause a **false pass**.

Hence checks requiring the **final artifact** should run after packaging completes, typically `verify`. Conversely, checking configuration layout, JDK version, or required properties does not need to wait for the JAR; pick `validate` to fail fast.

### 8.4. If verifying the JAR at `package`

In Maven 3 with JAR packaging, `jar:jar` is bound by default at `package`. Custom goals declared in the same phase typically execute **after** default bindings per documented rules. Thus the check could work at `package`. However, when the business requirement is **"verify the artifact before accepting the build"**, `verify` expresses intent more clearly, avoids packaging-specific ordering assumptions, and integrates with checks after integration tests.

**Do not choose a phase merely because one particular log happened to show the file present.** Choose by contract: if you need the finished JAR, `verify` is the sensible verification point; if you need to prepare components before packaging, `prepare-package` is what makes sense.

## 9. Testing Direct Goals to See Missing Prerequisites

Even when executions are bound to the lifecycle, you can **directly invoke** a goal by execution ID when Maven supports the `goal@executionId` syntax.

### 9.1. Invoking only the resource-generation step

~~~bash
mvn -B -ntp clean antrun:run@generate-build-info
~~~

After this command, `target/generated-resources/demo/build-info.properties` is created. However, there was no request to run the default lifecycle through `process-resources`, so **do not assume** `target/classes/build-info.properties` exists. The project has also not compiled Java or built a JAR.

This command is useful for debugging file-generation logic, yet **does not replace** `mvn compile` or `mvn verify` when the goal is a full project build.

### 9.2. Invoking only the `verify` step after `clean`

~~~bash
mvn -B -ntp clean antrun:run@verify-outputs
~~~

This is an **intentional failure test**:

- `clean` deletes `target`.
- `antrun:run@verify-outputs` directly invokes the `verify-outputs` configuration.
- Maven **does not automatically run** `generate-resources`, `process-resources`, and `package` merely because this execution is bound at `verify`.
- Ant's `fail` task detects that the copied `build-info.properties` does not exist or the JAR has not been built.

The expected message includes:

~~~text
Copied build-info.properties is missing
BUILD FAILURE
~~~

If you run the check on a state that already has the resource yet lacks the JAR, the message can be `Expected JAR is missing`. The key takeaway is that **direct goals do not automatically guarantee phase prerequisites**.

### 9.3. Invoking `antrun:run` without an execution ID

~~~bash
mvn -B -ntp antrun:run
~~~

In the demo POM, `<target>` is placed only inside executions `generate-build-info` and `verify-outputs`. A CLI invocation without `@id` normally uses execution ID `default-cli` and plugin-level configuration, **not automatically picking the config of either execution above**. With AntRun 3.1.0, the goal can run with no useful target. Therefore, when testing a specific execution, select it with `goal@executionId` or run the appropriate lifecycle phase.

## 10. Can You Generate Java Code Instead of Resources?

Yes, but you must choose a **different phase** and usually add a step to **register the source root**.

If using a generator producing `.java` files from a schema, the standard location is `generate-sources`. Compiler Plugin does not automatically scan every directory under `target/generated-sources`; either the generator registers the source root itself, or you use Maven Build Helper Plugin.

Illustrative XML snippet (not part of the demo POM in Section 6):

~~~xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <id>add-generated-source-folder</id>
            <phase>generate-sources</phase>
            <goals>
                <goal>add-source</goal>
            </goals>
            <configuration>
                <sources>
                    <source>${project.build.directory}/generated-sources/custom</source>
                </sources>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This snippet only **registers** the source folder; it does not generate code. You still need a plugin/code generator that actually writes `.java` files into that path before `compile`. If the generator already registers the source root, this extra goal is unnecessary.

The differences:

| Output to Produce | Generation Phase | Consumer Step |
| --- | --- | --- |
| `*.java` for main code | `generate-sources` | Compiler at `compile`, once source root is registered |
| `*.java` only for tests | `generate-test-sources` | Test compiler at `test-compile` |
| `*.properties`, templates, or main resources | `generate-resources` | Resources Plugin at `process-resources` |
| Test data `*.json`, `*.properties` | `generate-test-resources` | Test Resources Plugin at `process-test-resources` |
| Bytecode enhancement on `.class` | `process-classes` | Packaging/testing after classes are modified |

Never place Java code generation in `verify` if that code must participate in the same build's compilation. By `verify` it is far too late.

## 11. Place Checks in `validate` or `verify`?

This is the best question to ask when adding a **quality gate**.

### 11.1. `validate` — fail fast when build output is not needed

Suitable conditions:

- Is the JDK running Maven within the allowed range?
- Is the minimum Maven version met?
- Are `groupId`, project properties, or required configurations valid?
- Can a dependency policy be checked via metadata/resolved graph without needing the final artifact?

Example Maven Enforcer Plugin snippet that can bind at `validate`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>check-java-version</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a **standalone illustrative configuration snippet**, not an independent POM. It requires the JDK running Maven to be Java 17 or higher. A non-compliant build can fail before compiling, saving time.

Distinguish the **JDK running Maven**, the **JDK selected by Toolchains**, and `maven.compiler.release`. If policy requires the toolchain to match as well, `requireJavaVersion` alone is not enough to prove the compiler actually used the right JDK.

### 11.2. `verify` — evaluating outputs and completed tests

Suitable scenarios:

- Checking the final JAR/WAR contains a required file.
- Checking integration test results and failing the build if any test failed.
- Verifying test/quality reports were generated.
- Checking artifact signatures, SBOMs, or output files were produced (depending on plugin).

A goal bound to `verify` can fail the build **before `install` or `deploy`**. However, if a check only needs POM metadata, waiting until `verify` wastes build time unnecessarily.

**Rule:** checks needing **data available at the start of the build** → consider `validate`. Checks needing **generated tests/reports/artifacts** → consider `verify`.

## 12. Choosing `prepare-package`, `package`, or `verify`

These three phases are frequently misplaced.

- **`prepare-package`**: used to prepare final inputs right before packaging, such as copying/generating components for a bundle. Do not assume the final JAR exists at the start of this phase in Maven 3.
- **`package`**: Maven packages the distribution matching packaging type, e.g., JAR/WAR. Different packagings/plugins have their own mappings and do not all necessarily invoke `jar:jar`.
- **`verify`**: inspects results, especially after artifact and integration-test phases.

For example, a requirement to "add a manifest metadata file into packaging inputs" should not wait for `verify`, because the JAR is already built by then. Conversely, "verify the JAR contains that exact metadata" should check **after** packaging, typically at `verify`.

In Maven 4, there are changes around `before:`/`after:` phases and what executes when users invoke intermediate phases. When moving POMs/automation between Maven 3 and Maven 4, check the execution plan rather than relying solely on phase names.

## 13. Integration Tests: Avoiding Skipping Cleanup and Evaluation

A Maven 3 integration-test sequence typically follows:

~~~text
pre-integration-test  → prepare server/container/test environment
integration-test      → execute integration tests
post-integration-test → clean up environment, collect results
verify                → evaluate results and decide build PASS/FAIL
~~~

With Maven Failsafe Plugin, goals `failsafe:integration-test` and `failsafe:verify` have different roles. Do not bind publishing goals or declare success right after `integration-test` when actual failure evaluation belongs in `verify`.

Especially in Maven 3, **do not treat `mvn integration-test` as a complete CI command** if the environment needs `post-integration-test` to clean up; containers can be left running. Usually pick `mvn verify`.

**Maven 4 difference:** newer lifecycle docs describe `before:`/`after:` phases and how Maven 4 includes cleanup steps after running a phase; do not apply the blanket warning "`integration-test` never cleans up" to all of Maven 4. Even so, choosing `verify` remains useful to ensure final result-evaluation/check goals run.

If integration tests need environments outside CI (staging, production), the Maven lifecycle does not replace separate permissions and deployment workflows; organize workflows in CI/CD instead of abusing Maven goals to make unsafe infrastructure changes.

## 14. Do Not Confuse `clean` and `site` with the Default Lifecycle

**`clean`** lives in the clean lifecycle. If a new step produces build files, write them under `target` and let Maven Clean Plugin handle them. Do not hook an arbitrary directory-deletion script into `validate` on every build; it easily breaks outputs and user workflows.

Example:

~~~bash
mvn clean verify
~~~

This runs `clean` then the default lifecycle. `mvn verify` **does not automatically run `clean`**. If you need data from an earlier build, consider incremental build/idempotence; if you need clean builds in CI, `clean verify` reduces interference from stale outputs.

**`site`** belongs to the site lifecycle, suited for reports and site documentation. A plugin appearing only under `<reporting>` normally participates in site work and **does not automatically run in the default lifecycle** on every `mvn verify`. If a report must act as a mandatory gate during `verify`, configure appropriate build plugins/goals rather than merely enabling reporting.

## 15. `<pluginManagement>` Does Not Automatically Create a New Step

Another trap: a project declares a plugin in the parent yet the goal never executes.

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

This snippet **only manages plugin version/configuration** for modules to use appropriately. It does not generate an execution at `generate-resources` or `verify` on its own.

To participate in the build, the plugin/goal must be used by a lifecycle mapping, an execution declared in `<build><plugins>`, or invoked directly. Project `<dependencies>` and `<dependencyManagement>` likewise do not bind Maven plugin goals to phases.

If you thought a step was running yet `mvn verify` shows no log for that goal, check the effective POM, `<plugins>` placement, active profiles, and execution ID.

## 16. Goal Default Phase: Do You Need to Write `<phase>`?

A Maven plugin goal can declare a **default lifecycle phase** in its descriptor. When a valid execution declares the goal without specifying `<phase>`, Maven can apply the published default phase. If the goal has no default phase and the execution omits `<phase>`, the execution may not run during normal lifecycle invocations.

Therefore:

~~~xml
<execution>
    <id>my-automation</id>
    <goals>
        <goal>run</goal>
    </goals>
</execution>
~~~

is not proof it will run at `verify`. For the AntRun plugin example, we specify **`<phase>generate-resources</phase>` or `<phase>verify</phase>` explicitly** to avoid guesswork.

Read goal docs, especially `Binds by default to lifecycle phase`, `Requires dependency resolution`, `threadSafe`, and output requirements. A default phase in the descriptor **does not automatically run a plugin in every project simply because the plugin exists**.

## 17. Multiple Goals in the Same Phase: What Order?

A phase can hold multiple goals. In Maven 3 with `jar` packaging, **default goals from packaging typically execute before goals added by the POM within the same phase**; multiple custom executions normally follow declaration order in the effective model. Parent POMs and profiles can alter this model.

For instance, if generating a resource in the **same `process-resources` phase** as `resources:resources`, there is a risk the resource is created after Maven already copied files. That is why you should use `generate-resources` for the producer.

For two checks in the same `verify` phase, you can place multiple executions with distinct IDs. However, if check B **depends on check A's output**, it is better to see whether a natural phase separation exists or use a plugin with explicit coordination; do not build critical contracts solely on unverified ordering.

Maven 4 introduces advanced execution ordering syntax/features; Maven 4 configurations should not be copied unconditionally into Maven 3. For projects used across multiple environments, pin the Maven version via Maven Wrapper and test the execution plan.

## 18. Multi-Module Projects: Which Phase Runs in Which Module?

A Reactor project has structure:

~~~text
company-app/
├── pom.xml
├── api/pom.xml
├── service/pom.xml
└── integration-tests/pom.xml
~~~

An execution configured in the parent and inherited across all modules can cause the same goal to run **multiple times**, which may be right or wrong depending on the goal.

Determine:

- Should the goal run **per module** or only once on the aggregator/root?
- Does the plugin goal have an aggregator flag or Reactor support?
- Is the module's packaging `pom`, `jar`, or `war`?
- Is the execution passed from parent to children? Does it need `<inherited>false</inherited>`?
- Do output files use `${project.build.directory}` (per-module) or a shared root path?
- When CI selects only `-pl :service`, does the goal have prerequisites from other modules? Does it need `-am` or an earlier build/install step?

For example, an AntRun execution checking `${project.build.finalName}.jar` inherited into a **`pom`-packaging module** will fail, because that module does not produce a regular JAR. Do not bind a JAR check to every module without considering packaging. Configure it only on modules building JARs, or use appropriate properties/plugin skip flags.

When multiple modules write to a shared path, parallel builds can cause race conditions. Prefer paths under `${project.build.directory}` in each module, check whether plugins are `threadSafe`, and avoid scripts writing shared files without synchronization.

## 19. Profiles and CI: Is the New Automation Step Actually Active?

An execution can be declared inside a profile:

~~~xml
<profiles>
    <profile>
        <id>strict-checks</id>
        <build>
            <plugins>
                <!-- Appropriate check plugin and execution here -->
            </plugins>
        </build>
    </profile>
</profiles>
~~~

This is only a **structural snippet**, not a complete POM with specific plugins. If the `strict-checks` profile is inactive, the execution inside **does not contribute to the effective build model**.

Diagnostics:

~~~bash
mvn -B -ntp -Pstrict-checks help:active-profiles
mvn -B -ntp -Pstrict-checks help:effective-pom -Doutput=effective-strict.xml
mvn -B -ntp -Pstrict-checks verify
~~~

All three commands must use the **same flags/profiles/settings/JDK** as the build you are reproducing. Running `help:active-profiles` and then forgetting `-Pstrict-checks` on `verify` does not make Maven "remember" the profile.

When running CI, log non-sensitive info such as Maven version, commit/build ID, execution ID, phase, and gate outcome. Do not put passwords, tokens, or internal server details into logs unnecessarily.

## 20. How to Verify Maven Actually Ran the New Step

Do not conclude "configured correctly" merely because the POM contains the plugin.

### 20.1. Inspect the effective POM

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

Locate:

- Plugin `maven-antrun-plugin` and version.
- Execution IDs `generate-build-info` and `verify-outputs`.
- `<phase>generate-resources</phase>` and `<phase>verify</phase>`.
- `run` goals and `<target>` configurations.
- Any profiles, parents, or overrides that could alter configuration.

With a supporting Help Plugin:

~~~bash
mvn -B -ntp help:effective-pom -Dverbose=true -Doutput=effective-verbose.xml
~~~

Verbose mode can add comments tracing configuration origin. **Effective POM shows the effective model; it does not prove the execution ran**; execution proof must come from logs and outputs.

### 20.2. Read execution IDs in the log

Command:

~~~bash
mvn -B -ntp clean verify
~~~

Relevant log lines typically resemble:

~~~text
... antrun:3.1.0:run (generate-build-info) ...
... resources:3.3.1:resources (default-resources) ...
... compiler:3.13.0:compile (default-compile) ...
... surefire:3.2.5:test (default-test) ...
... jar:3.4.2:jar (default-jar) ...
... antrun:3.1.0:run (verify-outputs) ...
[echo] VERIFY: generated resource and JAR exist
~~~

This is an **illustrative excerpt**, not an actual log from a specific machine run. What to observe is the **order of execution IDs**, not memorizing exact dashes or version formatting in the log.

### 20.3. Verify files/reports instead of only reading `BUILD SUCCESS`

In the demo, check all of:

- `target/generated-resources/demo/build-info.properties` exists.
- `target/classes/build-info.properties` exists.
- Unit test `readsGeneratedResource` PASSES.
- JAR contains `build-info.properties`.
- AntRun at `verify` prints its message when both conditions hold.

Each piece of evidence checks a **different layer**: generator output, resource copy, test classpath, packaging, and final gate. If `BUILD SUCCESS` appears yet a file is wrong, the goal may have been skipped, the execution inactive, or tests did not cover that case.

### 20.4. Describe the goal

~~~bash
mvn -B -ntp help:describe -Dplugin=org.apache.maven.plugins:maven-antrun-plugin -Dgoal=run -Ddetail
~~~

Helps inspect goal parameters/metadata. Do not assume every XML parameter is supported via `-D<sameName>`; check user property names from plugin docs.

## 21. Quality Checklist for a New Automation Step

| Criterion | Question Before Merging |
| --- | --- |
| Right timing | Does the execution run after its inputs exist and before consumers? |
| Scope | Does it run per module, per Reactor, or only on CI/release? |
| Reproducibility | Does `mvn clean verify` produce contract-identical output? |
| Idempotence | Does re-running the same phase corrupt files or duplicate API calls? |
| Cleanup | Are outputs under `target` and handled by Maven clean? |
| Ordering | Is there fragile dependence on multiple goals in the same phase? |
| Versioning | Are plugin versions and Maven/JDK appropriately pinned? |
| Policy | Does a failing goal actually make the Maven build FAIL when conditions fail? |
| Tests | Are there tests or checks proving the output is useful? |
| Security | Does it avoid logging tokens, secrets, sensitive paths, or calling untrusted sources? |
| Cost | Could it fail faster in `validate` instead of waiting until `verify`? |
| Portability | Does it work on Windows/Linux, CI, and local when needed? |
| Side effects | If the goal publishes/sends email/mutates infra, is it gated to a proper release workflow? |
| Observability | Do logs clearly record execution ID, outcome, and failure reason? |

A good automation step must have a **clear purpose and completion criteria**. For instance, if you only need to check file existence, Ant `available`/`fail` suits a demo; if you need to verify JAR structure, signatures, or SBOMs, use a plugin/check that actually inspects those contents—do not rename an execution `"security-gate"` and call it secure.

## 22. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Choosing `verify` for a generator needed by compiler | Generator runs too late | Bind at `generate-sources` or `generate-resources` as appropriate |
| Choosing `validate` for checking a JAR | JAR has not been built from the current build yet | Bind check after packaging, usually `verify` |
| Generating resources in `process-resources` expecting Maven to copy them | Default Resources Plugin may run before the generator | Generate in `generate-resources` |
| Binding a check early when it needs test reports | Reports do not exist yet | Wait for a phase after tests/analysis finish |
| Putting upload in `package` | Every `package` build may publish accidentally | Use a release workflow / authorized `deploy` |
| Placing a new step in `install` just because "it comes after `package`" | `mvn verify` will not run it; quality gate is bypassed | If verification must happen before publishing, use `verify` |
| Putting plugin only in `<pluginManagement>` | Does not create an execution by itself | Declare actual plugin/execution where applied |
| Omitting `<phase>` and guessing goal runs at `verify` | Goal may have no `defaultPhase` | Read descriptor and set explicit phase |
| Using direct `plugin:goal` to prove lifecycle works | Can skip prerequisites | Run target phase from clean and verify outputs |
| Forgetting to register generated Java source root | Compiler does not see the new source directory | Use a supporting generator or Build Helper Plugin |
| Checking `target` without `clean` | Stale artifacts mask errors | Run clean build and check timestamps/contents |
| Inheriting a JAR-checking execution into a `pom` module | Module produces no JAR | Limit scope/module/packaging |
| Running only `integration-test` in Maven 3 | Can skip environment cleanup and `verify` gate | Use `verify` when the full sequence is needed |
| Not reading execution logs | Goal may never have run | Compare effective POM, logs, and artifacts |
| Using JDK 17 with outdated plugins | Old plugins may not support `--release`/JUnit 5 | Pin compatible plugin versions and run real tests |

## 23. Practical Phase-Selection Scenarios

### 23.1. Generating an OpenAPI client before compiling

- **Inputs:** OpenAPI specification.
- **Outputs:** Java client classes.
- **Consumer:** Compiler Plugin.
- **Sensible phase:** `generate-sources`.
- **Extra checks:** generated source root, speed/reproducibility, generator version, and output under `target`.

If the generator creates files yet the compiler lacks that source root, the build will not compile the generated code. Do not hack around it by moving the generator late into `compile` and ignoring the root cause.

### 23.2. Creating version metadata for the app to read at runtime

- **Inputs:** project version/build properties.
- **Outputs:** `build-info.properties` or similar text file.
- **Consumer:** Resources Plugin and runtime classpath.
- **Sensible phase:** `generate-resources`, or use resource filtering in `process-resources` if only substituting values in an existing file.
- **Extra checks:** generated file is present in the JAR; do not embed credentials or internal CI secrets into artifacts.

### 23.3. Checking JDK/dependency rules

- **Inputs:** POM/JDK properties and sometimes the dependency graph.
- **Outputs:** PASS/FAIL with clear reason.
- **Sensible phase:** `validate` with a plugin like Maven Enforcer, if the rule can be checked early.
- **Extra checks:** no side effects; rule works in both Reactor and CI.

### 23.4. Scanning an artifact after packaging

- **Inputs:** produced JAR/WAR/SBOM or reports from earlier steps.
- **Outputs:** report/gate; build fails on policy violation.
- **Sensible phase:** `verify`, with an appropriate goal.
- **Extra checks:** scanner actually inspects the final artifact; if the scanner only scans source code, an earlier phase may fit.

### 23.5. Running tests using a temporary database

- **Inputs:** packaged app, prepared database/container.
- **Outputs:** integration-test report.
- **Sensible phase:** prepare before integration-test, run at `integration-test`, clean up after, evaluate at `verify`.
- **Extra checks:** timeouts, ports, network permissions, cleanup on failure, and Maven 3/4 semantics.

### 23.6. Pushing an artifact to a remote repository

- **Inputs:** artifact that has passed quality gates.
- **Outputs:** published artifact.
- **Sensible phase:** `deploy` or an explicit CI release stage.
- **Extra checks:** release permissions, `distributionManagement`, server credentials, provenance, and rollback. Do not bind publishing to `package` if local builds would execute it too.

## 24. Exercises with Answers

1. **Need to generate a Java class imported directly by code in `src/main/java`. Which phase?**  
   **Answer:** `generate-sources`, while ensuring the compiler sees the source root containing the generated class.

2. **Need to generate `build-info.properties` for Maven Resources Plugin to copy into the JAR. Which phase?**  
   **Answer:** `generate-resources`; then configure the resource directory properly so `process-resources` copies it.

3. **Need to verify the packaged JAR. Choose `validate` or `verify`?**  
   **Answer:** `verify` is usually appropriate because packaging is complete; `validate` is too early.

4. **Need to fail immediately when a build uses the wrong JDK. Which phase?**  
   **Answer:** `validate` with a suitable checking goal like Enforcer; no need to wait for `compile`.

5. **Why did `mvn clean antrun:run@verify-outputs` intentionally fail in the demo?**  
   **Answer:** It invoked the goal directly after `clean`, without generating/copying resources or building the JAR through the lifecycle.

6. **Does `goal@executionId` automatically run phases prior to that execution?**  
   **Answer:** Not by default. It selects the execution configuration to invoke the goal directly; also check for special/forked lifecycle behavior of the goal.

7. **Does `<pluginManagement>` automatically run a new goal in `verify`?**  
   **Answer:** No. An applied plugin/execution or matching lifecycle mapping is required.

8. **If a generator writes a file in `process-resources` after the default Resources Plugin, what happens?**  
   **Answer:** The newly generated file may fail to be copied into `target/classes` during that build.

9. **Wanting to copy/filter existing resources from `src/main/resources`, do you have to write a generator in `generate-resources`?**  
   **Answer:** No. Maven Resources Plugin at `process-resources` already exists for copying/filtering.

10. **If a new step only needs compiled test code, should it go in `generate-test-sources`?**  
    **Answer:** No, that is too early. Pick a point after `test-compile` or an appropriate test/report goal based on actual outputs.

11. **A security-check goal is only bound at `install`. Does `mvn verify` run it?**  
    **Answer:** No. If the gate must run before release, bind it at an appropriate phase no later than `verify`.

12. **In a multi-module build, why can a JAR check fail on the `pom`-packaging parent?**  
    **Answer:** That parent does not build a JAR like a `jar` module; the execution was inherited or applied to the wrong scope.

13. **Does `mvn clean package` automatically run the custom check at `verify` in the demo?**  
    **Answer:** No. `verify` comes after `package`.

14. **To know whether a custom execution was actually invoked, what do you check?**  
    **Answer:** Build log/execution IDs and output/reports; the effective POM only confirms configuration.

15. **Why shouldn't `integration-test` be the final CI phase in Maven 3 when container setup/cleanup exists?**  
    **Answer:** It can skip `post-integration-test` and the `verify` gate, leaving resources behind or results unverified.

16. **Can Maven 4 change some assumptions about Maven 3 intermediate phases?**  
    **Answer:** Yes. Read lifecycle docs for the corresponding version, inspect the execution plan, and test with the actual Maven version.

17. **What syntax specifies a Maven `plugin:goal` with an explicit version?**  
    **Answer:** `groupId:artifactId:version:goal`, e.g., `org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile`.

18. **Does a file created by a generator under `target` automatically become a Java resource?**  
    **Answer:** No. There must be a matching resource definition/copy so the file enters `target/classes`/the artifact.

19. **If a second goal depends on the output of a first goal, what should you do?**  
    **Answer:** Choose appropriate phases guaranteeing order, verify the goal execution plan, and avoid relying on stale files/caches.

20. **What is the most important outcome of the phase-selection process?**  
    **Answer:** An execution with clear prerequisites and outputs, running in the right before–after order in a clean build, verified by tests/logs/artifacts.

## 25. Checklist Before Merging a New Automation Step

- [ ] I have accurately described the inputs and outputs of the new step.
- [ ] I know which plugin/goal produces the inputs and which goal consumes the outputs.
- [ ] I chose a phase **neither too early nor too late**.
- [ ] For generated sources, the source root is registered properly.
- [ ] For generated resources, `<resources>` is configured and copy order is verified.
- [ ] If the check needs the JAR/WAR, it is placed after packaging.
- [ ] If the check can fail from POM/JDK metadata, `validate` was considered.
- [ ] If integration tests are involved, setup, cleanup, and `verify` are ensured.
- [ ] Default lifecycle, clean lifecycle, and site lifecycle are kept distinct.
- [ ] `<executions>`, execution ID, phase, and goals are explicitly configured.
- [ ] Checked goal `defaultPhase` and forked lifecycle behavior if applicable.
- [ ] The plugin is actually applied, not merely placed in `<pluginManagement>`.
- [ ] Maven/JDK/plugin versions are pinned appropriately for CI.
- [ ] Profiles, parent inheritance, and multi-module scope have been verified.
- [ ] Ran `mvn clean verify` and inspected real reports/outputs.
- [ ] Checked `mvn -version` and differences between Maven 3 and Maven 4.
- [ ] Script does not depend on stale files or paths existing only on a personal laptop.
- [ ] Every generated file has a defined location and controlled cleanup mechanism.
- [ ] Goal does not accidentally publish/overwrite external data during local builds.
- [ ] Logs/test artifacts contain no tokens, passwords, or secrets.

## Official Reference Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phase definitions, purpose of each phase, execution order, packaging bindings, and Maven 3/Maven 4 differences.
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): `<executions>`, goal, phase, `defaultPhase`, inheritance, and direct invocation.
- [Apache Maven — Guide to Configuring Default Mojo Executions](https://maven.apache.org/guides/mini/guide-default-execution-ids.html): `default-cli`, `default-compile`, and how configuration applies.
- [Apache Maven — Maven AntRun Plugin 3.1.0](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/): `antrun:run`, Ant targets, and examples.
- [Apache Maven — Resources Plugin](https://maven.apache.org/plugins/maven-resources-plugin/): `resources:resources` and `resources:testResources`.
- [Apache Maven — Specifying Resource Directories](https://maven.apache.org/components/plugins/maven-resources-plugin-4.x/examples/resource-directory.html): adding multiple resource directories to a build.
- [Apache Maven — Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/): integration-test goals and the `verify` step.
- [Apache Maven — Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/): policy for catching environment/dependency issues early.
- [Apache Maven — Maven Help Plugin](https://maven.apache.org/plugins/maven-help-plugin/): `help:effective-pom`, `help:active-profiles`, `help:describe` for execution diagnostics.

**Remember:** A phase is chosen properly when **the new step receives complete inputs, produces outputs on time for downstream steps, and is verified in a clean build**. `generate-sources` is for code before the compiler; `generate-resources` is for data before Resources Plugin; `validate` is for early checks; `verify` is for verification after tests/packaging. Describe prerequisites and outputs before binding a goal, then confirm with logs, tests, and actual artifacts.
