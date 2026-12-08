# Packaging and Running Artifacts Independently of the IDE

A Java application that runs inside IntelliJ IDEA, Eclipse, or VS Code will not necessarily run when moved to another machine. An IDE may automatically pick the main class, add libraries to the classpath, set the working directory, pass VM options, load environment variables, and use a privately configured JDK. When packaging for distribution, that information must be expressed in the artifact, distribution, or launch command.

The goal of this exercise is to build an artifact with Maven or Gradle, determine how the artifact carries its dependencies, and then run it using a Java command in the terminal without relying on an IDE. Common options include a plain JAR, an executable JAR with a manifest, a fat/uber JAR bundling dependencies, and a distribution containing the JAR, libraries, and launch scripts. Each type has its own advantages and limitations.

## 1. What Is an Artifact and Why Verify Outside the IDE?

An artifact is an output produced by a build for use or distribution. For Java applications, artifacts are typically:

- A JAR file containing the application's classes and resources.
- A fat JAR or uber JAR containing dependency classes as well.
- A ZIP/TAR distribution containing the JAR, libraries, scripts, and sample config files.
- A WAR or EAR for an application server environment.
- A native package or installer created by an appropriate packaging tool.
- A container image containing the runtime and application.

In this lesson, the focus is a Java application with a `main` entry point that can be run from a terminal.

When running from an IDE, the IDE often performs many tasks on behalf of the developer:

1. Compiles sources into classes.
2. Finds the selected main class in the Run Configuration.
3. Constructs the classpath from modules and dependencies.
4. Passes VM options and application arguments.
5. Sets the working directory.
6. Supplies environment variables.
7. Selects the JDK to run with.

When running an artifact independently, the necessary information must be packaged or explicitly passed in. Testing solely via the IDE's Run button does not prove the artifact is packaged properly.

## 2. Minimal Runnable Java Program

A Java application needs a suitable `main` method for the JVM to start execution:

~~~java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println("Application started");

        for (int i = 0; i < args.length; i++) {
            System.out.println("args[" + i + "]=" + args[i]);
        }
    }
}
~~~

The fully qualified class name is `com.example.app.Main`. This name will be written into the manifest or used in the `java` command with a classpath.

With Maven using the default layout:

~~~text
my-app/
  pom.xml
  src/
    main/
      java/
        com/example/app/Main.java
      resources/
    test/
      java/
~~~

With Gradle:

~~~text
my-app/
  settings.gradle.kts
  build.gradle.kts
  src/
    main/
      java/
        com/example/app/Main.java
      resources/
    test/
      java/
~~~

Sources in `src/main/java` are compiled; resources in `src/main/resources` are placed into outputs per default configuration. When packaging a JAR, classes and resources typically reside at the root of the archive following package paths.

## 3. What Does a Standard JAR Contain?

A JAR is a ZIP file with Java conventions. A standard application JAR typically contains:

~~~text
my-app.jar
  META-INF/
    MANIFEST.MF
  com/
    example/
      app/
        Main.class
  application.properties
  templates/
    welcome.html
~~~

A JAR normally contains the project's own classes/resources. It does not automatically contain external dependencies. If the application uses libraries like Jackson or a PostgreSQL JDBC driver, those JARs may reside separately in the dependency cache or a `lib` directory.

Therefore, distinguish:

- Standard JAR: contains project outputs.
- Executable JAR: has entry-point information so the JVM knows the main class.
- Fat/uber JAR: bundles dependencies into a single JAR.
- Distribution: contains the application JAR, separate dependencies, and launch scripts.

An executable JAR is not synonymous with a fat JAR. A JAR with `Main-Class` can still lack runtime dependencies.

## 4. Manifest and the Main-Class Attribute

A JAR can contain `META-INF/MANIFEST.MF`. The manifest is metadata for the archive. To run with `java -jar`, the manifest normally needs the `Main-Class` attribute:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
~~~

The main class name must be the fully qualified class name, without the `.class` extension and without using slashes instead of dots.

Run:

~~~bash
java -jar my-app.jar
~~~

The JVM reads `Main-Class` and invokes the `main` method. If passing arguments:

~~~bash
java -jar my-app.jar --mode report input.csv
~~~

Arguments after the JAR name are passed into `main`'s `args` array.

