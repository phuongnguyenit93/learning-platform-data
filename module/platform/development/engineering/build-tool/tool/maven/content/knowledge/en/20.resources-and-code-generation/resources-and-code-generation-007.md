# Binding Code Generation Tools to `generate-sources` or `generate-test-sources` in Maven

## 1. Why bind a code generator into the lifecycle?

Some Java projects do not hand-write all source code. The remaining code is generated from a structured specification: OpenAPI specifications, protobuf schemas, XSDs, databases, DSLs, or a domain model. Projects may also generate helper classes **solely for testing**.

The problem is not merely "can `.java` files be created." For a clean build to succeed, Maven must ensure:

1. **The code generator runs before the Java compiler** that consumes its output.
2. **`.java` files are created in a deterministic directory**, typically under `target`, without polluting human-maintained sources.
3. **The compiler knows the source root containing newly generated files.** Simply creating files is insufficient if that directory lies outside the source roots Maven recognizes.
4. **Main code and test code remain separated**; test helper classes must not be packaged into the application JAR.
5. Standard commands such as `mvn clean test`, `mvn clean package`, or `mvn clean verify` reproduce the entire output without running manual scripts beforehand.

Maven provides two best-suited phases to begin with:

- **`generate-sources`**: generates code intended for the **main source set** and compiled into `target/classes`.
- **`generate-test-sources`**: generates code needed only for the **test source set** and compiled into `target/test-classes`.

These two phases are **checkpoints** in the default lifecycle; they **do not generate any code by themselves**. A specific plugin goal must be bound to the phase with a valid configuration.

## 2. Placing the two phases in the right sequence

Part of the default lifecycle in Maven 3.x:

~~~text
validate
   |
generate-sources          generate main Java sources
   |
process-sources
   |
generate-resources
   |
process-resources         copy/filter main resources
   |
compile                   compile main Java sources
   |
process-classes
   |
generate-test-sources     generate test-only Java sources
   |
process-test-sources
   |
generate-test-resources
   |
process-test-resources
   |
test-compile              compile test Java sources
   |
process-test-classes
   |
test                      run unit tests
   |
package                   build JAR/WAR...
   |
verify                    run bound verification checks
~~~

Maven has intermediate phases not shown in this diagram. Key points:

- `generate-sources` runs **before** `compile`.
- `generate-test-sources` runs **after** main `compile` yet **before** `test-compile`.
- `test` runs after both main and test sources are compiled.
- `package` and `verify` are too late if the generated code must be compiled during **the same build**.

An easy-to-remember flow:

~~~text
input-schema.yaml
       |
       v
generator bound at generate-sources
       |
       v
target/generated-sources/.../Client.java
       |
       v
main compiler (compile)
       |
       v
target/classes/.../Client.class
       |
       v
JAR artifact
~~~

If the generator serves tests, replace `generate-sources` with `generate-test-sources`, `compile` with `test-compile`, and the class output directory with `target/test-classes`.

## 3. When to choose `generate-sources` vs. `generate-test-sources`

| Question | `generate-sources` | `generate-test-sources` |
| --- | --- | --- |
| Purpose | Generate application/library Java code | Generate Java code for testing |
| Who uses it? | `src/main/java`, main classes, and possibly tests | `src/test/java` and the test runner |
| Next compile phase | `compile` | `test-compile` |
| Typical source root | `target/generated-sources/<generator>` | `target/generated-test-sources/<generator>` |
| Typical class output | `target/classes` | `target/test-classes` |
| Packaged into default project JAR? | Main classes are packaged normally | No; test classes do not enter a standard main JAR |
| Runs during `mvn compile`? | Yes, if the execution is bound and active | Not yet, because test generation phase has not run |
| Runs during `mvn test`? | Yes | Yes |
| Examples | OpenAPI clients, generated DTOs, protobuf main models | Test fixtures, mock schema bindings, generated test cases |

**Do not use `generate-test-sources` to generate a class imported by `src/main/java`.** During `compile`, that file has not been generated or compiled yet; the Java compiler will report `package ... does not exist` or `cannot find symbol`.

**Do not use `generate-sources` for code used solely in unit tests unless necessary.** Sources registered as main sources can produce classes inside the release artifact, expanding the API/footprint and potentially pulling test dependencies into main code.

## 4. Distinguishing generator, source root, and compiler

These are three distinct responsibilities:

| Component | Job | What it does not guarantee automatically |
| --- | --- | --- |
| **Code generator** | Creates `*.java` files | That the compiler will find the directory containing the files |
| **Source-root registration** | Adds the generator directory to the Maven project's source roots | That files were already generated or contain valid Java |
| **Maven Compiler Plugin** | Compiles the Java sources it receives | Automatically running an unbound external generator |

The Maven Compiler Plugin typically compiles `src/main/java` and any registered additional source roots. Directories under `target/generated-sources` **should not be assumed to be scanned automatically by the Compiler Plugin in every configuration**.

There are two options:

1. **The generator registers its own source root** after generating code. Many modern plugins provide this capability.
2. **Use the Maven Build Helper Plugin** to register the directory after or alongside the generator:
   - `build-helper:add-source` for main Java.
   - `build-helper:add-test-source` for test Java.

Use Build Helper **only when the generator does not handle this itself or the project needs explicit registration**. Duplicate source-root registration rarely helps and can complicate diagnostics.

## 5. Syntax for binding a goal to a phase

An execution in `pom.xml` specifies "which goal to run, when, and with what configuration."

