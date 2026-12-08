# prepare-package, package, and Produced Artifacts in Maven

In Maven's **default build lifecycle**, `prepare-package` and `package` are two consecutive *phases* with different responsibilities. `prepare-package` is intended for preparation steps immediately before packaging; `package` is the point where the packaging plugin normally produces a distributable artifact such as a JAR, WAR, or EAR. To know what files a command actually creates, you must also consider `<packaging>`, the plugin goals bound to the phases, and the project's actual configuration.

For example:

```bash
mvn clean prepare-package
mvn clean package
```

Both commands run the phases preceding the target phase, including compilation and unit tests for standard JAR packaging. However, with default `jar` packaging, **the first command does not automatically create the main JAR**, whereas the second runs the `jar:jar` goal at `package` and normally produces `target/<artifactId>-<version>.jar`.

## 1. Distinguishing Phase, Goal, and Artifact

| Term | Meaning | Example |
| --- | --- | --- |
| **Lifecycle** | Sequence of phases defining build progression | `default`, `clean`, `site` |
| **Phase** | Milestone in a lifecycle; does not itself describe the exact code executed | `compile`, `test`, `prepare-package`, `package` |
| **Plugin** | Extension component providing build tasks | `maven-resources-plugin`, `maven-jar-plugin` |
| **Goal** | Specific task of a plugin, which can be bound to a phase | `resources:copy-resources`, `jar:jar` |
| **Execution** | Configuration invoking a goal at a designated phase | `<execution><phase>prepare-package</phase>...` |
| **Artifact** | Maven product identified by coordinates and other attributes | `vn.example:packaging-demo:1.0.0`, the project's JAR |

**A phase is not a plugin name or filename.** When typing `mvn package`, Maven runs all necessary phases from the start of the **default lifecycle** up to `package`, while executing the plugin goals bound to those phases. A phase with no goals bound to it can pass without executing any dedicated task.

The **main artifact** is the object Maven manages so it can be installed into the local repository or published. It typically has `groupId`, `artifactId`, `version`, and `packaging/type`; the physical packaged product depends on the packaging type. Extra files created by plugins may be **attached artifacts** with classifiers, or merely supporting files in `target` that Maven has not attached. Not every file in `target` is a published artifact.

## 2. Exact Position of prepare-package and package

The abbreviated sequence of the default lifecycle for a `<packaging>jar</packaging>` project is typically:

```text
validate
   |
process-resources   -- resources:resources
   |
compile             -- compiler:compile
   |
process-test-resources
   |
test-compile        -- compiler:testCompile
   |
test                -- surefire:test
   |
prepare-package     -- runs preparation goals bound by project/plugins
   |
package             -- jar:jar
   |
pre-integration-test / integration-test / post-integration-test
   |
verify
   |
install
   |
deploy
```

This is an **abbreviated diagram**: between milestones there are additional phases such as `initialize`, `generate-sources`, `process-sources`, `process-classes`, `generate-test-sources`, `process-test-sources`, `generate-test-resources`, and `process-test-classes`. The displayed goals are typical bindings of JAR packaging; projects can add or alter executions via POM, plugins, and profiles.

Several easily confused points:

- Calling `mvn prepare-package` **does run** preceding phases in the default lifecycle (including `test` if bound), yet **does not automatically run** the subsequent `package` phase.
- Calling `mvn package` **does run** `prepare-package` before reaching `package`; there is no need to type `prepare-package` additionally on the CLI.
- `clean` belongs to a **separate clean lifecycle**. `mvn clean package` means running the `clean` phase and then running the default lifecycle up to `package`, rather than `clean` being a phase right before `prepare-package`.
- `install` and `deploy` **come after** `package`: `mvn package` does not automatically install artifacts into `~/.m2/repository` or publish to a remote repository.
- `verify` comes after `package`, dedicated to additional checks including integration tests when configured by the project; `package` normally covers only unit tests and packaging, not meaning all integration tests are complete.

## 3. prepare-package: Preparing Data for Packaging

According to the Maven Lifecycle Reference, `prepare-package` is for **operations necessary to prepare a package before the actual packaging**, often leaving a processed but unpackaged version of the contents. For standard JAR projects, Maven does not bind a default goal to this phase. Therefore, if the POM has no suitable execution, running `mvn prepare-package` may only run tasks in earlier phases like compile/test without producing extra files at the `prepare-package` phase itself.

