# Maven generate-sources, process-sources, and Source Processing Steps

## 1. Lesson Objectives

When working with Maven, Java code is not always written directly by developers inside `src/main/java`. A project may **generate code from schemas, API specifications, templates, data models, or annotations**, then process and feed that code into compilation. The two phases **`generate-sources`** and **`process-sources`** are key places to integrate these steps with the **default build lifecycle**.

After this lesson, you will be able to:

1. Distinguish `generate-sources`, `process-sources`, `process-resources`, `compile`, and `process-classes`.
2. Understand that a phase is a **hook**, whereas plugin goals perform the actual tasks; understand why in a standard `jar` project the first two phases may not print any work.
3. Generate and verify a Java file in `target/generated-sources/`, register it as a **compile source root**, and compile it alongside code in `src/main/java`.
4. Run individual phases to observe results, and resolve errors such as missing generated classes, wrong plugin order, or mixing generated sources into Git.

The complete example uses **Java 17+**, Maven 3.x, and three released plugins: Maven AntRun Plugin 3.1.0, Build Helper Maven Plugin 3.6.0, and Maven Compiler Plugin 3.14.1. The first build requires repository access to download plugins if the machine has not cached them. These versions are pinned to stabilize the example; real projects can use versions vetted by the team.

## 2. Position of the Two Phases in the default Lifecycle

Maven has three built-in lifecycles: `clean`, `default`, and `site`. A command like `mvn compile` or `mvn package` requests Maven to run up to a **phase** belonging to the default lifecycle, including all phases preceding the invoked phase, in order.

The early portion of the **default lifecycle** proceeds as follows:

~~~text
validate
   |
initialize
   |
generate-sources
   |
process-sources
   |
generate-resources
   |
process-resources
   |
compile
   |
process-classes
   |
generate-test-sources
   |
process-test-sources
   |
generate-test-resources
   |
process-test-resources
   |
test-compile
   |
process-test-classes
   |
test
   |
package
   |
verify
   |
install
   |
deploy
~~~

The diagram omits several other phases such as `prepare-package` and the phases for integration testing. What matters is the order: **generate code → process code → process resources → compile → process compiled classes**. Test preparation phases appear after main code compilation.

| Phase | Typical Responsibility | What It Produces / Modifies? |
| --- | --- | --- |
| `generate-sources` | Run generator to create Java/Kotlin or other sources from inputs | Files under `target/generated-sources/...`, depending on generator |
| `process-sources` | Validate, transform, or register source directories before compile | Prepared sources, added compile source roots |
| `generate-resources` | Create resources based on templates/schemas/configuration | Resources before the main copy step |
| `process-resources` | Copy/filter application resources | `target/classes` receives configuration files, data, assets |
| `compile` | Compile registered sources into bytecode | `target/classes/**/*.class` |
| `process-classes` | Process bytecode **after** compile, e.g., enhancement | `.class` files may be processed further |
| `generate-test-sources` / `process-test-sources` | Generate and prepare test code | Sources used in `test-compile` |

**Calling `mvn generate-sources` only runs up to the code-generation phase**, not automatically running `process-sources` or `compile`. Calling `mvn process-sources` runs through `generate-sources` and then `process-sources`, **still without compiling classes**. Calling `mvn compile` executes both phases before Maven runs the compiler goal.

`mvn clean compile` consists of one phase from the **clean lifecycle** and one phase from the **default lifecycle**; `clean` typically deletes old `target` before re-running the source steps. Calling `mvn compile` alone does not automatically clean old outputs.

## 3. Phases Do Not Generate Code Themselves: Plugin Goals Are Needed

There are three levels to distinguish:

- **Lifecycle:** an ordered sequence of phases, e.g., default lifecycle.
- **Phase:** the `generate-sources` or `process-sources` milestone, which itself has no default “generate Java” logic.
- **Plugin goal:** a concrete task, such as `antrun:run`, `build-helper:add-source`, `compiler:compile`, or the goal of an OpenAPI client generator plugin.

With **`packaging=jar`**, Maven binds `resources:resources` at `process-resources` and `compiler:compile` at `compile` by default. It **does not bind default Java generation/modification goals** at `generate-sources` or `process-sources`. Therefore, when executions are not declared for these two phases, Maven can pass through them without creating any files. <em>This is normal behavior.</em>