### 4.1. java -jar and the Classpath

The `java -jar` command uses the JAR's manifest as the entry point. Do not expect adding `-cp` or `-classpath` to the same command to append to the classpath as when running a main class directly; when using `-jar`, user classpaths are ignored per launcher rules.

If needing to specify the classpath on the command line, run the main class directly:

~~~bash
java -cp "app.jar:lib/*" com.example.app.Main
~~~

On Windows, the separator between classpath entries is a semicolon:

~~~powershell
java -cp "app.jar;lib/*" com.example.app.Main
~~~

On Linux/macOS, the classpath separator is a colon. The wildcard `lib/*` helps load JARs directly inside the `lib` directory; do not assume it recursively scans subdirectories.

### 4.2. Manifest Class-Path for Thin JARs

The manifest has a `Class-Path` attribute to point to supporting JARs:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Class-Path: lib/jackson-databind.jar lib/jackson-core.jar
~~~

Paths in `Class-Path` are resolved relative to the location of the JAR containing the manifest. They must point to files that actually exist and are accessible. For distributed applications, preserve the expected directory structure.

Manifest `Class-Path` is useful for thin JARs, though it must be updated when dependencies change. Build tools can generate this list from runtime dependencies.

## 5. Choosing the Right Packaging Type

| Type | Contents | How to Run | Key Considerations |
|---|---|---|---|
| Standard JAR | Project classes/resources | Needs classpath and main class | Does not include dependencies |
| Executable thin JAR | Project JAR and `Main-Class`; dependencies separate | `java -jar` if manifest `Class-Path` is right | Must preserve `lib` structure |
| Fat/uber JAR | Project and dependency classes/resources merged | `java -jar` | Possible resource, service, and signature conflicts |
| Application distribution | JAR, `lib`, scripts, and directory layout | Run script in `bin` | Multiple files, yet easy to operate |
| Container image | Application plus runtime and image config | Run container | Must manage image, runtime, and environment |

No single option is optimal for every application. A fat JAR is convenient when needing a single file to hand over. A distribution fits better when launch scripts, many dependencies, JVM settings, or explicit working directories are needed.

## 6. Preparing the Java Environment to Run Artifacts

The machine running the artifact needs a Java runtime compatible with the bytecode and libraries the application uses.

Check:

~~~bash
java -version
~~~

Check the compiler if building on that machine is needed:

~~~bash
javac -version
~~~

An application compiled with a newer JDK may fail to run on an older runtime. For example, class files built for Java 21 cannot run on Java 17. `UnsupportedClassVersionError` may appear.

With the Maven Compiler Plugin, use `release` to specify the target API/bytecode:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

With Gradle:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
~~~

The value `17` is only an example. Choose a version matching the runtime end users can install. Compiling with `--release` constrains Java APIs to the target version; it does not guarantee external dependencies are also compatible.

A JAR does not contain a JVM. If the target machine lacks a suitable runtime, you must require installing Java, package a dedicated runtime, or build a native application/package with an appropriate tool.

## 7. Packaging an Executable JAR with Maven

Maven creates a JAR in `target` by default when the project has `jar` packaging. You can configure the Maven JAR Plugin to write `Main-Class` into the manifest.

Example POM:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>my-app</artifactId>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>com.example.app.Main</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Build:

~~~bash
./mvnw clean package
~~~

On Windows if the project lacks a shell Maven Wrapper, use `mvnw.cmd`:

~~~powershell
.\mvnw.cmd clean package
~~~

The artifact normally resides at:

~~~text
target/my-app-1.0.0.jar
~~~

Run:

~~~bash
java -jar target/my-app-1.0.0.jar
~~~

This example creates an executable JAR with `Main-Class`. If the application has external dependencies, the JAR still cannot run until dependencies are added to the classpath or packaged together.

### 7.1. Thin JAR with Separate Dependencies

A distribution layout might be:

~~~text
app/
  my-app.jar
  lib/
    jackson-databind.jar
    jackson-core.jar
    jackson-annotations.jar
~~~

The application JAR can record `Class-Path` pointing to files in `lib`. The Maven JAR Plugin supports generating a manifest classpath from dependencies:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <archive>
            <manifest>
                <mainClass>com.example.app.Main</mainClass>
                <addClasspath>true</addClasspath>
                <classpathPrefix>lib/</classpathPrefix>
            </manifest>
        </archive>
    </configuration>