~~~xml
<plugin>
    <groupId>com.example.build</groupId>
    <artifactId>my-codegen-maven-plugin</artifactId>
    <version>1.0.0</version>
    <executions>
        <execution>
            <id>generate-main-model</id>
            <phase>generate-sources</phase>
            <goals>
                <goal>generate</goal>
            </goals>
            <configuration>
                <!-- Actual parameters depend on the plugin used -->
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

**This is an illustrative structural snippet, not a real plugin guaranteed to exist on Maven Central.** To use it, substitute the exact coordinates, goal, and parameters from your code-generation plugin's documentation.

Four key elements:

- `<id>generate-main-model</id>`: execution name, helping identify it in logs.
- `<phase>generate-sources</phase>`: binds the execution to a phase.
- `<goals><goal>generate</goal></goals>`: selects a plugin goal.
- `<configuration>`: schema path, output directory, language, templates, or generator options.

Do not place `<phase>generate-sources</phase>` directly under `<plugin>`; an execution's phase is declared **inside `<execution>`**.

One plugin can have two executions:

~~~xml
<executions>
    <execution>
        <id>generate-main</id>
        <phase>generate-sources</phase>
        <goals><goal>generate</goal></goals>
    </execution>
    <execution>
        <id>generate-test</id>
        <phase>generate-test-sources</phase>
        <goals><goal>generate</goal></goals>
    </execution>
</executions>
~~~

Here both goals and IDs are illustrative. **Do not assume every plugin supports both outputs or shares identical configuration across both phases.** Check the goal documentation to be certain.

## 6. Complete Java 17 lab: generating two classes in two source sets

To avoid depending on an OpenAPI server or external schemas, this lab uses the **Maven AntRun Plugin** to generate two one-line Java files with Ant `echo`. This acts as a *minimal code generator* to observe the lifecycle; production projects can replace AntRun with OpenAPI Generator, JAXB/XJC, a protobuf compiler, or an internal tool.

We will create:

- **Generated main class** `demo.generated.GeneratedGreeting` during `generate-sources`.
- **Generated test helper** `demo.generatedtest.ExpectedMessage` during `generate-test-sources`.
- **Hand-written main code** `demo.app.App` importing the generated main class.
- **Hand-written unit test** `demo.app.AppTest` importing the generated test class.
- **Build Helper Plugin** registering the corresponding source roots so the compiler sees both.

### 6.1. Project structure

Create only the hand-written files:

~~~text
maven-codegen-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── demo/app/App.java
    └── test/
        └── java/
            └── demo/app/AppTest.java
~~~

**Do not manually create** `GeneratedGreeting.java` or `ExpectedMessage.java`. Maven generates them inside `target` when executing the lifecycle.

After building, part of the expected output layout:

~~~text
target/
├── generated-sources/
│   └── tutorial/
│       └── demo/generated/GeneratedGreeting.java
├── generated-test-sources/
│   └── tutorial/
│       └── demo/generatedtest/ExpectedMessage.java
├── classes/
│   ├── demo/app/App.class
│   └── demo/generated/GeneratedGreeting.class
├── test-classes/
│   ├── demo/app/AppTest.class
│   └── demo/generatedtest/ExpectedMessage.class
└── maven-codegen-lab-1.0.0.jar
~~~

Point to prove: **the generated test helper resides in `target/test-classes`, not in the main JAR**.

### 6.2. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.codegen</groupId>
    <artifactId>maven-codegen-lab</artifactId>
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
                        <id>generate-main-java</id>
                        <phase>generate-sources</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}/generated-sources/tutorial/demo/generated"/>
                                <echo
                                    file="${project.build.directory}/generated-sources/tutorial/demo/generated/GeneratedGreeting.java"
                                    encoding="UTF-8"
                                    message='package demo.generated; public final class GeneratedGreeting { private GeneratedGreeting() {} public static String text() { return "generated-main"; } }'/>
                            </target>
                        </configuration>
                    </execution>

                    <execution>
                        <id>generate-test-java</id>
                        <phase>generate-test-sources</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}/generated-test-sources/tutorial/demo/generatedtest"/>
                                <echo
                                    file="${project.build.directory}/generated-test-sources/tutorial/demo/generatedtest/ExpectedMessage.java"
                                    encoding="UTF-8"
                                    message='package demo.generatedtest; public final class ExpectedMessage { private ExpectedMessage() {} public static String value() { return "Hello generated-main"; } }'/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>build-helper-maven-plugin</artifactId>
                <version>3.6.0</version>
                <executions>
                    <execution>
                        <id>register-generated-main-source</id>
                        <phase>generate-sources</phase>
                        <goals>
                            <goal>add-source</goal>
                        </goals>
                        <configuration>
                            <sources>
                                <source>${project.build.directory}/generated-sources/tutorial</source>
                            </sources>
                        </configuration>
                    </execution>

                    <execution>
                        <id>register-generated-test-source</id>
                        <phase>generate-test-sources</phase>
                        <goals>
                            <goal>add-test-source</goal>
                        </goals>
                        <configuration>
                            <sources>
                                <source>${project.build.directory}/generated-test-sources/tutorial</source>
                            </sources>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Detailed configuration explanation:**

