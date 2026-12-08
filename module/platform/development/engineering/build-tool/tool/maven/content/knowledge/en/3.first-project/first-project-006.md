# Inspecting target Contents and Running Packaged Maven Artifacts

## 1. Goal and Concepts to Distinguish

After finishing your first Java project with Maven, you should verify **what files Maven produced**, **what the artifact contains**, and **how to run it from the terminal**, rather than stopping at the `BUILD SUCCESS` line. This practice lesson follows the flow: clean build → inspect `target/` → inspect JAR and manifest → run the application → troubleshoot errors.

- **`target/`:** Maven's default output directory, located alongside the module's `pom.xml`.
- **`target/classes/`:** holds compiled `.class` bytecode from `src/main/java` and resources copied from `src/main/resources`.
- **Artifact:** the output of the `package` phase; with `<packaging>jar</packaging>`, it is normally a `.jar` file in `target/`. A `war` project typically produces `.war`; `pom` packaging does not produce a JAR by default.
- **Manifest:** the `META-INF/MANIFEST.MF` file inside a JAR, which can declare `Main-Class` so `java -jar` knows which class holds `main`.
- **Thin JAR vs. fat JAR:** a standard Maven JAR contains the project's own classes and resources without bundling all dependencies inside; a fat/uber JAR is an extended package used when an application relies on external libraries.

The examples use **JDK 17+**, Maven 3.x, and standard Java, with no external dependencies. The `mvn`, `java`, and `jar` commands work across Windows, Linux, and macOS as long as JDK and Maven are installed and on `PATH`. Directory-listing commands are shown separately per operating system.

## 2. Building the Right Phase to Produce an Artifact

Open a terminal **in the directory containing `pom.xml`**; check the tools and build:

~~~bash
java -version
javac -version
mvn -version
mvn clean package
~~~

`clean` belongs to the clean lifecycle and normally deletes the old `target/` directory. `package` runs the default lifecycle up to the packaging phase: processing resources, compiling code, compiling/running tests if configured, and packaging. Running `mvn package` does not automatically run `clean`; in this lesson, `mvn clean package` prevents confusion with leftover files from an earlier build.

In the log, look for `BUILD SUCCESS` and messages from the packaging plugin. If you see `BUILD FAILURE`, read the error cause in the failing phase/plugin before inspecting files in `target`; do not assume a fresh JAR was created. The first run may require network access for Maven to download plugins/dependencies.

With Maven `jar` packaging and a POM that does not override output naming, the standard naming convention is:

~~~text
target/<artifactId>-<version>.jar
~~~

For example, `artifactId=demo-artifact` and `version=1.0.0` produce `target/demo-artifact-1.0.0.jar`. Configuring `<build><finalName>...</finalName></build>` can change the filename. In a multi-module project, each module can have its own `target/` directory; identify the exact module producing the artifact.

**Do not confuse the phases:** `mvn compile` only goes far enough to create compiled output in `target/classes`; `mvn test` runs through the test phase without necessarily creating a JAR; `mvn package` performs packaging; `mvn install` additionally copies the artifact into your local Maven repository after completing earlier phases. You do not need `install` just to run a JAR from `target`.

## 3. Self-Check Example: A Complete Application JAR

To have consistent filenames, manifest, and stdout, use the following Java 17 example.

### 3.1. Project Structure Before Building

~~~text
demo-artifact/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── org/
        │       └── example/
        │           └── App.java
        └── resources/
            └── app.properties
~~~

Place `App.java` in the package directory corresponding to `package org.example;`. Placing `app.properties` at the root of `src/main/resources` causes it to be copied to the root of the classpath during `process-resources`.

### 3.2. Contents of `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>demo-artifact</artifactId>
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
                <version>3.16.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>org.example.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`groupId`/`artifactId`/`version` define the artifact coordinates. `maven.compiler.release=17` targets Java 17 (requires a build JDK supporting release 17). The Compiler Plugin compiles Java; the JAR Plugin packages the archive and writes `Main-Class: org.example.App` into the manifest. Pinning plugin versions makes builds more consistent across machines; the versions in this example are released versions, not a mandate that every project use those exact numbers.

### 3.3. Contents of `src/main/java/org/example/App.java`