</plugin>
~~~

The configuration above creates a manifest `Class-Path` with the `lib/` prefix. It does not automatically ensure libraries were copied into `lib`; an additional step copying runtime dependencies or creating a distribution archive is needed. If the manifest points to `lib` yet that directory lacks files, the application will error when loading classes.

Another approach is running the main class with an explicit classpath:

~~~bash
java -cp "my-app.jar:lib/*" com.example.app.Main
~~~

On Windows:

~~~powershell
java -cp "my-app.jar;lib/*" com.example.app.Main
~~~

For applications distributed to users, a launch script is usually easier to manage than asking users to write classpaths manually.

## 8. Creating a Fat JAR with the Maven Shade Plugin

A fat JAR or uber JAR merges the application's classes and resources along with dependencies into one archive. When properly configured, users only need one file:

~~~bash
java -jar target/my-app-1.0.0-all.jar
~~~

The Maven Shade Plugin is a common choice:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.example.app.Main</mainClass>
                    </transformer>
                    <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
                </transformers>
                <shadedArtifactAttached>true</shadedArtifactAttached>
                <shadedClassifierName>all</shadedClassifierName>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Then:

~~~bash
./mvnw clean package
~~~

The plugin produces an artifact attached with the `all` classifier per the configuration above. The exact filename depends on `finalName` and project coordinates; inspect the `target` directory rather than guessing names.

### 8.1. Why Do Resources Need Handling When Merging JARs?

Merging JAR files is not as simple as extracting everything into one directory. Two dependencies may contain the same resource path. Some resources need format-aware merging, such as:

- `META-INF/services`: provider declarations for Java ServiceLoader.
- Framework configuration files.
- License/NOTICE files.
- Module metadata.
- Manifests.

If only keeping one file when multiple files share a name, providers or configurations of another dependency may be lost. The Shade Plugin's `ServicesResourceTransformer` merges service descriptor contents rather than keeping only one copy.

Specific frameworks or libraries may need additional transformers/filters. Read dependency and plugin documentation when a fat JAR behaves differently from running inside an IDE.

### 8.2. Dependency Signatures When Shading

When merging and altering JAR contents, original dependency digital signatures no longer accurately represent the merged contents. Do not copy old signature files verbatim and assume the fat JAR remains validly signed.

If releasing a shaded artifact, run a signing process on the final artifact after packaging finishes. Retain license/NOTICE metadata per dependency obligations and check distribution policies.

### 8.3. Class and Resource Conflicts

Two dependencies can contain the same class or resource. In that case, merge order and strategy can alter which class is loaded or which configuration file is used.

Ways to handle this:

- Remove unnecessary dependencies.
- Exclude unwanted transitive modules.
- Relocate packages when genuinely needed to avoid conflicts and after testing the impact.
- Configure transformers for resources needing merging.
- Inspect archive contents after shading.

Do not use a fat JAR to hide the dependency graph. You still need to know which libraries enter the artifact.

## 9. Packaging with the Gradle Application Plugin

The Gradle Application Plugin fits when wanting to distribute an application together with dependencies and launch scripts. It creates a distribution with `bin` and `lib` directories, and provides a `run` task for running the application during development.

Example `build.gradle.kts`:

~~~kotlin
plugins {
    application
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}

application {
    mainClass = "com.example.app.Main"
    applicationDefaultJvmArgs = listOf("-Dfile.encoding=UTF-8")
}
~~~

Build distribution:

~~~bash
./gradlew clean installDist
~~~

Gradle creates a structure similar to:

~~~text
build/install/my-app/
  bin/
    my-app
    my-app.bat
  lib/
    my-app-1.0.0.jar
    jackson-databind-2.17.2.jar
    jackson-core-2.x.jar
    ...
~~~

Run on Linux/macOS:

~~~bash
./build/install/my-app/bin/my-app
~~~

Run on Windows:

~~~powershell
.\build\install\my-app\bin\my-app.bat
~~~

The Application Plugin generates scripts with the required classpath and uses the configured main class. A distribution ZIP can be created with:

~~~bash
./gradlew distZip
~~~