To use the two phases, configure plugins in `<build><plugins>` with `<executions>`, `<phase>`, and `<goals>`. Some goals have their own default phase if an execution is declared without `<phase>`; to keep the lesson clear and avoid relying on per-plugin defaults, the examples below **explicitly specify the phase**.

Example of an execution (only a fragment inside a plugin, not a standalone POM):

~~~xml
<execution>
    <id>create-sources</id>
    <phase>generate-sources</phase>
    <goals>
        <goal>run</goal>
    </goals>
</execution>
~~~

`<id>` helps distinguish executions, `<phase>` specifies timing, and `<goal>run</goal>` invokes the `run` goal of the plugin containing this configuration block. You must read the plugin's `artifactId` as well to know what the goal does; looking at `run` alone is insufficient.

**Note on order:** earlier phases always run before later phases; when there are multiple goals in the same phase, goals from lifecycle bindings are invoked before goals declared in the POM, and executions declared in the POM are organized in configuration order. If a generator and an output-consuming step depend on each other, design the generator to run **before** the source registration/validation step; the most readable way is using two consecutive phases as in the example.

## 4. Distinguishing Source Directory and Resource Directory

A typical Java project has the structure:

~~~text
src/
└── main/
    ├── java/                 # Java sources written by developers
    └── resources/            # .properties, .json, text files, etc.
target/
├── generated-sources/        # code generated by generators/plugins
└── classes/                  # .class and resources after compile/copy
~~~

Under Maven's default configuration:

- `src/main/java` is the **compile source root** containing `.java` files.
- `src/main/resources` holds **resources** that Maven Resources Plugin copies into `target/classes`. Resource files do not automatically turn into Java classes.
- `target/generated-sources/<generator>` is the location commonly used to store `.java` files created by plugins. **Merely having files exist here is not enough to guarantee the compiler will compile them.** The generator must add the source root to the MavenProject or another plugin must register that directory.
- `target/classes` is where Maven Compiler Plugin writes bytecode. When compilation succeeds, `.java` files in generated source roots normally produce `.class` files with matching package paths here.

Do not use `maven-resources-plugin` in place of a code generation step if the output is Java source needing compilation, unless you clearly understand that the plugin is only **copying a valid template** and have properly registered the source root. Similarly, **`process-sources` differs from `process-resources`**: the latter normally copies/filters resources via a default goal; the former requires goals of your own project.

Also avoid directly modifying original source files under `src/main/java` with a generator when outputs can be written into `target/generated-sources`. Separating generated code keeps builds reproducible, avoids committing auto-generated files, and prevents tools from overwriting code edited by developers.

## 5. Runnable Java 17 Example: generate → process → compile

This example uses Maven AntRun Plugin to **actually generate** a Java file at `generate-sources`, verify the file at `process-sources`, and then use Build Helper Maven Plugin to add the generated code directory to the list of Java source roots before the compiler runs.

In a real project, AntRun can be replaced by a dedicated generator plugin (OpenAPI Generator, JAXB, ANTLR, etc.); the phase structure and source root mechanism remain similar.

### 5.1. Initial Structure

~~~text
source-phases-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── App.java
~~~

**Do not manually create** the `target/generated-sources` directory. Maven will create it during the build.

### 5.2. Complete `pom.xml` File

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>source-phases-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>generate-message-java</id>
                        <phase>generate-sources</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}/generated-sources/demo/org/example/generated"/>
                                <echo file="${project.build.directory}/generated-sources/demo/org/example/generated/GeneratedMessage.java"
                                      encoding="UTF-8"><![CDATA[
package org.example.generated;

public final class GeneratedMessage {
    private GeneratedMessage() {
    }

    public static String text() {
        return "Hello from generated sources";
    }
}
]]></echo>
                            </target>
                        </configuration>
                    </execution>

                    <execution>
                        <id>check-generated-java</id>
                        <phase>process-sources</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <available file="${project.build.directory}/generated-sources/demo/org/example/generated/GeneratedMessage.java"
                                           property="generated.java.exists"/>
                                <fail unless="generated.java.exists"
                                      message="GeneratedMessage.java was not generated"/>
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
                        <id>register-generated-sources</id>
                        <phase>process-sources</phase>
                        <goals>
                            <goal>add-source</goal>
                        </goals>
                        <configuration>
                            <sources>
                                <source>${project.build.directory}/generated-sources/demo</source>
                            </sources>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Analyzing the three plugins:

1. **Maven AntRun Plugin**, execution `generate-message-java` at `generate-sources`: uses Ant `mkdir` and `echo` to generate `target/generated-sources/demo/org/example/generated/GeneratedMessage.java`. The `CDATA` block contains Java source; Ant creates the file in the build directory, without copying it into `src/main/java`. In the POM, Maven interpolates `${project.build.directory}` to the actual build path (default `target`).
2. **Maven AntRun Plugin**, execution `check-generated-java` at `process-sources`: uses Ant `available` to verify the file was created; if missing, `fail` stops the build before the compiler runs. This is a clear example of *source processing/validation* at the `process-sources` phase. You can replace it with source verification/transformation goals fitting a real workflow.
3. **Build Helper Maven Plugin**, goal `add-source` at `process-sources`: adds `target/generated-sources/demo` to compile source roots. **Do not add the final directory `org/example/generated` itself** because the source root must be the directory **above the package path**. AntRun is declared before Build Helper, so the verification step completes before adding the source root in this phase. Running through `process-sources` ensures compile receives the new source.

Maven Compiler Plugin already has `compiler:compile` bound by default to the `compile` phase due to `packaging=jar`. We only pin the version and configure `release=17`; no manual compiler execution is needed. The generated Java file is valid source code but **does not run on its own**: the program entry point is in `App.java` next.

**Note on AntRun 3.x:** Older `sourceRoot` options of AntRun were removed; therefore the example uses Build Helper to explicitly register the source root. If a real generator already adds the compile source root itself, do not add it twice with Build Helper.

### 5.3. The `src/main/java/org/example/App.java` File

~~~java
package org.example;

import org.example.generated.GeneratedMessage;

public final class App {
    public static void main(String[] args) {
        System.out.println(GeneratedMessage.text());
    }
}
~~~

`App.java` references a class that does not exist before the build. Only after `generate-sources` creates `GeneratedMessage.java` and `process-sources` registers its containing directory does the compiler have enough sources to resolve `import org.example.generated.GeneratedMessage;`.

### 5.4. Run Phase by Phase and Observe

Open a terminal in the directory containing `pom.xml`:

~~~bash
java -version
javac -version
mvn -version
~~~

Use only **JDK 17+** for this example. The `javac -version` command helps distinguish a full JDK from a Java runtime lacking a compiler.

**Run A — stop at generate-sources:**

~~~bash
mvn clean generate-sources
~~~

The result should have the source file:

~~~text
target/generated-sources/demo/org/example/generated/GeneratedMessage.java
~~~

In Run A, Maven has not run `process-sources` or `compile`, so **do not expect** `target/classes/org/example/generated/GeneratedMessage.class`. The source directory is genuinely created; registering the source root in the example happens in the next phase.

**Run B — stop at process-sources:**

~~~bash
mvn clean process-sources
~~~

The command re-runs `generate-sources`, then runs the file-check execution and `build-helper:add-source`. After Run B, the compiler has still not run; hence `.class` files are not yet expected output. This helps show that **process-sources only prepares sources**, and does not compile by default.

**Run C — execute compile and run the class:**

~~~bash
mvn clean compile
java -cp target/classes org.example.App
~~~

This is the **exact stdout of the application**:

~~~text
Hello from generated sources
~~~

In Run C, Maven executes the full sequence `generate-sources` → `process-sources` → `process-resources` → `compile` (along with intermediate phases). The Java Compiler compiles **both sources in `src/main/java` and the source root added by Build Helper**.

You will see the important files:

~~~text
target/
├── generated-sources/
│   └── demo/
│       └── org/
│           └── example/
│               └── generated/
│                   └── GeneratedMessage.java
└── classes/
    └── org/
        └── example/
            ├── App.class
            └── generated/
                └── GeneratedMessage.class
~~~

Maven/Compiler Plugin may also create `maven-status/` and other metadata; the diagram focuses solely on the path of generated sources. Successful `mvn clean compile` output can include many Maven logs, but **stdout of `java -cp ...`** only prints the message line above.

**Run D — package:**

~~~bash
mvn clean package
jar tf target/source-phases-demo-1.0.0.jar
java -cp target/source-phases-demo-1.0.0.jar org.example.App
~~~

The JAR will contain the compiled classes, including `org/example/App.class` and `org/example/generated/GeneratedMessage.class`; application stdout remains `Hello from generated sources`. The example does not configure `Main-Class`, so use `java -cp <jar> org.example.App`. Do not assume `java -jar` works for a JAR lacking a manifest entry point.