~~~java
package org.example;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public class App {
    public static void main(String[] args) throws IOException {
        try (InputStream stream =
                     App.class.getResourceAsStream("/app.properties")) {
            if (stream == null) {
                throw new IllegalStateException("Missing app.properties");
            }

            Properties properties = new Properties();
            properties.load(stream);
            System.out.println(properties.getProperty("message"));
        }
    }
}
~~~

The application reads the resource from the **classpath**, so when `app.properties` is inside the JAR, the program still locates it regardless of the current working directory. `try-with-resources` closes the stream; the `null` check makes a missing resource fail clearly.

### 3.4. Contents of `src/main/resources/app.properties`

~~~properties
message=Hello from packaged JAR!
~~~

### 3.5. Build and Run

From the `demo-artifact/` root:

~~~bash
mvn clean package
java -jar target/demo-artifact-1.0.0.jar
~~~

Expected **stdout from the application** on success:

~~~text
Hello from packaged JAR!
~~~

Maven's build logs vary by version and environment, so do not treat them as fixed program stdout. `java -jar` uses the `Main-Class` configured in the manifest. On Windows, `/` in the relative path above is still accepted by Java and Maven; you may also write `target\demo-artifact-1.0.0.jar`.

If a project provides a Maven Wrapper, run `./mvnw clean package` on Linux/macOS or `.\mvnw.cmd clean package` in Windows PowerShell to use the project-configured Maven version. The wrapper does not replace the need for an appropriate JDK.

## 4. Analyzing the `target/` Structure

After a successful build, typical items look like:

~~~text
target/
├── classes/
│   ├── app.properties
│   └── org/
│       └── example/
│           └── App.class
├── maven-archiver/
│   └── pom.properties
├── maven-status/                  # may contain compile metadata
└── demo-artifact-1.0.0.jar        # packaged artifact
~~~

Maven may also generate `generated-sources/`, `test-classes/`, `surefire-reports/`, or other directories depending on plugins and tests. This tree shows **the key items to understand**, not a guarantee that every machine has the exact same directory list.

| Path | Origin / Meaning | What to Verify |
| --- | --- | --- |
| `target/classes/org/example/App.class` | Compiled bytecode of `App.java` | Are the package and class name right? |
| `target/classes/app.properties` | Resource from `src/main/resources` | Are the resources the program expects present? |
| `target/demo-artifact-1.0.0.jar` | Artifact of the `package` phase | Does it exist, is it non-empty, and can it be opened? |
| `target/maven-archiver/` | Maven metadata used when packaging the archive | This is not an executable file |
| `target/test-classes/` | Test classes/resources if tests were compiled | Absent if the example has no tests |
| `target/surefire-reports/` | Surefire unit test results when tests ran | Inspect `.txt` and `.xml` if generated |
| `target/generated-sources/`, `target/maven-status/` | Auxiliary files from plugins | Not the main deliverable artifact |

Viewing outputs on **Linux/macOS (Bash/Zsh)**:

~~~bash
ls -la target
ls -R target/classes
ls -lh target/demo-artifact-1.0.0.jar
~~~

On **Windows PowerShell**:

~~~powershell
Get-ChildItem .\target
Get-ChildItem .\target\classes -Recurse
Get-Item .\target\demo-artifact-1.0.0.jar
~~~

On **Windows Command Prompt**:

~~~bat
dir target
dir target\classes /s
dir target\demo-artifact-1.0.0.jar
~~~

If only `target/classes` exists without a `.jar`, you likely only ran `compile`. If `target` does not exist at all, check the directory of `pom.xml` and the build status. If multiple `.jar` files exist (for example, from a shade plugin or framework plugin), inspect the packaging logs and plugin configuration to select the right artifact.

## 5. Inspecting Files *Inside* the JAR and the Manifest

A JAR is a ZIP-compatible archive. The JDK provides `jar tf` to list entries without extracting. Across all three operating systems:

~~~bash
jar tf target/demo-artifact-1.0.0.jar
~~~

In the list, look for at least:

~~~text
META-INF/
META-INF/MANIFEST.MF
org/example/App.class
app.properties
~~~