The ZIP artifact normally resides in `build/distributions`. You can move the ZIP to another machine, extract it, and run the script inside `bin`.

### 9.1. The run Task Differs from Running the Packaged JAR

~~~bash
./gradlew run
~~~

The `run` task runs the application from a Gradle-managed runtime classpath. It is helpful during development, but does not replace verifying the distribution. To verify the standalone artifact, run the script from `installDist` or extract the generated ZIP.

### 9.2. Default JVM Configuration

The Application Plugin supports `applicationDefaultJvmArgs` to pass JVM arguments to launch scripts. This can be used for system properties or non-sensitive runtime settings.

Do not embed secrets directly into build scripts or distribution scripts. Credentials should come from the deployment environment or a secret manager.

## 10. Creating a Fat JAR with Gradle

Gradle core does not turn every JAR into a fat JAR merely by adding `Main-Class`. A specialized plugin like the Shadow Plugin is commonly used to bundle dependencies.

Kotlin DSL example with Shadow Plugin:

~~~kotlin
plugins {
    java
    id("com.gradleup.shadow") version "8.3.9"
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}

tasks.jar {
    manifest {
        attributes["Main-Class"] = "com.example.app.Main"
    }
}

tasks.shadowJar {
    manifest {
        attributes["Main-Class"] = "com.example.app.Main"
    }
}
~~~

Build:

~~~bash
./gradlew clean shadowJar
~~~

The Shadow Plugin creates an archive with bundled dependencies per plugin configuration. Task names and filenames may vary by plugin version/configuration; inspect task output to confirm the artifact.

If the application uses ServiceLoader, overlapping resources, or frameworks with special metadata, configure matching merge/transform rules. Read the documentation for the plugin version in use and test the actual artifact.

For many applications, the Application Plugin produces a cleaner and easier-to-debug distribution. Fat JARs are convenient when a single file is required, but require handling class/resource conflicts and inspecting the archive more carefully.

## 11. Running a JAR via Classpath Without a Fat JAR

A standard JAR can run if all runtime dependencies are provided on the classpath.

Example directory:

~~~text
release/
  app.jar
  lib/
    library-a.jar
    library-b.jar
~~~

Linux/macOS:

~~~bash
java -cp "app.jar:lib/*" com.example.app.Main
~~~

Windows PowerShell:

~~~powershell
java -cp "app.jar;lib/*" com.example.app.Main
~~~

If using the module path instead of the classpath, launch commands and module resolution rules differ. Do not mix classpath and module path without understanding module descriptors and module dependencies.

### 11.1. Classpath Order

When multiple versions of the same class exist on the classpath, search order can influence which class gets loaded. This is a hard-to-debug cause when an application runs in the IDE yet behaves differently on another machine.

Control the dependency graph and avoid placing duplicate versions inside `lib`. Maven dependency tree or Gradle `dependencyInsight` helps see which version was selected.

### 11.2. Do Not Rely on Accidental Wildcards

Classpath wildcards like `lib/*` load JARs directly inside `lib`. However, do not let `lib` contain unrelated files or multiple differing versions. The distribution must contain a build-produced dependency list, not an arbitrary folder where users manually drop files.

## 12. Resources and Paths When Running Outside the IDE

A common mistake is code reading files via relative paths:

~~~java
Path config = Path.of("config/application.properties");
~~~

This path is resolved from the process's working directory. The IDE may set the working directory to the project root, whereas running the JAR from another folder points the path elsewhere.

### 12.1. Resources Packaged Inside the JAR

If a file is an immutable resource packaged with the application, read it via the classpath:

~~~java
try (InputStream input = Main.class.getResourceAsStream("/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Missing defaults.properties");
    }
    Properties properties = new Properties();
    properties.load(input);
}
~~~

ClassLoader resources can read files inside a JAR without turning them into filesystem paths. Do not assume a resource URL can always be converted to a `File`; when running inside a JAR, resources are not necessarily standalone files.

### 12.2. External Configuration Files

Files that operators need to edit should live outside the JAR, such as in the distribution's `config` directory or a path passed via parameters. You can use a system property:

~~~bash
java -Dapp.config=/etc/my-app/application.properties -jar my-app.jar
~~~

Or pass an application argument:

~~~bash
java -jar my-app.jar --config ./config/application.properties
~~~

The application must read and handle the corresponding argument. Do not embed operational config files inside the JAR and expect users to edit them directly without rebuilding.

## 13. JVM Arguments and Application Arguments

Two kinds of arguments are often confused:

- JVM arguments configure the virtual machine, such as heap, system properties, or garbage collector.
- Application arguments are passed into the `main` method.

Example:

~~~bash
java -Xms256m -Xmx1g -Dapp.env=production -jar my-app.jar --port 8080
~~~

In the command above:

- `-Xms256m` and `-Xmx1g` are JVM options.
- `-Dapp.env=production` is a system property.
- `--port 8080` are application arguments.

With `java -jar`, JVM options must come before `-jar` and the JAR filename. Arguments after the JAR name are passed to the application.

You can read system properties:

~~~java
String environment = System.getProperty("app.env", "local");
~~~

And read application arguments via the `args` array. Clearly define ordering and parsing rules so launch scripts can pass values reliably.

## 14. Working Directory, Environment, and Output Files

A standalone application must explicitly determine where to read/write files. Do not rely on an accidental working directory set by an IDE or shell.

Options:

- Require operators to run from the distribution root directory.
- Accept configuration paths via arguments.
- Accept output directories via system properties/environment variables.
- Use the user home or OS-appropriate application data directory when suitable.
- Create output directories if permitted and report clear errors if permission is denied.

Example getting a directory from a system property:

~~~java
Path outputDirectory = Path.of(
    System.getProperty("app.outputDir", "output")
).toAbsolutePath().normalize();

Files.createDirectories(outputDirectory);
~~~

For production environments, configure explicit paths and control access permissions. Do not write logs, databases, or user data into the installation directory if that directory may be read-only.

## 15. Native Libraries and OS Dependencies

A JAR can hold Java bytecode that runs across operating systems, but dependencies with native libraries are not necessarily portable.

Examples:

- JNI/JNA libraries.
- Native images or executables invoked from Java.
- Drivers requiring OS/architecture-specific binaries.
- Shell-dependent launch scripts.

If an artifact contains native libraries, verify:

- OS and CPU architecture.
- Native binary compatibility with runtime/ABI.
- How the library locates and extracts native resources.
- File execute permissions if running executables.
- Required system paths and system libraries.

Do not assume a fat JAR is always portable across Windows, Linux, and macOS if dependencies contain native components.

## 16. Inspecting Artifact Contents

Before shipping an artifact, inspect whether the archive contains the expected files.

List JAR contents:

~~~bash
jar --list --file target/my-app.jar
~~~

Inspect manifest:

~~~bash
unzip -p target/my-app.jar META-INF/MANIFEST.MF
~~~

On Windows, you can use the `jar` tool to list contents. You can open the JAR with a ZIP tool or use an environment-equivalent command.

Verify:

- Does the main class exist at the right package/path?
- Does the manifest have the right `Main-Class`?
- Were required resources packaged?
- Are dependencies included or pointing to the right `lib` directory?
- Are there any unintended secret files, local configs, or debug outputs?
- Does a fat JAR contain required service descriptors/metadata?

Do not judge solely by the JAR filename to conclude the contents are correct.

## 17. Running the Artifact in a Clean Environment

A good verification step is running the artifact after building from a directory or runner independent of the IDE.

Example:

~~~bash
./mvnw clean package
java -jar target/my-app-1.0.0.jar
~~~

Or:

~~~bash
./gradlew clean installDist
./build/install/my-app/bin/my-app
~~~

To test a distribution ZIP:

1. Build `distZip`.
2. Copy the ZIP to a temporary directory or clean runner.
3. Extract it.
4. Check the Java runtime.
5. Run the script inside `bin`.
6. Test required arguments, configs, and resources.

When possible, test with the exact JRE/runtime of the deployment environment. Do not rely on an IDE configured with the newest JDK if production uses an older runtime.

### 17.1. Why Not Use Only Maven exec or Gradle run?

Commands like Maven Exec Plugin or Gradle `run` typically launch the main class with a build-tool-managed classpath. They are useful for development and debugging, yet do not prove the JAR/distribution contains all needed files and metadata.

Verifying the artifact requires running the exact generated file using `java -jar`, a distribution classpath, or the packaged script.