**Do not combine Runs A/B/C into a single test command with unnecessary multiple `clean` calls** when observing performance: the commands above are illustrated independently to clearly see each phase. In normal builds, `mvn clean package` or `mvn clean verify` suffices to run the full sequence.

### 5.5. Viewing Files on Windows, Linux, and macOS

**Windows PowerShell:**

~~~powershell
Get-ChildItem .\target\generated-sources -Recurse
Get-Content .\target\generated-sources\demo\org\example\generated\GeneratedMessage.java
Get-ChildItem .\target\classes -Recurse
~~~

**Bash/Zsh on Linux/macOS:**

~~~bash
find target/generated-sources -type f
cat target/generated-sources/demo/org/example/generated/GeneratedMessage.java
find target/classes -type f
~~~

The `mvn` and `java -cp` commands in the example are similar across all three operating systems. Remember to adjust path separators accordingly when using `Get-Content` on Windows.

## 6. What Happens If the Generated Source Root Is Not Registered?

Suppose AntRun has generated `GeneratedMessage.java` but **you delete the `build-helper:add-source` execution** in the POM. Maven Compiler Plugin knows about `src/main/java` by default, but **does not necessarily auto-discover every directory** inside `target/generated-sources`. Then compilation may stop with an error equivalent to:

~~~text
package org.example.generated does not exist
cannot find symbol: class GeneratedMessage
~~~

This is an **illustrative message form**; exact error lines and log prefixes depend on the JDK/Compiler Plugin. The root cause is that Java was generated, yet the source root was not added to the compiler's list.

How to resolve:

- Check whether `GeneratedMessage.java` actually exists at the expected path.
- Check that the `build-helper:add-source` goal is bound to a phase no later than `compile` (in the example, `process-sources`).
- Check that `<source>.../generated-sources/demo</source>` is the **package root**, not a path pointing directly to the `.java` file.
- Check that `package org.example.generated;` and the path `org/example/generated/GeneratedMessage.java` match.
- If the generator already adds the source root to MavenProject itself, do not configure Build Helper redundantly.

Some code-generation plugins (OpenAPI, JAXB, protobuf, etc.) have built-in functionality to add source roots; read that plugin's documentation before adding Build Helper. **Do not force Maven Compiler Plugin to compile arbitrary directories**: only register the exact output sources that need to participate in the build.

## 7. Does process-sources Always Modify `.java` Files?

**No.** The `process-sources` phase is an extension point between source generation and resource processing/compilation. Maven does not automatically sanitize, format, rewrite, or filter all `.java` files at this phase. Tasks that can be bound per project needs:

- Check that mandatory generator files appeared, validate headers or naming conventions.
- Run a step preprocessing templates into Java code in another **output directory**.
- Register generated source directories into compile source roots.
- Execute source analysis or normalization goals supported by plugins before the compiler runs.

The hands-on example uses `<available>` + `<fail>` to **validate the generated file**, then `build-helper:add-source` to register the source root. Those are two meaningful tasks at `process-sources` even though they do not edit the generated Java content.

If you need to *actually* transform Java sources, choose a plugin supporting that specific operation, clearly define **inputs and outputs** and binding position. It is recommended to produce transformed versions under `target/generated-sources` so as not to overwrite original sources or disrupt Git-tracked changes.

When a plugin must modify files under `src/main/java`, evaluate the impact: `mvn clean` normally only deletes `target` and **does not restore sources** modified in `src`. Such a pipeline can cause non-reproducible builds and hard-to-control diffs.

## 8. Distinguishing From Annotation Processing and Generated Test Sources

### 8.1. Annotation Processing During Compile

Java annotation processors (e.g., processors generating implementations or metadata) are typically run by the Java Compiler **during the `compile` phase** according to Maven Compiler Plugin configuration and JDK/plugin versions. Processors may create Java sources under a directory such as `target/generated-sources/annotations`.

This **does not mean annotation processors run at `generate-sources` by default**. When code is generated depends on the bound plugin/goal and compiler configuration. On newer JDK versions, discovery and activation of annotation processors may differ from Java 17; configure processors explicitly per Compiler Plugin guidance rather than relying on automatic detection.

Files generated by annotation processors may be managed directly by the compiler, so do not automatically add `target/generated-sources/annotations` to Build Helper a second time. Check the behavior of the plugin in use.

### 8.2. Generating Test Sources

Maven has dedicated phases for tests:

~~~text
generate-test-sources
    |
process-test-sources
    |
generate-test-resources
    |
process-test-resources
    |
test-compile
    |
test
~~~

If a generator creates **test code**, normally place it in `target/generated-test-sources/<generator>` and register it as a **test source root**, for instance via `build-helper:add-test-source`. Do not arbitrarily use `add-source` for tests because it can cause test code to be compiled as production code, pulling test dependencies onto unwanted classpaths.

Similarly, `process-test-sources` processes/registers test sources before `test-compile`, rather than automatically running unit tests. The `surefire:test` goal is normally bound at the `test` phase for `packaging=jar`; do not confuse the test-source-generation phase with the test-execution phase.

## 9. How to Verify Which Goals Maven Ran

Run in the project containing the POM:

~~~bash
mvn -version
mvn clean compile
~~~

The Maven log will contain goal-identifying lines, such as `maven-antrun-plugin:3.1.0:run`, `build-helper-maven-plugin:3.6.0:add-source`, `maven-resources-plugin:...:resources`, and `maven-compiler-plugin:3.14.1:compile`. The resources plugin version number may vary, so do not take a log from another machine as the sole standard.

In the example, the critical order can be read as:

~~~text
generate-sources: antrun:run              -> writes GeneratedMessage.java
process-sources:  antrun:run              -> checks file exists
process-sources:  build-helper:add-source -> registers source root
process-resources: resources:resources   -> prepares resources
compile:           compiler:compile      -> creates .class files
~~~

The `generate-sources:` annotations above are only an **explanatory diagram**, not an exact copy of Maven log output (actual logs vary by version).

Useful commands when checking configuration:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn -X compile
~~~

`help:effective-pom` shows plugins and executions after inheritance, profiles, and configuration. `-X` gives debug logs, useful when needing to inspect source paths or goal order; no need to run it every time because logs are long. Some goals add source roots **at runtime**, so reading effective POM alone does not prove a source root was dynamically registered: inspect the log and actual `target/classes` files.

## 10. Common Error Scenarios

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `mvn generate-sources` creates no files | Generator goal not bound to phase, misconfigured, or generator lacks input | Inspect `build/plugins/executions`, logs, and input/output paths |
| Java file exists in `target/generated-sources` but compile says class not found | Source root not registered or registered at wrong directory level | Check Build Helper `add-source`/self-registering generator and package name |
| `mvn process-sources` has no `.class` | Has not reached the `compile` phase | Run `mvn compile` or `mvn package` |
| `GeneratedMessage.java was not generated` | Verification execution ran but source file is missing | Check AntRun at `generate-sources`, output path, earlier log errors |
| `java -cp target/classes ...` says class not found | Compile did not succeed or package/class name wrong | Check `target/classes`, compile log, and full main class name |
| `mvn package` works yet IDE reports unresolved import | IDE has not marked generated source root or hasn't synced Maven config | Reload/Reimport Maven project and check IDE generated sources settings |
| IDE runs fine yet `mvn clean compile` fails | IDE added source root automatically, stale generated files in workspace, or POM missing execution | Treat clean terminal/CI build as source of truth; declare full plugins in POM |
| Clean build deletes generated code | Generated code is under `target` and was not regenerated | Ensure generator is bound to lifecycle and source inputs are tracked |
| Duplicate generation of same class causes `duplicate class` | Two generators write same package/class, or source root added twice | Separate generator outputs, avoid compiling same class from multiple paths |
| Plugin configured in `pluginManagement` does not run | `pluginManagement` manages configuration, does not auto-trigger executions | Declare active execution plugin properly in `build/plugins` |
| Running `mvn antrun:run` directly differs from full lifecycle build | Direct goal invocation differs from running phases and specific executions | Use `mvn generate-sources`/`process-sources`/`compile` to run proper sequence |
| `mvn clean compile` calls generator unexpectedly multiple times | Execution bound to duplicate phases, multiple consecutive builds, or extra profile | Check effective POM and individual execution logs; ensure generator is idempotent |
| Build fails when using a JDK other than Java 17 | Incompatible Maven/Compiler Plugin or source release | Check `mvn -version`, `java -version`, and `maven.compiler.release` |

**Difference between `pluginManagement` and `plugins`:** a plugin appearing only in `pluginManagement` typically defines shared version/configuration; it does not automatically run project-specific goals. To generate code at a specific phase, an execution/plugin must be actively configured via `build/plugins` or corresponding inheritance/lifecycle mechanisms.