1. **AntRun has two executions of the same `run` goal**, each bound to a different phase. Neither runs immediately when Maven parses the POM; they run when the lifecycle reaches their respective phases.
2. Ant `mkdir` creates the package directory, and `echo` writes the Java file contents. The XML attribute `message='...'` uses single quotes so the Java code can contain double quotes `"generated-main"` without breaking XML syntax.
3. The generated main Java file goes into `target/generated-sources/tutorial`. Build Helper `add-source` registers this **source root directory** so the compiler can scan package `demo/generated`.
4. The generated test Java file goes into `target/generated-test-sources/tutorial`. Build Helper `add-test-source` registers it as a **test source root**, not a main source root.
5. **Build Helper does not generate files**: it only registers roots. If AntRun fails to execute, the path may be registered without the needed Java source.
6. AntRun is declared before Build Helper inside `<plugins>`. In Maven 3, executions in the same phase from a POM normally run in declaration order; here, the generator runs before root registration. Even though the compiler consumes source roots in a later phase, clear ordering makes logs easier to read.
7. The Maven Compiler Plugin version is pinned and uses `maven.compiler.release=17`. Java 17+ must be present in the build environment.
8. JUnit Jupiter is used only for tests, hence `test` scope. Surefire runs tests when the lifecycle reaches `test`.
9. If you replace AntRun with a dedicated code generator that **automatically registers generated source roots**, Build Helper is no longer strictly necessary. Read the plugin documentation before duplicating configuration.

The plugin versions above are stable example versions for practice and **do not imply they are the latest**.

### 6.3. `src/main/java/demo/app/App.java`

~~~java
package demo.app;

import demo.generated.GeneratedGreeting;

public final class App {
    private App() {
    }