Tasks commonly bound to `prepare-package` as needed:

- Copying configuration/metadata files that will live inside the JAR or WAR.
- Generating or updating build info in `target/classes`, which is the directory JAR plugin takes contents from.
- Preparing a staging/unpacked directory for the packaging plugin.
- Combining previously generated resources and performing final processing right before packaging.

**Goals must be placed at the right time.** If unit tests need to read a file created before testing, `prepare-package` is too late because `test` has already run. In that case use `generate-resources`, `process-resources`, or an appropriately earlier phase. Conversely, if the goal is editing/copying already-built resources right before packaging, `prepare-package` is the sensible spot.

Example configuring **a goal** `resources:copy-resources` to run at `prepare-package` (this is an XML snippet placed inside `<build><plugins>` of a POM):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>copy-extra-file-before-package</id>
            <phase>prepare-package</phase>
            <goals>
                <goal>copy-resources</goal>
            </goals>
            <configuration>
                <outputDirectory>${project.build.outputDirectory}</outputDirectory>
                <resources>
                    <resource>
                        <directory>${project.basedir}/src/package-resources</directory>
                        <filtering>false</filtering>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

For a standard Maven Java project, `project.build.outputDirectory` defaults to `target/classes`. The configuration above copies files from `src/package-resources` here **after tests, before the JAR packaging goal**. `<id>` only identifies the execution; `<phase>` determines timing, while `<goal>copy-resources</goal>` is the actual operation performed.

If `<phase>prepare-package</phase>` is omitted or another goal is declared, you cannot guess which milestone it runs at solely from the plugin name. Check the execution configuration and each goal's default phase metadata.

## 4. package: Creating the Distributable Artifact per Packaging Type

`package` is the phase that packages built code into a distributable artifact. Maven chooses default goals based on `<packaging>` and the lifecycle mappings of that project type.

| `<packaging>` | Typical Packaging Goal | Commonly Seen Main Artifact |
| --- | --- | --- |
| `jar` (default if omitted) | `maven-jar-plugin:jar` | `target/<artifactId>-<version>.jar` |
| `war` | `maven-war-plugin:war` | `target/<artifactId>-<version>.war` |
| `ear` | `maven-ear-plugin:ear` | `target/<artifactId>-<version>.ear` |
| `pom` | No default binary packaging goal at `package` | POM is metadata artifact; no JAR from default packaging |
| `maven-plugin` | Goal creating JAR plus plugin metadata | JAR implementing a Maven plugin |

Example packaging declaration:

```xml
<groupId>vn.example</groupId>
<artifactId>my-library</artifactId>
<version>1.2.3</version>
<packaging>jar</packaging>
```

Without custom filenames or special plugins, the main result is `target/my-library-1.2.3.jar`. The default build directory path is `target` (equivalent to `${project.build.directory}`). The default filename usually comes from `${project.build.finalName}`, defaulting to `${project.artifactId}-${project.version}`. Projects may change `<finalName>`, output directory, WAR/JAR plugin config, or add repackage steps, so do not always infer the filename by concatenating coordinates.

**Things Maven does not automatically do at `package`:**

- Does not automatically download all runtime dependencies and embed them into the JAR. A standard JAR contains the project's own code/resources; to build a **fat/uber JAR** you may need Shade/Assembly plugins or a corresponding repackaging step.
- Does not automatically add `Main-Class` so it can run with `java -jar`. A suitable manifest is needed, and if the project has runtime dependencies, classpath/dependency handling is required.
- Does not automatically install the artifact into the local repository; that is `install`.
- Does not automatically publish the artifact to Maven Central or a company repository; that is `deploy`.
- Does not guarantee creating only **one** file: additional plugins may create a source JAR, test JAR, shaded JAR, checksums, or temporary files; only artifacts properly associated/attached to the project participate in Maven's install/deploy mechanism.

## 5. Runnable Java 17 Example: Prepare Resources Then Create JAR

Objective: observe `prepare-package` copying a text file into `target/classes`, and `package` creating a JAR containing the Java class and this file.

### 5.1. Project Structure

```text
packaging-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── vn/example/packaging/App.java
    └── package-resources/
        └── build-note.txt
```

`src/package-resources` is a directory **custom-named for this example**; it is not Maven's default `src/main/resources`. Therefore, the `copy-resources` goal is used to place the resource where JAR plugin packages from.