Entry order and other metadata can vary. `App.java` is normally absent from a regular application JAR: here Maven packages `.class` files, resources, and metadata, not Java source code by default.

To read the manifest on **Linux/macOS** if `unzip` is available:

~~~bash
unzip -p target/demo-artifact-1.0.0.jar META-INF/MANIFEST.MF
~~~

Inside the contents, look for the line:

~~~text
Main-Class: org.example.App
~~~

The JAR Plugin's `mainClass` setting generated this line. `Main-Class` takes the **fully qualified class name** (`org.example.App`), not a file path like `App.java`, `App.class`, or the artifact name. If omitted, `java -jar` fails with `no main manifest attribute` even though the JAR was built successfully.

On **Windows**, besides `jar tf`, you can extract just the manifest into an inspection directory to read in PowerShell:

~~~powershell
New-Item -ItemType Directory -Force .\manifest-check | Out-Null
Set-Location .\manifest-check
jar xf ..\target\demo-artifact-1.0.0.jar META-INF/MANIFEST.MF
Get-Content .\META-INF\MANIFEST.MF
Set-Location ..
~~~

`manifest-check` is a manual inspection directory, not a default part of `target`. The `jar` tool comes with the JDK; if the terminal cannot find the command, check your JDK installation and `PATH`.

## 6. Using `java -jar`, `java -cp`, and `target/classes` for the Right Purpose

### 6.1. `java -jar`: Running via the Manifest

~~~bash
java -jar target/demo-artifact-1.0.0.jar
~~~

The JVM opens the archive, reads `META-INF/MANIFEST.MF`, retrieves `Main-Class`, and invokes `public static void main(String[] args)`. With the example above, the output is `Hello from packaged JAR!`. A JAR **without a `Main-Class`** can still be a valid library: not every JAR artifact is meant to be run with `java -jar`.

### 6.2. `java -cp`: Specifying the Main Class Explicitly

~~~bash
java -cp target/demo-artifact-1.0.0.jar org.example.App
~~~

This command also prints:

~~~text
Hello from packaged JAR!
~~~

`-cp` (or `-classpath`) tells the JVM where to search for classes and resources, while `org.example.App` specifies the main class. No `Main-Class` entry is required in the manifest. Because the example only uses the JDK, a single JAR on the classpath suffices.

### 6.3. Running from Compiled Output for Comparison

~~~bash
mvn compile
java -cp target/classes org.example.App
~~~

This runs **unpackaged** bytecode and resources, which is helpful for comparing outputs before and after packaging. It **does not prove the JAR contains all required files**, so always inspect with `jar tf` and run the JAR itself after `mvn package`.

### 6.4. What If the Application Has Library Dependencies?

The Maven JAR Plugin normally produces a **thin JAR**: it contains the project's own code and resources without bundling every dependency into the archive. This lesson's example runs because it uses only JDK classes. Once external runtime libraries are added, the build may report `BUILD SUCCESS` while `java -jar` throws `NoClassDefFoundError`.

Appropriate solutions depend on the project: distribute dependencies alongside the JAR and configure a valid classpath/manifest; use the Maven Shade Plugin (or a corresponding packaging plugin) to build a *fat/uber JAR* containing dependencies; or use a framework-specific launcher (such as Spring Boot repackaging). Never assume every `.jar` file is a fat JAR.

Do not write `java -jar app.jar -cp library.jar` expecting the Java launcher to add libraries: after `-jar`, everything following the JAR path is passed as application arguments. When specifying multiple libraries with `java -cp`, the classpath separator is `;` on Windows and `:` on Linux/macOS; every required library must be present on the classpath or handled via manifest/packaging accordingly.

## 7. Artifact Verification Checklist Before Handoff

1. **Right place:** you are in the directory/module containing the `pom.xml` you intend to build.
2. **Build passed:** `mvn clean package` returned `BUILD SUCCESS`; if tests exist, confirm tests actually ran and passed.
3. **Right file:** `target/demo-artifact-1.0.0.jar` exists, is non-empty, and matches the actual artifact coordinates/output name.
4. **Right contents:** `jar tf` shows `org/example/App.class`, `app.properties`, and `META-INF/MANIFEST.MF`.
5. **Right entry point:** the manifest contains `Main-Class: org.example.App` if the artifact must be runnable via `java -jar`.
6. **Right runtime:** `java -version` on the target machine is 17+, matching `maven.compiler.release`.
7. **Runs cleanly:** `java -jar ...` prints the exact `Hello from packaged JAR!` output and exits normally.
8. **Right dependencies:** if external libraries are used, confirm they are distributed/packaged and present on the runtime classpath.