    public static String message() {
        return "Hello " + GeneratedGreeting.text();
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

This is a **hand-written** class. It imports `GeneratedGreeting`, which does not exist before the build. Therefore, the project **depends on the generator running before `compile`**.

If the generator ran only at `generate-test-sources`, `App.java` could not compile during `compile`. This clearly illustrates **why main sources must use `generate-sources`**.

### 6.4. `src/test/java/demo/app/AppTest.java`

~~~java
package demo.app;

import static org.junit.jupiter.api.Assertions.assertEquals;

import demo.generatedtest.ExpectedMessage;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void mainCodeUsesGeneratedClass() {
        assertEquals("Hello generated-main", App.message());
    }

    @Test
    void testCodeUsesGeneratedTestHelper() {
        assertEquals(ExpectedMessage.value(), App.message());
    }
}
~~~

The first test confirms the application can use the generated main class. The second confirms `ExpectedMessage` in generated **test** sources was created by Maven and seen by the test compiler.

Key point: `ExpectedMessage` is **not** imported in `App.java`; only code in `src/test/java` uses it.

## 7. Running a build from a clean state

From the directory containing `pom.xml`, requiring JDK 17+ and Maven with access to download dependencies/plugins from valid repositories:

~~~bash
mvn -version
mvn -B -ntp clean test
~~~

With the project above, Maven executes phases in order:

~~~text
clean
generate-sources
  ├─ antrun:run (generate-main-java)
  └─ build-helper:add-source (register-generated-main-source)
compile
  └─ compiler:compile
generate-test-sources
  ├─ antrun:run (generate-test-java)
  └─ build-helper:add-test-source (register-generated-test-source)
test-compile
  └─ compiler:testCompile
test
  └─ surefire:test
~~~

This description **highlights only key steps**; Maven also passes through empty phases and goals like `resources:resources` and `resources:testResources`. Actual output includes plugin versions, execution IDs, and additional logs.

If all files are right, JUnit reports roughly:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is an abbreviated excerpt of the test report. A Maven build prints additional details about timing, paths, test classes, and plugin goals.

**Why is `mvn clean test` a meaningful test?** If the generator is unbound or source roots are unregistered, this project fails compilation/tests from a clean `target`; no stale generated files remain to mask the error.

## 8. Running the application and inspecting the artifact

To create the JAR:

~~~bash
mvn -B -ntp clean package
~~~

After this command, the standard main JAR is:

~~~text
target/maven-codegen-lab-1.0.0.jar
~~~

Run the application from compiled classes:

~~~bash
java -cp target/classes demo.app.App
~~~

**Exact stdout:**

~~~text
Hello generated-main
~~~

No extra runtime JAR is needed for the main class because `App` and `GeneratedGreeting` use only the Java standard library. `JUnit` and the Maven plugins do **not** need to be on the runtime classpath to run `App`.

Inspect the JAR:

~~~bash
jar tf target/maven-codegen-lab-1.0.0.jar
~~~

In the entry list, you should see the main classes:

~~~text
demo/app/App.class
demo/generated/GeneratedGreeting.class
~~~

Yet **not** see:

~~~text
demo/app/AppTest.class
demo/generatedtest/ExpectedMessage.class
~~~

The two test classes reside in `target/test-classes`, not in the default main JAR. If you intentionally use the Maven Test JAR Plugin or custom packaging, a separate test artifact can include them; that differs from the main JAR in this example.

### 8.1. Checking with `javap`

After building:

~~~bash
javap -classpath target/classes demo.generated.GeneratedGreeting
javap -classpath target/test-classes demo.generatedtest.ExpectedMessage
~~~

The JDK's `javap` tool verifies that classes were compiled into the right locations. If you try:

~~~bash
javap -classpath target/classes demo.generatedtest.ExpectedMessage
~~~

it normally will not find the test class, because that class exists only in `target/test-classes`. That is the **expected** result, not a generator error.

## 9. Three non-equivalent Maven commands

| Command | Main generator | Test generator | Main compile | Test compile/run |
| --- | :---: | :---: | :---: | :---: |
| `mvn clean generate-sources` | Yes | No | No | No |
| `mvn clean compile` | Yes | No | Yes | No |
| `mvn clean test` | Yes | Yes | Yes | Yes |
| `mvn clean package` | Yes | Yes | Yes | Yes, then packages |
| `mvn clean verify` | Yes | Yes | Yes | Yes, plus bound verify goals |

This table applies to the **example POM** and standard lifecycle bindings. Note: `mvn clean generate-test-sources` also passes through `compile` before reaching `generate-test-sources`; there is no "run the test generator while skipping main compilation" when invoking phases in the normal lifecycle.

### 9.1. Calling only the compiler goal directly

~~~bash
mvn -B -ntp clean compiler:compile
~~~

The compiler goal is invoked directly, which does not run the `generate-sources` phase. From a clean state, `App.java` imports `demo.generated.GeneratedGreeting`, so the compiler can report:

~~~text
package demo.generated does not exist
cannot find symbol
~~~

This is an **expected error when skipping the generator**, not a Maven or Java 17 bug. The standard way to build is invoking the phase:

~~~bash
mvn -B -ntp clean compile
~~~

Maven then executes the generator, Build Helper, and compiler according to the lifecycle.

Some plugin goals declare metadata to fork a lifecycle or perform their own preparation; thus we do not claim *no* direct goal ever triggers anything else. However, for the Compiler Plugin example, do not treat `compiler:compile` as an alias for the `compile` phase.

### 9.2. Calling only `generate-test-sources`

~~~bash
mvn -B -ntp clean generate-test-sources
~~~

This command runs phases up to `generate-test-sources`, including earlier main compilation. The generated test source is created and registered, yet `test-compile` **has not run**; therefore, do not expect `ExpectedMessage.class` to exist in `target/test-classes` yet.

To compile tests:

~~~bash
mvn -B -ntp test-compile
~~~

To run tests:

~~~bash
mvn -B -ntp test
~~~

To verify from scratch, use `mvn -B -ntp clean test` or `clean verify` depending on your objective.

## 10. Role of the Build Helper Plugin

The Maven Build Helper Plugin has many goals. Two key goals for this topic are:

**`build-helper:add-source`**

~~~xml
<execution>
    <id>add-main-generated-root</id>
    <phase>generate-sources</phase>
    <goals>
        <goal>add-source</goal>
    </goals>
    <configuration>
        <sources>
            <source>${project.build.directory}/generated-sources/tutorial</source>
        </sources>
    </configuration>
</execution>
~~~

**`build-helper:add-test-source`**

~~~xml
<execution>
    <id>add-test-generated-root</id>
    <phase>generate-test-sources</phase>
    <goals>
        <goal>add-test-source</goal>
    </goals>
    <configuration>
        <sources>
            <source>${project.build.directory}/generated-test-sources/tutorial</source>
        </sources>
    </configuration>
</execution>
~~~

These two snippets are **execution fragments** of `org.codehaus.mojo:build-helper-maven-plugin`, not standalone POMs.

The paths must point to the **root directory of the package hierarchy**, not to the `.java` file itself. For `package demo.generated;`, the source root is:

~~~text
target/generated-sources/tutorial
~~~

and the file is:

~~~text
target/generated-sources/tutorial/demo/generated/GeneratedGreeting.java
~~~

If you set the source root to `target/generated-sources/tutorial/demo/generated`, the package-relative path violates Java source layout conventions, causing unpredictable handling by IDEs or the compiler.

**Note:** Build Helper goals only append source roots to the Maven project model for that build session. They do not create sources, compile Java, or turn a generated main source into a test source merely because its filename contains "test".

## 11. Generators that register sources themselves: when to omit Build Helper

Real-world code-generation Maven plugins often offer parameters like:

- `outputDirectory` — where files are written.
- `sourceRoot` or `generatedSourcesDirectory` — directory holding generated Java code.
- Flags such as `addCompileSourceRoot`, `addTestCompileSourceRoot`, or similar, **depending on the plugin**.
- `skip`/`skipIfSpecIsUnchanged` to reduce codegen overhead in certain cases.
- Schema path, namespace/package name, `generatorName`, or templates.

**Do not assume all plugins share the same parameter names.** Check the documentation and plugin descriptor of the exact goal and version:

~~~bash
mvn -B -ntp help:describe -Dplugin=org.codehaus.mojo:build-helper-maven-plugin -Dgoal=add-source -Ddetail
~~~

You can use:

~~~bash
mvn -B -ntp help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
~~~

to inspect the Compiler Plugin's parameters.

If a plugin adds the source root automatically, keeping Build Helper can duplicate root entries or clutter logs. The definitive check is verifying **whether the generated source path is in the compile/testCompile source roots**, then building from clean.

## 12. Near-real-world example: generating an OpenAPI client

A project using OpenAPI may need a Java client so `src/main/java` can call an API. In that case, the generator should run **before main compilation**, typically at `generate-sources`. Example plugin snippet **for configuration illustration only**, requiring an actual OpenAPI spec at `src/main/openapi/service.yaml`:

~~~xml
<plugin>
    <groupId>org.openapitools</groupId>
    <artifactId>openapi-generator-maven-plugin</artifactId>
    <version>7.9.0</version>
    <executions>
        <execution>
            <id>generate-api-client</id>
            <phase>generate-sources</phase>
            <goals>
                <goal>generate</goal>
            </goals>
            <configuration>
                <inputSpec>${project.basedir}/src/main/openapi/service.yaml</inputSpec>
                <generatorName>java</generatorName>
                <apiPackage>demo.client.api</apiPackage>
                <modelPackage>demo.client.model</modelPackage>
                <output>${project.build.directory}/generated-sources/openapi</output>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

**This is not a standalone runnable lab like section 6**: it requires a valid OpenAPI spec file, and the generated client may need extra dependencies depending on library, transport, serialization options, and generator version. Read the OpenAPI Generator documentation to confirm the actual generated Java source root and self-registration behavior.

The point illustrated here is not every OpenAPI Generator parameter, but **the right phase**: client code is generated before the compiler needs to import and compile it. If the spec serves only tests, use an appropriate execution/generator and `generate-test-sources` with a clear test source root.

## 13. JAXB, protobuf, databases, and annotation processing

Not every Java code generator should be bound identically.

- **JAXB/XJC** generates classes from XSD/schemas: typically runs in `generate-sources` if main code uses the generated classes, or outputs to the test source set if test-only.
- **Protobuf** uses the `protoc` compiler and Maven plugins supporting main/test generation; configure schema paths, output roots, and platform/toolchains appropriately.
- **Database schema generators** may require a live database/service. Consider build reproducibility, CI access, offline builds, and avoid tying builds to a production database.
- **Annotation processors** that generate code via `javac` can run **directly during `compile` or `testCompile`** via the Maven Compiler Plugin, without needing a separate execution in `generate-sources`. Do not wrap an annotation processor in AntRun before compilation if the tool is designed as a `javac` annotation processor.
- **Generators producing resources rather than Java**: typically belong in `generate-resources` or `generate-test-resources`, then copied onto the classpath by the Resources Plugin.

Identify **what files a tool produces, when, and which plugin consumes them**. Do not force every generator into `generate-sources` just because its name includes "generate".

## 14. Ordering between generator and source-root registration

Two executions can share the `generate-sources` phase across two different plugins:

~~~text
generate-sources:
    1. antrun:run       → creates GeneratedGreeting.java
    2. build-helper:add-source → registers generated-sources/tutorial

compile:
    3. compiler:compile → receives sources and compiles
~~~

In the demo, plugin declaration order makes the logs easy to follow. In Maven 3, POM executions within the same phase generally run in declaration order after packaging default bindings. However:

- If a generator has a **different default phase**, bind it explicitly.
- If a parent POM or profile injects executions, effective ordering can shift.
- If Maven runs a parallel Reactor build, never let multiple modules write to **the same output directory**.
- If a build requires strict ordering, inspect the actual execution plan and logs rather than relying on folders left over from a previous build.

In the example, registering the source root slightly before creating the file could still work because compilation happens in a later phase; nevertheless, placing the producer before registration improves observability and prevents confusion with more complex generators.

A **better design rule** is letting the generator manage its own output/source roots when supported, or using distinct phases when producers and consumers differ.

## 15. Running properly on one module in a multi-module reactor

Suppose a project layout is:

~~~text
enterprise-system/
├── pom.xml                   (packaging pom)
├── api-client/
│   └── pom.xml               (packaging jar)
├── service/
│   └── pom.xml               (packaging jar)
└── tests/
    └── pom.xml               (packaging jar)
~~~

If the generator is needed only for `api-client`, place the execution in that module or manage inheritance intentionally. Putting the execution in the parent's `<build><plugins>` can make it run in `service`, `tests`, or the `pom`-packaged parent as well.

Options:

1. Use parent `<pluginManagement>` to pin plugin versions/configurations **without applying executions to every module automatically**.
2. Place `<build><plugins>` and actual executions only in modules needing the generator.
3. If the parent needs a plugin without child inheritance, consider `<inherited>false</inherited>` where appropriate.
4. Use `${project.build.directory}` so each module writes into its own `target`, instead of sharing one directory at the Reactor root unless explicitly synchronized.
5. Verify whether a goal is an aggregator or runs per module; do not guess from the plugin name.

Building a single module along with its needed reactor dependencies:

~~~bash
mvn -B -ntp -pl :service -am clean test
~~~

This is a **sample command** for a project containing a module with `artifactId` `service`; do not run this exact command in the single-module project from section 6. `-am` instructs Maven to include upstream reactor dependencies as needed. It will not fix wrong source roots or broken generator setups in a module.

## 16. Combining with profiles and environment-based configuration

You can bind a generator inside a profile if code generation is needed only for certain targets:

~~~xml
<profiles>
    <profile>
        <id>generate-client</id>
        <build>
            <plugins>
                <!-- Declare generator plugin and appropriate execution -->
            </plugins>
        </build>
    </profile>
</profiles>
~~~

This is an **illustrative structural snippet**, not a complete POM.

When running:

~~~bash
mvn -B -ntp -Pgenerate-client clean compile
~~~

the profile contributes its configuration to the effective POM when active. However, if main code **always** imports generated classes, the generator cannot live solely inside an optional profile unless an alternative exists. Any CI job that omits `-Pgenerate-client` will fail.

Distinguish clearly:

- Use profiles to vary **generator inputs/outputs or optional features**.
- Executions required for **every clean build** belong in the base POM, not hidden in a little-known profile.

If a generator is skipped on CI, check both profile activation and plugin-specific skip properties.

When comparing local and CI builds, align `-P`, `-D`, `-s`, JDK, Maven version, and working directory. Never assume "if the IDE resolves imports, Maven CLI will see them too."

## 17. IDEs and generated source roots

IDEs may or may not immediately recognize generated source roots upon opening a project. Some IDEs mark those directories only after a Maven import or after running `generate-sources`/`generate-test-sources`.

A safe workflow:

1. Run `mvn clean test` from the CLI to verify the build **independently of the IDE**.
2. Sync/reimport the Maven project in the IDE.
3. Verify generated main folders are marked as source roots and generated test folders as test source roots.
4. Ensure the IDE does not commit generated Java files under `target` as hand-written code.
5. If the IDE shows red errors while CLI PASSES, distinguish an **IDE project model issue** from a Maven lifecycle bug.
6. If CLI FAILS, never "fix" it merely by clicking "Mark Directory as Sources Root" in the IDE; POM/goal registration must work so CI passes too.

Some generator plugins integrate with IDEs via lifecycle mappings or require IDE-specific settings. Those are extra integration layers and do not replace a clean, reproducible POM.

## 18. Incremental builds, caches, and stale generated sources

A dangerous bug: a generator is bound to the wrong phase, yet the developer's build still succeeds because `GeneratedGreeting.java` or `GeneratedGreeting.class` remains from an earlier run.

Practice:

~~~bash
mvn -B -ntp clean test
~~~

is a straightforward check to eliminate many forms of stale output under `target`. To prove a generator works properly:

- Inspect execution logs for `generate-main-java` and `generate-test-java`.
- Check timestamps or hashes of generated outputs.
- Ensure exact schemas/templates live in source-controlled inputs.
- Ensure the generator is deterministic if builds require reproducible artifacts.
- Check skip or incremental mechanisms if the plugin supports them, including how it detects schema changes.
- Do not hand-edit generated output and rely on that edited file for builds.

If a plugin generates code from mutable external sources (remote databases, live APIs, unversioned schema URLs), even clean builds can yield differing results. For reproducibility, control inputs, versions, and network dependencies.

Maven Wrapper locks the **Maven distribution** a project uses, but you still must pin **generator/plugin versions**, compilers/JDKs/toolchains, and required inputs. A wrapper does not lock every plugin's version automatically.

## 19. Do you need to distinguish `skipTests` from `maven.test.skip`?

Yes. When a test generator is bound to `generate-test-sources`:

- `-DskipTests` typically instructs Surefire to **skip test execution**, while still allowing Maven to run lifecycle phases and compile test sources normally.
- `-Dmaven.test.skip=true` is honored by plugins such as Compiler and Surefire to **skip both test compilation and execution**; however, a custom generator bound at `generate-test-sources` **does not automatically honor this flag** unless you configure skip behavior for that plugin/goal itself.
- `-DskipTests` and `-Dmaven.test.skip=true` **are not identical**, nor should they be used to "fix" generator or test errors.
- If test code generation is genuinely slow and optional, design a dedicated skip flag with consistent semantics rather than assuming every plugin reads Surefire flags.

Comparison example:

~~~bash
mvn -B -ntp clean package -DskipTests
mvn -B -ntp clean package -Dmaven.test.skip=true
~~~

These two commands can yield different test-class and test-run outcomes depending on plugins and configuration. In this lab, **run without skipping first** to prove both source types are generated, compiled, and tested.

## 20. Common errors and fixes

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `package demo.generated does not exist` during compile | Generator did not run, wrong phase, skipped, or main source root unregistered | Run `clean compile`; inspect `generate-sources` and `build-helper:add-source` logs |
| `package demo.generatedtest does not exist` during testCompile | Test generator/registration did not run or wrong path | Check `generate-test-sources` and `add-test-source`; run `clean test` |
| `.java` file exists, yet `javac` cannot see it | Wrong source root, package/path mismatch, or plugin didn't register root | Check root is parent of `demo/...` and check Build Helper execution |
| Generated main class appears in `target/test-classes` | Main generator bound to test phase/root by mistake | Switch to `generate-sources` and `add-source` |
| Generated test helper appears in main JAR | Test code generated under main source root | Move to `generated-test-sources` and `add-test-source` |
| `mvn compiler:compile` fails, yet `mvn compile` PASSES | Direct compiler goal bypassed generator lifecycle | Invoke the `compile` phase; do not use direct goal instead of full build |
| CLI PASSES, IDE reports missing class | IDE hasn't imported generated roots or run generator | Reimport Maven project, run phase, check IDE source-root model |
| Only builds without `clean` | Stale output left in `target` | Review binding/order, run clean builds on CI |
| Maven reports `Failed to execute goal ... antrun:run` | Ant target failed to create file, wrong path/permissions | Read the first Ant error, inspect output directory |
| Generator runs repeatedly in reactor | Execution inherited across multiple modules | Place in the specific module, manage inheritance |
| Generator version differs between CI and local | Unpinned plugin, differing Maven/profiles/settings | Pin versions and align environments |
| Test generator skipped by `mvn compile` | `generate-test-sources` runs after `compile` | Use `mvn test` or `test-compile` |
| POM has `<pluginManagement>` yet generates no files | Plugin not applied/executed | Declare plugin execution in `<build><plugins>` |
| Generated sources written directly into `src/main/java` | Generator output points into source tree | Move to `target/generated-sources`; avoid overwriting manual code |
| Generated code fails to compile even though file exists | Generator emitted invalid Java syntax or missing dependencies for new code | Inspect generated file, verify generator version/options and dependencies |

**Read the first error** in the log. If it is `PluginResolutionException`, Maven failed to download the plugin; fix `pluginRepositories`/repositories/settings or versions. If the plugin succeeded yet the compiler cannot see classes, the problem is usually phase, source root, output path, or generated code. These are two distinct failure categories.

## 21. How to inspect the effective configuration

### 21.1. Effective POM

~~~bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
~~~

Look for:

- `maven-antrun-plugin` and executions `generate-main-java`, `generate-test-java`.
- `<phase>generate-sources</phase>` and `<phase>generate-test-sources</phase>`.
- `build-helper-maven-plugin` goals `add-source` and `add-test-source`.
- Output paths under `${project.build.directory}`.
- Parent/profile overrides that could change version, phase, or skip behavior.

**The effective POM describes configuration**, not whether goals actually ran. Cross-check logs and output files.

### 21.2. Maven build log

~~~bash
mvn -B -ntp clean test
~~~

Observe the execution IDs:

~~~text
... antrun:3.1.0:run (generate-main-java) ...
... build-helper:3.6.0:add-source (register-generated-main-source) ...
... compiler:3.13.0:compile (default-compile) ...
... antrun:3.1.0:run (generate-test-java) ...
... build-helper:3.6.0:add-test-source (register-generated-test-source) ...
... compiler:3.13.0:testCompile (default-testCompile) ...
... surefire:3.2.5:test (default-test) ...
~~~

This is only an **illustrative log excerpt**, not a transcript from a specific machine. Maven may print different versions/formatting or extra goal information. Focus on **relative order and IDs**, not exact text matching.

### 21.3. Checking Java bytecode

After `mvn clean test`:

~~~bash
javap -classpath target/classes demo.generated.GeneratedGreeting
javap -classpath target/test-classes demo.generatedtest.ExpectedMessage
~~~

If the first class exists only in `test-classes`, you registered the wrong source root. If the second class sits in `target/classes`, you may have leaked a test helper into the main artifact.

### 21.4. Inspecting generated files and compiler messages

In real projects, you can enable verbose Maven logs with `mvn -X` to inspect source roots when needed. However, debug logs can include repository URLs, paths, or sensitive information; redact before sharing. For generated files, use an IDE or text viewer to verify the `package` declaration and class name, rather than trusting folder names alone.

## 22. Source generation is not resource generation

A common planning mistake is mixing `.java` files with `.properties` or `.json` files.

**Generated Java code** must be processed by the compiler:

~~~text
generate-sources → compile
generate-test-sources → test-compile
~~~

**Generated resources** must enter resources/classpath:

~~~text
generate-resources → process-resources
generate-test-resources → process-test-resources
~~~

If a generator creates `build-info.properties`, running it in `generate-sources` may still create the file, yet does not mean the Resources Plugin knows to copy it. Choose the right phase and resource directory. Conversely, a Java class will not be compiled just because you placed it under `target/generated-resources`.

You cannot choose a phase based merely on a plugin goal named `generate`; you must know the **output format and its downstream consumer**.

## 23. Security and quality governance for generated code

Generated source is still **code that gets built and executed**, so never treat it as "harmless" simply because a human did not type it directly.

- **Schemas/templates** must have clear provenance and version control.
- **Generator plugins** execute code on the build runner; pin versions and use trusted repositories.
- **Never embed secrets** such as API tokens, passwords, or private keys in generated Java sources or artifacts.
- **Never let generators write outside `target`** unless side effects are reviewed.
- **Never pull live schemas from production** on every build if doing so makes builds non-reproducible or leaks data.
- **Do not commit generated files inconsistently**; if an organization chooses to commit them, enforce a clear sync check to prevent drift between sources and generated output.
- **Use dedicated namespaces/packages** for generated code to avoid class collisions with hand-written sources.
- **Check compiler warnings and run tests** against generated code; parseable output does not guarantee correct API/runtime usage.
- **Review diffs across generator version upgrades**, especially when serialization models or API signatures change.
- **Reproduce in clean CI** using the same JDK/toolchain, Maven, and input files as release builds.

Systems using OpenAPI, protobuf, or annotation processors must also evaluate licensing, binary compatibility, and protection of internal details. Running a generator plugin at `generate-sources` does not replace those checks.

## 24. Practice exercises with answers

1. **The application imports a class generated from an OpenAPI schema. Choose `generate-sources` or `generate-test-sources`?**  
   **Answer:** `generate-sources`, because the main compiler needs the class before `compile`.

2. **Unit tests need a helper class generated from a test schema; the app does not use it. Which phase?**  
   **Answer:** `generate-test-sources` and a test source root, so the helper goes into `target/test-classes`.

3. **A Java file is generated under `target/generated-sources/custom`, yet the compiler reports package not found. What do you check?**  
   **Answer:** Whether the generator goal ran, whether the path/package match, and whether the source root was registered by the generator or `build-helper:add-source`.

4. **Does `build-helper:add-source` generate Java files?**  
   **Answer:** No, it only registers additional source directories.

5. **Does `build-helper:add-test-source` put files into the main JAR?**  
   **Answer:** No under standard JAR packaging; it adds a test source root for the test compiler to compile.

6. **Does `mvn clean compile` run a generator bound to `generate-test-sources`?**  
   **Answer:** No; that phase runs after `compile`.

7. **Does `mvn clean test` run both generators in the demo?**  
   **Answer:** Yes, because the lifecycle passes through both `generate-sources` and `generate-test-sources`.

8. **Why can `mvn clean compiler:compile` fail in the demo?**  
   **Answer:** Invoking the compiler goal directly does not run the preceding generator and source-root registration phases.

9. **If `GeneratedGreeting.java` is generated at `generate-test-sources` while `App.java` imports it, what error occurs?**  
   **Answer:** Main compilation fails due to the missing class because the test generator runs too late.

10. **A generator already adds the main source root itself. Do you still need Build Helper?**  
    **Answer:** No. Avoid duplicate registration when unnecessary.

11. **Can a generated test helper use JUnit APIs without making JUnit a main runtime dependency?**  
    **Answer:** Yes, provided the helper belongs to the test source set and JUnit has `test` scope; keep the helper out of the main source set.

12. **How do you verify test-only generated code did not enter the main artifact?**  
    **Answer:** Run `jar tf` on the main JAR; confirm the class is in `target/test-classes` and not in `target/classes`.

13. **The generator works in the IDE but fails in CI. What should you check first?**  
    **Answer:** Clean CLI build, POM execution phases, source roots, plugin versions, profiles, and schema inputs.

14. **Does `mvn test-compile` pass through `generate-test-sources`?**  
    **Answer:** Yes, when invoked as a normal default-lifecycle phase.

15. **A plugin has a `generate` goal. Should you automatically bind it to `generate-sources`?**  
    **Answer:** No. Determine whether it generates main Java, test Java, resources, or something else, and check the goal's `defaultPhase`.

16. **A generator is declared only inside `<pluginManagement>`. What happens?**  
    **Answer:** It does not create an execution by itself; it must be applied via a plugin declaration/lifecycle binding.

17. **Does adding `-DskipTests` guarantee the test generator will not run?**  
    **Answer:** No. The test runner's flag is not automatically the generator's skip flag.

18. **What is the easiest way to spot stale generated files masking a phase bug?**  
    **Answer:** Run `mvn clean test` from a clean output directory and check generator logs/outputs.

19. **If a generator is actually an annotation processor running inside `javac`, must you bind it to `generate-sources`?**  
    **Answer:** No. Use the Compiler Plugin's annotation processing configuration; avoid running it at the wrong stage.

20. **If a generator produces `.properties` files, which phase is appropriate?**  
    **Answer:** Typically `generate-resources` or `generate-test-resources`, plus Resources Plugin configuration to copy them onto the classpath.

## 25. Checklist when adding a code generator to Maven

- [ ] I know whether the generator produces **main Java**, **test Java**, or **resources**.
- [ ] I chose `generate-sources` for main code and `generate-test-sources` for test code where appropriate.
- [ ] I identified all schemas, templates, and inputs the generator requires.
- [ ] I pinned the Maven plugin/generator version properly.
- [ ] I declared the plugin under `<build><plugins>` with a clear execution ID.
- [ ] I verified the goal name, `<phase>`, and plugin-specific parameters.
- [ ] I write output under `${project.build.directory}`, avoiding human-maintained source trees.
- [ ] I checked whether the generator self-registers its source root or needs Build Helper.
- [ ] If needed, I used `add-source` or `add-test-source` on the right source set.
- [ ] The source root points to the parent directory of the package hierarchy.
- [ ] I avoided leaking test helpers into the main artifact.
- [ ] I ran `mvn clean test` from a clean state and observed both source sets compile.
- [ ] I verified output with `javap` or `jar tf` when needed.
- [ ] I do not substitute direct `compiler:compile` for the `compile` phase when generators are prerequisites.
- [ ] I understand test-skip flags can differ from generator-skip behavior.
- [ ] I checked profiles, plugin inheritance, and module scope in the Reactor.
- [ ] I synced generated source roots in the IDE from the Maven project.
- [ ] The generator uses no secrets or uncontrolled production data sources.
- [ ] I reviewed generated code/API compatibility and real tests.
- [ ] I verified reproducible clean builds in CI with the right JDK/Maven/settings.

## Official Maven and plugin documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): ordering of `generate-sources`, `generate-test-sources`, `compile`, `test-compile`, and phase/goal relationships.
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): `<executions>`, `<phase>`, plugin configuration, and default phases.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): `<build><plugins>`, `pluginManagement`, inheritance, and build directories.
- [Maven Build Helper Plugin — add-source](https://www.mojohaus.org/build-helper-maven-plugin/add-source-mojo.html): registering additional source roots for main compilation.
- [Maven Build Helper Plugin — add-test-source](https://www.mojohaus.org/build-helper-maven-plugin/add-test-source-mojo.html): registering additional test source roots.
- [Maven AntRun Plugin 3.1.0 — Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html): running Ant targets inside the Maven lifecycle.
- [Maven Compiler Plugin — Examples](https://maven.apache.org/plugins/maven-compiler-plugin/examples/): configuring the Java compiler and source/annotation processing.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): running JUnit tests during `test`.
- [OpenAPI Generator — Maven Plugin](https://openapi-generator.tech/docs/plugins/): example plugin configuration for generating API clients from OpenAPI specs.

**Conclusion:** Integrating a code generator into Maven involves **two separate decisions**: **picking the right phase** so the generator runs before its consumer, and **registering the right source root** so the compiler sees the generated Java. Use `generate-sources` for main code and `generate-test-sources` for test-only code; verify with `mvn clean test` to rule out stale outputs. When both parts are clear, IDEs, CI, and release builds become far easier to reproduce and diagnose.