## 18. Common Errors When Running Artifacts

| Message/Symptom | Possible Cause | Resolution |
|---|---|---|
| no main manifest attribute | Manifest missing `Main-Class` | Configure main class in JAR plugin/shading |
| Could not find or load main class | Wrong class name or classpath | Check fully qualified name and class location |
| NoClassDefFoundError | Missing runtime dependency | Build fat JAR or supply `lib`/classpath |
| ClassNotFoundException | Classpath missing JAR/class | Check paths and classpath separator |
| UnsupportedClassVersionError | Runtime older than bytecode | Use compatible JDK or compile with lower release |
| FileNotFoundException | Wrong working directory or config path | Pass explicit path or read resource via classpath |
| Resource not found | Resource not packaged or wrong path | Check JAR and ClassLoader resource path |
| Service provider not working | `META-INF/services` lost when merging JARs | Configure service resource transformer |
| Runs differently on Windows vs. Linux | Paths, line endings, native libraries, or scripts | Check OS-specific assumptions |
| Permission denied | Script/file lacks execute permission or output lacks write permission | Fix appropriate permissions and output paths |
| Could not find or load main class with wildcard | Wrong classpath separator or directory | Use `;` on Windows, `:` on Unix-like |
| Heap space | Insufficient runtime heap | Tune JVM memory for workload |

## 19. Diagnosing in Order

When an artifact runs in the IDE but fails in the terminal:

**Step 1 — Verify runtime.** Run `java -version` and identify the JDK/JRE the terminal actually uses.

**Step 2 — Verify artifact.** Confirm the exact file built by the latest build, not running a stale JAR by mistake.

**Step 3 — Inspect manifest.** Check `Main-Class` and `Class-Path` if using an executable thin JAR.

**Step 4 — Inspect archive contents.** Confirm classes, resources, and libraries are packaged or present in `lib`.

**Step 5 — Check classpath.** Verify paths, wildcards, and OS-appropriate separators.

**Step 6 — Check working directory/config.** Determine whether files are read relatively or via classpath, and which arguments and system properties are required.

**Step 7 — Check runtime compatibility.** Inspect bytecode target, Java APIs, and native dependencies.

**Step 8 — Run from a clean directory.** Extract the distribution or copy the artifact elsewhere to eliminate IDE/workspace dependencies.

## 20. Packaging Applications with Launch Scripts

Launch scripts keep users from having to remember classpaths, main classes, and JVM options.

Simple shell example for a thin JAR:

~~~bash
#!/usr/bin/env sh
APP_HOME=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
exec java -cp "$APP_HOME/app.jar:$APP_HOME/lib/*" com.example.app.Main "$@"
~~~

This script illustrates finding the distribution root relative to the script's location and forwarding all arguments. Adjust separators and path handling for Windows if supporting cross-platform use. In real projects, the Gradle Application Plugin or an equivalent distribution tool can generate more standard scripts.

On Windows, a `.bat` script can set the classpath using semicolons and invoke the main class. Test both scripts if the distribution supports Windows and Unix-like systems.

Do not embed secrets in scripts. Scripts should only set paths, non-sensitive JVM options, and invoke the application; secrets must come from a secure deployment environment.

## 21. Java Modules and Module Path

Applications with `module-info.java` can be run on the module path. Then, module resolution, readability, and exports follow the Java Platform Module System.

Traditional classpath:

~~~bash
java -cp "app.jar:lib/*" com.example.app.Main
~~~

Module path:

~~~bash
java --module-path mods -m com.example.app/com.example.app.Main
~~~

These are two different launch models. If the application/module has a descriptor, package module dependencies properly and identify the module name. Do not arbitrarily convert a classpath command into a module path command without checking module metadata.

For modular applications, you can inspect the module descriptor inside a JAR:

~~~bash
jar --describe-module --file app.jar
~~~

## 22. Custom Runtime, jlink, and jpackage

A JAR does not contain a Java runtime. If wanting to distribute an application so users do not have to install a full JDK, consider:

- Requiring a compatible JRE installation and documenting the version.
- Using `jlink` to create a minimal runtime image for required modules.
- Using `jpackage` to create a platform-specific application image or installer.
- Packaging the application into a container image if the deployment environment suits it.