Contents of `src/package-resources/build-note.txt`, saved in UTF-8:

```text
Chuẩn bị ở prepare-package
```

Contents of `src/main/java/vn/example/packaging/App.java`:

```java
package vn.example.packaging;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class App {
    public static void main(String[] args) throws IOException {
        try (InputStream in = App.class.getResourceAsStream("/build-note.txt")) {
            if (in == null) {
                throw new IllegalStateException("Không tìm thấy build-note.txt");
            }
            String note = new String(in.readAllBytes(), StandardCharsets.UTF_8).strip();
            System.out.println(note);
        }
    }
}
```

The program looks for `build-note.txt` right at the **classpath root**. In a valid JAR, the file will be at path `build-note.txt`, and the class at `vn/example/packaging/App.class`. `InputStream.readAllBytes()` and `String.strip()` work on Java 17; try-with-resources closes the stream automatically.

### 5.2. Complete POM

Contents of `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>packaging-demo</artifactId>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <executions>
                    <execution>
                        <id>copy-build-note</id>
                        <phase>prepare-package</phase>
                        <goals>
                            <goal>copy-resources</goal>
                        </goals>
                        <configuration>
                            <outputDirectory>${project.build.outputDirectory}</outputDirectory>
                            <resources>
                                <resource>
                                    <directory>${project.basedir}/src/package-resources</directory>
                                    <filtering>false</filtering>
                                </resource>
                            </resources>
                        </configuration>
                    </execution>
                </executions>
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
```

The POM uses POM model `4.0.0`, JDK 17, and pins versions of key plugins so the example depends less on environment defaults. Requires Maven installed or a valid Maven Wrapper, JDK 17+, and ability to download plugins/dependencies on the first run.

Only the three files mentioned (POM, Java class, build-note.txt) are needed to reproduce copying and then packaging. The example has no unit tests; Maven still traverses the `test` phase per the lifecycle.

### 5.3. Run Up to prepare-package

In the `packaging-demo` directory:

```bash
mvn -B clean prepare-package
```

After a **successful build that was cleaned beforehand**, the target directory typically contains:

```text
target/
└── classes/
    ├── build-note.txt
    └── vn/example/packaging/App.class
```

In this run, phases through `test` have occurred, `resources:copy-resources` copied `build-note.txt` into `target/classes`, yet the `package` phase's `jar:jar` binding **has not run**. Hence **the main JAR `target/packaging-demo-1.0.0.jar` has not been created by this new build**. Without `clean`, if an old JAR existed in `target`, its presence would not prove `prepare-package` created the JAR.

You can inspect the files:

```bash
# Linux/macOS
ls -l target/classes/build-note.txt
ls -l target/classes/vn/example/packaging/App.class
```

```powershell
# Windows PowerShell
Get-Item target/classes/build-note.txt
Get-Item target/classes/vn/example/packaging/App.class
```

### 5.4. Run Up to package and Inspect the Artifact

Continuing in the same directory:

```bash
mvn -B package
jar tf target/packaging-demo-1.0.0.jar
java -cp target/packaging-demo-1.0.0.jar vn.example.packaging.App
```

In this run `mvn package` re-runs required phases up to `package` (Maven may leverage already-built outputs) and finally runs `jar:jar`. `jar tf` lists JAR contents; among them you should find at least:

```text
build-note.txt
vn/example/packaging/App.class
```

These are **two items to verify**, not the entire stdout or exact entry order of `jar tf`. The JAR also contains metadata such as `META-INF`.

The `java -cp ... vn.example.packaging.App` command has exact stdout:

```text
Chuẩn bị ở prepare-package
```

This result proves the file prepared at `prepare-package` was packaged into the JAR at `package` and the program can read it via the classpath. The example JAR does not configure manifest `Main-Class`, so **the command above cannot automatically be replaced with `java -jar target/packaging-demo-1.0.0.jar`**.

On Windows PowerShell, the Maven and JDK commands are analogous:

```powershell
mvn.cmd -B clean prepare-package
mvn.cmd -B package
jar.exe tf target/packaging-demo-1.0.0.jar
java.exe -cp target/packaging-demo-1.0.0.jar vn.example.packaging.App
```