When handing off an artifact to another machine, verify file provenance and checksums/signatures per team policy. Never run a JAR from an untrusted source just to see whether it works.

## 8. Common Errors

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| No `target/` directory | Maven ran in the wrong directory or the build failed | Run from the module containing `pom.xml`, execute `mvn clean package`, and read the log |
| `.class` files exist but no JAR | Only `mvn compile` ran, packaging is different, or build stopped early | Run up to `package`; check `packaging`, `finalName`, and logs |
| `Unable to access jarfile` | Wrong JAR name/path or file does not exist | List `target`; use the actual path and quote paths containing spaces |
| `no main manifest attribute` | JAR lacks `Main-Class` | Inspect manifest; configure JAR Plugin and rebuild, or run `java -cp ... MainClass` |
| `Could not find or load main class` | Wrong package/class name or class missing from classpath | Compare class name against `jar tf`; pass `org.example.App` instead of just `App` |
| `NoClassDefFoundError` | Missing dependency or class at runtime | Check the JAR, accompanying libraries, manifest, and packaging strategy |
| `UnsupportedClassVersionError` | Java runtime is older than the compiled release target | Compare `mvn -version`, `java -version`, and `maven.compiler.release`; use a newer runtime |
| `Invalid or corrupt jarfile` | Broken/corrupted archive, incomplete transfer, or unfinished build | Test with `jar tf`, run a clean build, or re-download and verify checksums |
| `Missing app.properties` | Resource not copied into archive or wrong resource path | Verify `src/main/resources/app.properties`, `target/classes/app.properties`, and JAR entries |
| Works in IDE but fails via `java -jar` | IDE supplies extra classpath/dependencies/configuration | Check manifest, dependencies, and Java version outside the IDE |
| No `surefire-reports` visible | Project has no tests, tests were skipped, or test plugin did not run | Check `test` phase logs and plugin config; never claim tests passed without evidence |

On `BUILD FAILURE`, inspect the plugin/phase right before the error to distinguish compile, unit test, package, or dependency download failures. You can run `mvn -e clean package` for stack traces when needed; `mvn -X` provides detailed debug logging. Do not default to `-DskipTests` to bypass test failures: `-DskipTests` usually skips test execution while still compiling tests; `-Dmaven.test.skip=true` can skip both compilation and execution. These flags are only for investigation, never a substitute for passing tests on sign-off.

## 9. What `BUILD SUCCESS` Does Not Prove

`BUILD SUCCESS` means Maven completed the triggered goals/phases without a build-stopping error. It does not by itself prove the JAR has a main class, runtime dependencies are bundled, the application runs on the target machine's Java version, or runtime behavior is correct. Standard verification flow for the example:

~~~text
pom.xml + src/main/java + src/main/resources
                     |
                     v
            mvn clean package
                     |
                     v
      target/classes + target/*.jar
                     |
                     v
    jar tf <artifact>.jar + inspect manifest
                     |
                     v
         java -jar <artifact>.jar
                     |
                     v
       verify stdout and exit status
~~~

For the sample project, full evidence of success is: `target/demo-artifact-1.0.0.jar` exists, the archive contains `App.class` and `app.properties`, the manifest declares `Main-Class: org.example.App`, and `java -jar` prints `Hello from packaged JAR!` accurately. For larger projects, extend checks to include tests, dependencies, environment config, and the actual packaging type.

**Official references:** [Maven Getting Started](https://maven.apache.org/guides/getting-started/) · [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) · [Maven Java Version](https://maven.apache.org/guides/mini/guide-java-target.html) · [Maven JAR Plugin — Manifest](https://maven.apache.org/plugins/maven-jar-plugin/examples/manifest-customization.html) · [Maven Archiver — Classpath/Main-Class](https://maven.apache.org/shared/maven-archiver/examples/classpath.html).