### 22.1. jlink

`jlink` creates a runtime image from required Java modules. It fits when the application is modular and module dependencies are determined. Runtime images are tied to target platform/architecture; separate builds are needed per supported platform.

### 22.2. jpackage

`jpackage` can produce platform-appropriate application images or installers. It can bundle the runtime and application contents per configuration. Packaging must occur on the corresponding platform or within toolchain support constraints.

These tools elevate distribution beyond plain JARs, though licensing, runtime size, update strategy, code signing, and installation behavior on the target OS must be checked.

## 23. Artifacts in CI and Release Workflows

CI should produce artifacts from a specific source commit, then store the file along with metadata:

- Commit hash/tag.
- Application version.
- JDK/build tool version.
- Artifact name and package type.
- SHA-256 checksum.
- SBOM or dependency report if process requires.
- Test/build results.

Do not publish artifacts based solely on filename. Confirm the file came from the right job, record its digest, and verify the artifact was tested via standalone execution.

A simple pipeline:

~~~text
Checkout commit
      |
      v
Build and test
      |
      v
Package JAR/distribution
      |
      v
Run smoke test outside IDE
      |
      v
Generate checksum and metadata
      |
      v
Store artifact / publish release
~~~

If the artifact is signed, sign the final build after finishing shading or packaging. Modifying an archive after signing invalidates the signature.

## 24. Integrated Practice Exercise

Follow these steps with a Java application having a `main` class and at least one runtime dependency.

### Part A — Build an Executable JAR with Maven

1. Declare `Main-Class` in the Maven JAR Plugin.
2. Run `clean package`.
3. List JAR contents.
4. Read the manifest and confirm `Main-Class`.
5. Run with `java -jar`.
6. If dependencies exist, check whether the standard JAR already contains them.

### Part B — Build a Fat JAR or Distribution

Choose one of the two:

- Maven Shade Plugin to build a fat JAR.
- Gradle Application Plugin to build a distribution containing `lib` and scripts.

After building, inspect the archive/directory structure and identify all runtime dependencies.

### Part C — Run Outside the IDE

1. Copy the artifact or ZIP to a temporary directory.
2. Do not run from the IDE's Run button.
3. Open a terminal at the distribution location.
4. Check `java -version`.
5. Run the artifact or script.
6. Pass one application argument and one JVM system property.
7. Inspect resources, configs, and output directories.

### Part D — Verify Independence

Test running with:

- A working directory different from the project root.
- A user without write permission to the installation directory.
- A Java runtime matching the target version.
- An external `config` directory.
- A machine/runner without an IDE.

Record the files and runtime settings the application needs. If the artifact only runs when a file resides inside the project workspace, determine whether that file is a resource that needs packaging or a config that must be supplied externally.

## 25. Key Takeaways

- IDEs may automatically build classpaths, select main classes, set working directories, and pass JVM options; standalone artifacts must make these requirements explicit.
- Standard JARs do not automatically include runtime dependencies.
- `Main-Class` in the manifest enables running via `java -jar`, but does not turn a JAR into a fat JAR.
- Thin JARs need separate dependencies and an accurate classpath or manifest `Class-Path`.
- Fat JARs are convenient yet require handling duplicate resources, ServiceLoader, signatures, and license metadata.
- The Gradle Application Plugin creates a distribution with `lib` and launch scripts.
- Maven JAR Plugin configures the manifest; Maven Shade Plugin can bundle dependencies.
- `java -jar` and `java -cp` are two distinct launch methods; classpath separators are colons on Unix-like systems and semicolons on Windows.
- Resources inside a JAR should be read via the classpath; operational config files should usually stay outside the artifact.
- JVM arguments go before `-jar`; application arguments go after the JAR name.
- A JAR does not carry a JVM; the runtime must be compatible with bytecode, APIs, and native dependencies.
- Always inspect the manifest, archive contents, and run the artifact in a clean directory outside the IDE before releasing.

Packaging is complete when users can take the artifact or distribution, install a suitable runtime, provide necessary configuration, and launch it with a defined command or script. Running inside an IDE only proves sources can run in a development environment; running the artifact from a terminal in a clean environment confirms the packaging process carried the right classes, resources, dependencies, and launch metadata.