If using Maven Wrapper, replace `mvn` with `./mvnw` on Linux/macOS or `mvn.cmd` with `.\mvnw.cmd` on Windows. The `mvnw`/`mvnw.cmd` files must actually exist in the project; this example only describes the three minimal files when Maven is already installed.

## 6. When Does the Artifact Appear, and Where Does It Live?

For the example POM, the difference can be observed in this table:

| Command Run from Clean State | Typical Outputs | Main JAR Exists? |
| --- | --- | --- |
| `mvn clean compile` | `target/classes/.../App.class` | Not yet |
| `mvn clean test` | Classes, test outputs if tests exist | Not yet |
| `mvn clean prepare-package` | Classes plus `target/classes/build-note.txt` | Not yet |
| `mvn clean package` | Outputs above plus `target/packaging-demo-1.0.0.jar` | **Yes** |
| `mvn clean verify` | JAR plus verification results depending on config | **Yes** |
| `mvn clean install` | JAR and artifact installed into local repository | **Yes** |

The rows describe **the JAR packaging example and declared bindings**, not a promise for all packaging types. If you bind a goal creating a ZIP at `prepare-package`, it might create a ZIP file earlier; that does not mean the main packaging goal at `package` ran. Conversely, with `<packaging>pom</packaging>`, `mvn package` creates no main JAR by default.

### 6.1. target/classes vs. JAR

- `target/classes`: **unpacked** form holding classes/resources for other build tools to process.
- `target/packaging-demo-1.0.0.jar`: ZIP/JAR file holding packaged classes/resources and metadata.
- `~/.m2/repository/vn/example/packaging-demo/1.0.0/...`: artifact **installed** after `mvn install`, typically including the corresponding POM and JAR, not yet present after `mvn package` alone.

From Maven's perspective, the main artifact is managed by coordinates `vn.example:packaging-demo:1.0.0`. Files in `target` are workspace build products; `install`/`deploy` use the artifact attached to the project by the package stage.

### 6.2. finalName, classifier, and attached artifacts

Example:

```xml
<build>
    <finalName>release-app</finalName>
</build>
```

When placed inside the example JAR POM, the filename in `target` usually becomes `release-app.jar`. However, the **coordinates** remain `vn.example:packaging-demo:1.0.0`. When the artifact is installed/published, Maven repositories follow coordinate-based artifact naming rules; `finalName` does not change `artifactId` or `version`.

If you additionally configure `maven-source-plugin` to create a source JAR or `maven-javadoc-plugin` to create a documentation JAR, Maven can **attach** artifacts carrying classifiers such as `sources` and `javadoc`. These differ from the main JAR. An arbitrary file created in `target` will not automatically be installed/deployed by Maven unless attached by a plugin using the proper mechanism.

### 6.3. Multi-Module and POM Packaging

A project with root POM `<packaging>pom</packaging>` and `<modules>`:

```xml
<packaging>pom</packaging>
<modules>
    <module>api</module>
    <module>service</module>
</modules>
```

This is a **POM snippet**, not a standalone XML document. `mvn package` at the root normally runs a reactor covering the selected modules. Root packaging `pom` produces no main JAR by default; modules `api`/`service` may produce their own JARs/WARs if their packaging and configuration call for it. Not finding `target/root.jar` does not mean the reactor failed packaging.

## 7. Binding Goals to Phases Properly

There are two sources of goals executed when running `mvn package`:

1. **Default goals by packaging**: e.g., JAR binds `resources:resources` at `process-resources`, `compiler:compile` at `compile`, `surefire:test` at `test`, and `jar:jar` at `package`.
2. **Goals added by POM/profile/plugins** via `<executions>`: e.g., `resources:copy-resources` at `prepare-package`.

When declaring an execution:

```xml
<execution>
    <id>prepare-before-jar</id>
    <phase>prepare-package</phase>
    <goals>
        <goal>copy-resources</goal>
    </goals>
</execution>
```

This snippet needs to sit inside a `<plugin>` supporting the `copy-resources` goal and have required configuration (like `outputDirectory`, `resources`). An `<execution>` without sufficient plugin/goal context cannot operate standalone. `<id>` helps Maven and POM inheritance identify executions when merging/overlapping configs.

**Execution order:** Maven follows phase order. When multiple goals bind to the same phase, order may depend on lifecycle bindings, declaration order, and execution tuning. For goals in the same phase, do not rely on a plugin's name appearing earlier in logs across all versions; check effective POM and actual logs, and place dependent steps in appropriate phases whenever possible.