For generators whose outputs change with inputs, watch out for **incremental builds**: stale generated files might not be deleted when a schema renames a class. `mvn clean compile` is a good diagnostic step to clear stale outputs; in CI, verify that a clean build can regenerate all necessary sources.

## 11. How to Organize a Reliable Pipeline

So generated code builds reliably on teammates' machines and CI:

1. **Store inputs and generator configs in Git:** schemas, API specs, templates, plugin versions, and code-gen parameters. Generated outputs under `target` normally belong in `.gitignore`.
2. **Define unique output paths:** e.g., `target/generated-sources/openapi` or `target/generated-sources/demo`; avoid overwriting `src/main/java`.
3. **Bind generators early enough:** usually at `generate-sources`; source processing/registration steps at `process-sources` or at a suitable phase before `compile`.
4. **Register the compile source root properly:** if the generator already does this, do not add it redundantly; if not, use `build-helper:add-source` or whatever mechanism the plugin supports.
5. **Verify outputs and fail early:** if mandatory schemas/inputs are missing or the generator produces invalid files, failing right before `compile` gives clearer error messages.
6. **Pin plugin versions:** builds on new machines should not accidentally switch generators to the latest version.
7. **Test clean builds:** run `mvn clean verify` or the appropriate CI pipeline, then check classes, tests, and artifacts. Building once in an IDE does not substitute for testing Maven from a clean state.

Some tools use `generate-sources` to generate models from OpenAPI, JAXB schemas, gRPC/protobuf, or ANTLR grammars; file counts, locations, and how source roots are registered are **plugin-dependent**. Do not assume every generator produces the same layout or auto-registers source roots identically.

## 12. Self-Check

**Question 1:** After calling `mvn generate-sources`, can `App.class` be run yet?  
**Answer:** Not yet, because the `compile` phase has not run. In the example, only `GeneratedMessage.java` exists in `target/generated-sources`.

**Question 2:** Does `mvn process-sources` automatically format/filter Java sources in a `jar` project with no plugin configured?  
**Answer:** No. The phase exists in the lifecycle, yet it has no default source-processing goal on its own.

**Question 3:** `GeneratedMessage.java` exists under `target/generated-sources/demo/org/example/generated`, yet `App.java` cannot import it. What should be checked first?  
**Answer:** Whether the file actually exists, whether the package matches the directory path, and whether **`target/generated-sources/demo` has been registered as a compile source root** before the `compile` phase.

**Question 4:** Do `process-resources` and `process-sources` serve the same function?  
**Answer:** No. `process-resources` for JARs typically binds `resources:resources` to copy/filter resources into `target/classes`; `process-sources` is for project-configured source-processing goals.

**Question 5:** Must an annotation processor generating Java during compilation be bound at `generate-sources`?  
**Answer:** No. Annotation processing typically happens during `compile`; behavior depends on Compiler Plugin/JDK, and output/source roots are normally managed by the compiler.

**Question 6:** If a generated class is renamed yet `mvn compile` still reports the old class exists, what should you do?  
**Answer:** Check for leftover generated outputs from the previous build, run `mvn clean compile` to test reproducibility, then fix the generator and source root configuration if still broken.

## 13. Lab Completion Checklist

- Maven and JDK 17+ working (`mvn -version`, `javac -version`).
- `pom.xml` configures AntRun source generation at `generate-sources`, file check and Build Helper `add-source` at `process-sources`.
- `mvn clean generate-sources` creates `target/generated-sources/demo/org/example/generated/GeneratedMessage.java`.
- `mvn clean process-sources` passes through both preparation steps without expecting bytecode yet.
- `mvn clean compile` creates `App.class` and `GeneratedMessage.class` under `target/classes`.
- `java -cp target/classes org.example.App` prints **`Hello from generated sources`**.
- `mvn clean package` creates `target/source-phases-demo-1.0.0.jar` containing both classes; `java -cp target/source-phases-demo-1.0.0.jar org.example.App` runs successfully.
- Able to delete `target` and rebuild to regenerate all sources from tracked inputs/configs without manually copying `.java` files.

**Official references:**

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Maven AntRun Plugin 3.1.0 — Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/usage.html)
- [Build Helper Maven Plugin — add-source](https://www.mojohaus.org/build-helper-maven-plugin/add-source-mojo.html)
- [Maven Compiler Plugin — Compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