**Avoid invoking the packaging goal directly in place of the lifecycle:**

```bash
mvn jar:jar
```

This command invokes a JAR Plugin goal directly and does not automatically execute the full `compile → test → prepare-package` sequence like `mvn package`. If `target/classes` does not exist yet, the JAR may lack classes/resources or the goal may fail. To obtain a reliable build artifact, prefer:

```bash
mvn clean package
```

If there is a need to run a goal standalone, clearly understand its preconditions and existing outputs.

## 8. Inspecting via Maven Commands and Logs

Useful commands when unsure which plugin runs at which phase:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
mvn -B clean prepare-package
mvn -B package
```

`help:effective-pom` is a goal of Maven Help Plugin; it generates the merged POM from parent, profiles, defaults, and inherited configuration. If Help Plugin is not cached or the network is blocked, this command can fail due to plugin resolution, not because the lifecycle structure is wrong.

In the log, look for goals named like:

```text
--- resources:3.3.1:copy-resources (copy-build-note) @ packaging-demo ---
--- jar:3.4.2:jar (default-jar) @ packaging-demo ---
```

These are **illustrative log samples**, not promising exact wording, formatting, or positions across all Maven/plugin versions. The key thing is observing `copy-resources` running at `prepare-package` **before** `jar:jar` at `package`.

Practical verification should not rely solely on logs:

- Before `package`: check `target/classes/build-note.txt` and `target/classes/vn/example/packaging/App.class`.
- After `package`: check that `target/packaging-demo-1.0.0.jar` exists, and inspect `jar tf` for both class and resource.
- Run Java via `java -cp` to prove the resource can be loaded from the artifact.
- If the project also runs Shade/Repackage or additional goals, identify which artifacts they create/modify/attach before concluding which file is final.

## 9. Common Errors and Resolutions

| Misconception / Error | Cause | Resolution |
| --- | --- | --- |
| “`mvn prepare-package` must create a JAR.” | Default JAR packaging goal sits at `package` | Run `mvn package`; check actual executions |
| “`mvn package` skips prepare-package.” | Maven runs phases sequentially up to the invoked milestone | Bind preparation goal at `<phase>prepare-package</phase>` |
| Ran `prepare-package` and saw an old JAR | File from a previous build remained in `target` | Use `mvn clean prepare-package` when comparing |
| File added before package is missing from JAR | Copied to wrong directory, phase too late, excluded, or overwritten by plugin | Check `target/classes` and JAR/WAR plugin config |
| Unit tests cannot read file generated in prepare-package | The `test` phase runs before `prepare-package` | Generate the file in an earlier phase if tests need it |
| Typed `mvn jar:jar` on a clean project and JAR lacks classes | Direct goal invocation skips compile/test | Run `mvn package` |
| `target` has JAR yet `~/.m2/repository` does not | `package` does not install the artifact | Run `mvn install` if local install is actually needed |
| JAR fails to run with `java -jar` | Missing `Main-Class` or runtime classpath | Configure manifest, dependency strategy; try `java -cp` |
| Build succeeds yet no JAR at root | Root packaging is `pom`, or customized output/finalName | Check modules/packaging, target files, and effective POM |
| Multiple JARs in `target` | Source/test/shade/spring-boot plugins create or attach extra artifacts | Distinguish main artifact, classifier, and attached artifacts |

### Quick Check Question

**Scenario:** a `jar` POM declares `resources:copy-resources` at `prepare-package` and uses the default `jar:jar` at `package`. If running `mvn clean prepare-package` and then `mvn package`, what can be expected after each command?

**Answer:** after the first command, code has compiled and prepared resources exist in the output directory, yet there is no new JAR because the `package` phase has not run. After the second command, Maven runs phases up to `package`, and `jar:jar` packages classes/resources into the main JAR. If the project has other bound plugins/goals, examine them to know the full output.

## Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Lifecycle Reference and built-in bindings](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html#lifecycle-reference)
- [Apache Maven Resources Plugin — Copy Resources](https://maven.apache.org/plugins/maven-resources-plugin/examples/copy-resources.html)
- [Apache Maven JAR Plugin — Usage](https://maven.apache.org/plugins/maven-jar-plugin/usage.html)
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
