# Thin JARs and How to Supply External Libraries

A Java JAR file can contain only the classes and resources of the application itself without containing all the libraries the application uses. This packaging style is commonly called a **Thin JAR**. At runtime, the JVM needs to find both the application JAR and its external dependency libraries.

A Thin JAR keeps the artifact compact, avoids duplicating the contents of many libraries, and fits how libraries are distributed via Maven repositories. However, if you are producing a runnable application, you must supply dependencies alongside the JAR and configure the classpath or manifest so the JVM loads them.

Example distribution structure:

```text
my-app/
├── bin/
│   └── my-app                 # Launch script
├── lib/
│   ├── my-app-1.0.0.jar       # Application Thin JAR
│   ├── http-client.jar        # External libraries
│   └── json-core.jar
└── conf/
    └── application.yml
```

Here, `my-app-1.0.0.jar` contains the application's classes and resources. Dependency JARs sit separately in `lib/`. The launch script adds them to the classpath when invoking the JVM, or the application JAR can declare relative library paths in its manifest `Class-Path` attribute.

## 1. What Is a Thin JAR?

JAR (Java Archive) is a ZIP-based archive format. A JAR can contain:

- Compiled `.class` files.
- Resources such as properties, YAML, XML, images, or templates.
- Metadata in `META-INF/`, such as `MANIFEST.MF`.
- Additional files configured during packaging.

With a Thin JAR, the main contents are normally the application's or library's own outputs. External dependencies are not unpacked and copied into the same archive. They are distributed separately and must be present on the runtime classpath.

Example:

```text
my-app-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
└── com/example/app/
    ├── Main.class
    └── UserService.class

lib/
├── http-client-4.2.jar
├── json-core-3.1.jar
└── logging-api-2.0.jar
```

`Main.class` may reference classes located in `http-client`, `json-core`, or `logging-api`. If the JVM loads only `my-app-1.0.0.jar`, those external classes will not be found and the application may stop with `NoClassDefFoundError` or `ClassNotFoundException`.

### Thin JAR vs. Fat/Uber JAR

| Characteristic | Thin JAR | Fat/Uber JAR |
|---|---|---|
| Application classes | Inside the JAR | Inside the JAR |
| External dependencies | Reside in separate JARs | Usually merged into the same archive or loaded via a special packaging mechanism |
| How to run | Needs classpath or manifest pointing to dependencies | Can usually run with `java -jar` if entry point/loader is configured |
| Application JAR size | Typically smaller | Typically larger |
| Updating dependencies | Individual library can be swapped in the bundle if compatible | Usually requires rebuilding the application artifact |
| Risks | Missing JAR or misconfigured classpath | Resource, service descriptor, or duplicate class conflicts when merging archives |

A Thin JAR does not mean the application has no dependencies. It only means dependencies are not embedded inside the application JAR itself. The publisher must still provide them via a repository, a `lib/` directory, a container, or the runtime environment.

## 2. Where Does the JVM Look for Classes?

The JVM uses the classpath to locate classes and resources. A classpath entry can be:

- A directory containing a package tree and `.class` files.
- A JAR file.
- A wildcard representing direct JARs in a directory, where classpath syntax supports it.

For example, if the application has main class `com.example.app.Main` and dependencies sit in `lib/`, it can be run using the classpath.

On Windows:

```powershell
java -cp "lib/my-app-1.0.0.jar;lib/*" com.example.app.Main
```

On Linux/macOS:

```shell
java -cp "lib/my-app-1.0.0.jar:lib/*" com.example.app.Main
```

The separator between classpath entries differs by operating system:

- Windows uses a semicolon `;`.
- Linux and macOS use a colon `:`.

The `lib/*` wildcard puts JAR files directly inside `lib` onto the classpath. It does not search recursively through subdirectories. Putting both the application JAR and dependencies onto the same classpath lets the JVM locate all needed classes.

### Why Are Quotes Needed?

A classpath can contain spaces or special characters. Quotes make the shell pass the entire classpath string as a single argument to `java`:

```powershell
java -cp "C:\Program Files\my-app\lib\*" com.example.app.Main
```

On Linux/macOS:

```shell
java -cp "/opt/my app/lib/*" com.example.app.Main
```

Quotes are shell syntax, not part of the path itself. When writing scripts, quote variables holding the classpath to avoid unintended argument splitting.

### `-cp` and `-jar` Are Different

Running a main class via the classpath:

```shell
java -cp "app.jar:lib/*" com.example.app.Main
```

Running a JAR:

```shell
java -jar app.jar
```

When `-jar` is used, the JVM reads the main class from the manifest and uses `Class-Path` in the manifest if present. Other classpath options such as `-cp` are not used to supplement the classpath in `-jar` mode. Therefore, do not run `java -jar app.jar -cp lib/*` expecting `-cp` to add dependencies. If you want to use `-jar`, declare an appropriate `Class-Path` in the manifest or use a different launch mechanism.

## 3. Using Manifest `Class-Path` for Thin JARs

A JAR's manifest resides at `META-INF/MANIFEST.MF`. A manifest can declare the main class and a relative classpath:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Class-Path: lib/http-client-4.2.jar lib/json-core-3.1.jar
```

When running:

```shell
java -jar my-app-1.0.0.jar
```

the JVM reads `Main-Class` to find the class with `main` to launch. Entries in `Class-Path` are used to locate additional classes and resources.

### Where Are Paths in the Manifest Resolved From?

Entries in the manifest `Class-Path` attribute are relative or absolute URLs according to manifest/JAR rules. For relative paths, the base is the location of the JAR containing the manifest, not the terminal's current working directory.

Example:

```text
dist/
├── my-app.jar
└── lib/
    ├── http-client.jar
    └── json-core.jar
```

The manifest in `my-app.jar` can specify:

```text
Class-Path: lib/http-client.jar lib/json-core.jar
```

When the JVM opens `dist/my-app.jar`, it looks for the corresponding dependencies in `dist/lib/`. If you move the JAR alone to another folder without moving `lib/` in the same layout, the application will not find its dependencies.

### Rules to Remember

- Classpath entries in the manifest are separated by spaces.
- Each entry should be a valid URL; paths with special characters or spaces must be URL-encoded accordingly.
- Relative paths resolve from the location of the JAR containing the manifest.
- Dependency JARs can also have their own manifests, though you should avoid relying on hard-to-trace nested manifest chains.
- Manifests have line formatting limits; the `jar` tool and packaging plugins usually handle continuation line wrapping automatically when writing long attributes.

Do not write a very long `Class-Path` line by hand when there are dozens of dependencies. Let the build tool generate the manifest from the resolved dependency list.

## 4. Creating a Thin JAR with Gradle

The Gradle Java plugin creates a JAR from the `main` source set's outputs. Dependencies declared in `implementation`, `api`, or `runtimeOnly` are not automatically packaged inside the regular JAR.

Example `build.gradle`:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

dependencies {
    implementation 'com.example:http-client:4.2.0'
    runtimeOnly 'com.example:json-core:3.1.0'
}

tasks.jar {
    manifest {
        attributes(
            'Main-Class': 'com.example.app.Main'
        )
    }
}
```

After running the `jar` task, the artifact typically resides at:

```text
build/libs/<project-name>-1.0.0.jar
```

The JAR contains the project's classes and resources. Dependencies resolved separately by Gradle in `runtimeClasspath` are not automatically copied into the standard JAR.

### Declaring `Main-Class` Alone Is Not Enough to Run a Thin JAR

The manifest above has an entry point but lacks `Class-Path`. If `Main` references `http-client` or `json-core`, running:

```shell
java -jar build/libs/my-app-1.0.0.jar
```

may fail because the JVM cannot find the dependencies. You must supply them in one of these ways:

- Generate a manifest `Class-Path` pointing to the dependency directory.
- Run the main class with `-cp` and put both the application JAR and dependencies on the classpath.
- Create a distribution containing the application JAR, libraries, and launch scripts.
- Use an application packaging plugin or create an executable/fat JAR if deployment requirements fit.

## 5. Generating a Manifest Classpath from Gradle Dependencies

For a small application, you can generate manifest `Class-Path` from files in `runtimeClasspath`. The following example assumes the application JAR and `lib/` directory are distributed together:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

tasks.jar {
    manifest {
        attributes(
            'Main-Class': 'com.example.app.Main',
            'Class-Path': configurations.runtimeClasspath.files
                .collect { "lib/${it.name}" }
                .join(' ')
        )
    }
}
```

This configuration snippet illustrates taking resolved runtime dependencies and building a list of relative filenames. It assumes those JARs will be copied into `lib/` next to the application JAR. Generating only the manifest without distributing the matching dependency files will still prevent the application from running.

### Copying Dependencies into a Distribution Directory

You can create a task to copy runtime dependencies:

```groovy
tasks.register('copyRuntimeLibs', Copy) {
    from configurations.runtimeClasspath
    into layout.buildDirectory.dir('dist/lib')
}

tasks.register('stageThinDistribution', Copy) {
    dependsOn tasks.jar, tasks.named('copyRuntimeLibs')
    from tasks.jar
    into layout.buildDirectory.dir('dist')
}
```

This example creates `build/dist/<app>.jar` and `build/dist/lib/<dependency>.jar`, matching a manifest `Class-Path` with the `lib/` prefix. This is a minimal example; for projects with multiple artifact types or potential filename collisions, configure filenames and task outputs explicitly.

A more maintainable approach for applications is using the Gradle Application plugin, because it provides tasks to build a distribution with launch scripts, the application JAR, and runtime dependencies.

## 6. Using the Gradle Application Plugin to Distribute a Thin JAR

The Application plugin is a good fit when you need to package a runnable Java application with separate libraries. The plugin uses the application main class and runtime classpath to generate a distribution directory.

Example:

```groovy
plugins {
    id 'application'
}

group = 'com.example'
version = '1.0.0'

dependencies {
    implementation 'com.example:http-client:4.2.0'
    runtimeOnly 'com.example:json-core:3.1.0'
}

application {
    mainClass = 'com.example.app.Main'
}
```

Create the distribution:

```shell
./gradlew installDist
```

On Windows:

```powershell
.\gradlew.bat installDist
```

The default output typically looks like:

```text
build/install/<application-name>/
├── bin/
│   ├── <application-name>
│   └── <application-name>.bat
└── lib/
    ├── <application-name>-1.0.0.jar
    ├── http-client-4.2.0.jar
    └── json-core-3.1.0.jar
```

The scripts in `bin/` are generated to configure the classpath and launch the main class. Libraries sit separately in `lib/`, making this a Thin JAR distribution. Users can run the script without constructing the classpath manually.

### Creating a ZIP or TAR Bundle

The Application plugin also provides distribution archive tasks, typically:

```shell
./gradlew distZip
./gradlew distTar
```

The archives usually sit in `build/distributions/`. Users extract the bundle and run the script inside `bin/`.

A distribution is a more complete deployment unit than a bare JAR: it carries the application JAR, runtime dependencies, and launch scripts. If configuration files or external resources are needed outside the JAR, you can extend distribution contents in the plugin configuration.

## 7. Creating a Thin JAR and Manifest Classpath with Maven

In Maven, the Maven JAR Plugin creates the application JAR. To add `Main-Class` and `Class-Path` to the manifest, configure the plugin as follows:

```xml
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
                        <addClasspath>true</addClasspath>
                        <classpathPrefix>lib/</classpathPrefix>
                    </manifest>
                </archive>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`mainClass` sets the entry point in the manifest. `addClasspath` tells the plugin to add resolved dependencies to the `Class-Path` attribute. `classpathPrefix` prepends `lib/` to each classpath entry.

For the JAR to run, runtime dependencies must be placed in a `lib/` directory alongside the application JAR. The Maven JAR Plugin writes the list of paths; it does not automatically copy all dependencies into the distribution directory just because `addClasspath` is enabled.

### Copying Runtime Dependencies with Maven Dependency Plugin

Configure the plugin to copy dependencies:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-dependency-plugin</artifactId>
    <version>3.6.1</version>
    <executions>
        <execution>
            <id>copy-runtime-dependencies</id>
            <phase>package</phase>
            <goals>
                <goal>copy-dependencies</goal>
            </goals>
            <configuration>
                <includeScope>runtime</includeScope>
                <outputDirectory>${project.build.directory}/lib</outputDirectory>
            </configuration>
        </execution>
    </executions>
</plugin>
```

The `copy-dependencies` goal copies resolved dependencies into `target/lib`. `includeScope` restricts the copied set by scope; choosing `runtime` includes dependencies needed at runtime and relevant compile dependencies per Maven scope rules. If the application needs a different dependency set, adjust the scope and inspect the directory contents.

After running:

```shell
mvn package
```

you typically have:

```text
target/
├── my-app-1.0.0.jar
└── lib/
    ├── http-client-4.2.0.jar
    └── json-core-3.1.0.jar
```

Because the manifest uses `classpathPrefix` `lib/`, relative paths point to `target/lib/` when the JAR sits in `target/`. You can run:

```shell
java -jar target/my-app-1.0.0.jar
```

Verify that the manifest and dependency directory are distributed together. If you copy the JAR into another directory and leave `lib/` behind, the classpath in the manifest will no longer point to the right locations.

## 8. Maven Distribution with the Assembly Plugin

If you want to build a ZIP bundle containing the JAR, dependencies, and extra scripts/configuration, the Maven Assembly Plugin can package the distribution. A common approach is creating a separate assembly descriptor.

Example `src/assembly/distribution.xml`:

```xml
<assembly xmlns="http://maven.apache.org/ASSEMBLY/2.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/ASSEMBLY/2.2.0 https://maven.apache.org/xsd/assembly-2.2.0.xsd">
    <id>distribution</id>
    <formats>
        <format>zip</format>
    </formats>
    <includeBaseDirectory>true</includeBaseDirectory>

    <dependencySets>
        <dependencySet>
            <outputDirectory>lib</outputDirectory>
            <useProjectArtifact>true</useProjectArtifact>
            <unpack>false</unpack>
            <scope>runtime</scope>
        </dependencySet>
    </dependencySets>

    <fileSets>
        <fileSet>
            <directory>src/main/assembly/bin</directory>
            <outputDirectory>bin</outputDirectory>
            <fileMode>0755</fileMode>
        </fileSet>
    </fileSets>
</assembly>
```

This descriptor places the project artifact and runtime dependencies in `lib/` while copying scripts from `src/main/assembly/bin`. Adjust names, paths, and file permissions for your project and target OS.

Enable the plugin in `pom.xml`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-assembly-plugin</artifactId>
    <version>3.7.1</version>
    <configuration>
        <descriptors>
            <descriptor>src/assembly/distribution.xml</descriptor>
        </descriptors>
    </configuration>
    <executions>
        <execution>
            <id>make-distribution</id>
            <phase>package</phase>
            <goals>
                <goal>single</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Run:

```shell
mvn package
```

The ZIP archive is typically placed in `target/`. When extracted, users receive an application directory with the JAR and separate dependencies. The launch script should be written to use the corresponding classpath.

Assembly descriptors support many more options than shown above, including base directory naming, file permissions, dependency scopes, modules, and extra files. Consult the documentation for your exact plugin version when building real deployment bundles.

## 9. Writing Launch Scripts for a Thin JAR

A distribution typically includes scripts so users do not have to type the classpath manually. The script should determine the installation directory from the script's own location, then assemble the application JAR and dependencies.

### Script on Linux/macOS

Example `bin/my-app`:

```sh
#!/bin/sh
set -eu

APP_HOME=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
APP_JAR="$APP_HOME/lib/my-app-1.0.0.jar"
LIB_DIR="$APP_HOME/lib"

exec java -cp "$APP_JAR:$LIB_DIR/*" com.example.app.Main "$@"
```

The script computes `APP_HOME` from the script file's location, so users can invoke it from any working directory. `exec` replaces the shell process with the JVM. `"$@"` passes user-supplied arguments intact to the application.

Set execute permissions on the script in the distribution bundle or upon installation:

```shell
chmod +x bin/my-app
```

### Script on Windows

Example `bin/my-app.bat`:

```bat
@echo off
set "APP_HOME=%~dp0.."
set "APP_JAR=%APP_HOME%\lib\my-app-1.0.0.jar"
set "LIB_DIR=%APP_HOME%\lib"

java -cp "%APP_JAR%;%LIB_DIR%\*" com.example.app.Main %*
```

`%~dp0` is the directory containing the batch script. `%*` passes command-line arguments to the application. The classpath separator on Windows is `;`.

Production scripts should check whether Java is on `PATH`, show a clear error message if the runtime is missing, and allow configuring JVM options. If paths with special characters or complex arguments must be supported, thoroughly test how the shell/batch file forwards arguments.

## 10. Selecting the Right Dependency Set to Distribute

Not every dependency in the build belongs in the runtime directory. Build tools distinguish dependencies by configuration or scope.

### Gradle

With the Java plugin:

| Declared Configuration | General Role | Included on Main Runtime Classpath? |
|---|---|---|
| `implementation` | Dependency used in the application's implementation. | Yes. |
| `runtimeOnly` | Needed only at runtime. | Yes. |
| `compileOnly` | Needed to compile, but runtime is provided by the environment or another mechanism. | No by default. |
| `testImplementation` | Dependency for test code. | Not in main runtime. |
| `testRuntimeOnly` | Dependency needed only when running tests. | Not in main runtime. |

Therefore, when copying dependencies for a Thin JAR, `runtimeClasspath` is usually the right starting point. If the application relies on a library supplied by the environment, such as a container API, do not copy it as a normal runtime library when the deployment contract requires the container to supply it.

### Maven

Maven scopes also affect the dependency set:

- `compile`: present on the compile classpath and typically propagated transitively.
- `runtime`: needed at runtime, not needed to compile the current project's source.
- `provided`: expected to be provided by the runtime environment; normally should not be packaged as a standalone runtime dependency.
- `test`: for testing only.
- `system`: references a local file and is hard to port; unsuitable for shared distributions.

With the Maven Dependency Plugin, `includeScope` selects which dependency set to copy. Inspect the actual result in `target/lib/` and check it against the application's runtime requirements.

### Optional Dependencies and Exclusions

An optional or excluded dependency may not propagate transitively the way you expect. If the application uses a library directly, declare a direct dependency so the runtime distribution includes it. If a parent library needs an optional dependency for a feature the application enables, declare that dependency in the application's configuration.

Do not rely on the JAR count in `lib/` as the sole proof that the distribution is complete. Test application functionality in a clean environment without accidental libraries on the developer machine's classpath.

## 11. Checking the Manifest and Bundle Contents

After creating the JAR, use the JDK's `jar` tool to inspect the manifest:

```shell
jar --list --file build/libs/my-app-1.0.0.jar
```

Extract only the manifest or read it with a ZIP tool to verify:

```text
META-INF/MANIFEST.MF
```

The manifest may contain:

```text
Manifest-Version: 1.0
Main-Class: com.example.app.Main
Class-Path: lib/http-client-4.2.jar lib/json-core-3.1.jar
```

Verify:

1. Does `Main-Class` have the exact fully qualified name of the class with `main`?
2. Does every entry in `Class-Path` point to a file that actually exists?
3. Are dependencies placed relative to the JAR exactly as specified in the manifest?
4. Are any required JARs missing due to scope, optional dependencies, or exclusions?
5. Are configuration resources needed by the application inside the JAR or distribution directory?

You can inspect the extracted distribution contents and run the script from a different working directory. This confirms the script does not accidentally depend on the terminal's current directory.

## 12. Common Errors When Running a Thin JAR

| Error or Symptom | Common Cause | Resolution |
|---|---|---|
| `NoClassDefFoundError` | Class existed at compile time but is absent from runtime classpath. | Identify the JAR containing the class and add it to the runtime distribution/classpath. |
| `ClassNotFoundException` | Classloader cannot find the requested class name. | Check classpath, manifest `Class-Path`, and JAR locations. |
| `java -jar` runs main class but fails when calling a library | Manifest has `Main-Class` but lacks or mis-specifies `Class-Path`. | Add relative dependencies or use a `-cp` script. |
| Copying application JAR elsewhere breaks execution | `lib/` directory was not moved alongside, or manifest paths are no longer valid. | Distribute the full directory structure or regenerate an appropriate manifest. |
| Runs in IDE but fails from distribution | IDE configures dependency classpath automatically. | Check copied runtime dependencies and launch scripts. |
| Missing driver/database provider | Dependency has a scope or configuration excluded from runtime output. | Check `runtimeClasspath` or Maven scope and declare appropriately. |
| Duplicate classes or conflicting library versions | Multiple JARs contain the same class or incompatible APIs. | Inspect the dependency tree, manage versions, and deliberately eliminate duplicates. |
| Manifest classpath fails to find files with spaces | URL entry in manifest was not properly encoded. | Let the build tool generate the manifest; avoid manual URL string concatenation. |
| Script works only when run from installation directory | Script relies on working directory instead of script location. | Derive root directory from script path and use absolute paths after resolving `APP_HOME`. |

### Distinguishing Compile Errors from Runtime Errors

If the compiler reports `package ... does not exist`, the issue lies in the compile classpath or compile-time dependency resolution. If compilation succeeds yet runtime throws `NoClassDefFoundError`, the issue usually lies in the runtime classpath or missing dependencies in the distribution.

A dependency can exist on `compileClasspath` while missing from `runtimeClasspath` if declared with the wrong scope. Therefore, inspect both graphs instead of checking compile success alone.

## 13. Thin JARs in Different Distribution Scenarios

Thin JARs suit several distinct usage models:

### Libraries Consumed via a Maven/Gradle Repository

If the JAR is a library used by other projects, dependencies generally do not need to be embedded in the JAR. The consuming project's build tool reads publication/POM or module metadata to resolve transitive dependencies.

Dependency example:

```groovy
dependencies {
    implementation 'com.example:payment-core:1.0.0'
}
```

The repository supplies `payment-core`'s JAR along with metadata describing needed dependencies. The consumer's Gradle/Maven downloads artifacts and builds the classpath. This is the standard library model.

### Standalone Applications on User Machines

If users download a ZIP/TAR package and run the application, the distribution should contain:

- The application's Thin JAR.
- All required runtime dependencies.
- Launch scripts or classpath instructions.
- Sample configuration and required documentation.

The Gradle Application plugin or Maven Assembly Plugin can help create such a bundle.

### Applications Running in Containers

A container image can hold the application JAR and separate dependencies inside the image. The Dockerfile or entrypoint script configures the classpath when the container starts. A Thin JAR still works well if the image contains all runtime libraries and a stable directory layout.

If using a framework/plugin that builds a custom executable JAR, understand that framework's archive format and how its loader locates dependencies. A framework executable JAR may no longer be a plain JAR containing only application classes and a manifest classpath.

## 14. Choosing Between a Thin JAR and a Fat JAR

No single packaging approach suits every application. Base the choice on how the artifact is distributed and operated.

| Criterion | Thin JAR + Separate Libraries | Fat/Uber JAR |
|---|---|---|
| Distribution unit | A directory/bundle containing multiple JARs | Usually a single application archive |
| Updating a library | Individual JAR can be swapped if compatible and version-controlled | Usually rebuild the application artifact |
| Classpath | Script or manifest must configure paths accurately | Loader or archive layout bundles dependencies |
| Debugging dependencies | Each JAR is visible directly in `lib/` | Must inspect archive contents or plugin metadata |
| Simplicity of sending a single file | Less convenient | More convenient |
| Resource conflicts | Separate JARs preserve structure, though classpath order can matter | Merging may require handling service files, licenses, and colliding resources |

Thin JARs fit libraries, clearly structured distributions, and environments that already manage classpaths. Fat JARs are convenient when sending a single application file, provided the right packaging plugin/loader is used. Never unpack all dependencies into a JAR while ignoring service descriptor files or colliding resource paths.

## 15. Security and Operations When Distributing Separate Libraries

The `lib/` directory is part of the runtime supply chain. Every JAR inside it can contain code executed in the application's process.

Principles to follow:

- Manage dependency versions explicitly and prefer exact versions for release distributions.
- Pull dependencies from controlled repositories and verify provenance per organizational policy.
- Store checksums or traceability metadata for release bundles when required.
- Scan both direct and transitive dependencies for vulnerabilities.
- Do not allow untrusted users to overwrite JARs in a running application's `lib/` directory.
- Distribute all required files together in a clearly versioned bundle to avoid mixing JARs across releases.
- Never put secrets, passwords, or tokens in the manifest or packaged configuration files.

Replacing an individual JAR can be convenient, but it can also alter application behavior. If a dependency is replaced, verify API compatibility and retest the complete distribution.

## 16. Investigation Workflow When a Thin JAR Fails to Run

When an application runs in the IDE but fails after packaging, check in order:

1. Identify the failing class from the first exception, such as `NoClassDefFoundError`.
2. Locate the JAR containing that class in `runtimeClasspath` or Maven's runtime dependency tree.
3. Confirm whether that JAR was copied into the distribution directory.
4. If running with `java -cp`, verify wildcards and OS-specific classpath separators.
5. If running with `java -jar`, read the manifest and confirm `Class-Path` points to exact files relative to the application JAR.
6. Confirm `Main-Class` is correct and the class has a valid `main` method.
7. Run the script from a different working directory to catch incorrect assumptions about the current directory.
8. Check for missing dependencies caused by `provided`, `compileOnly`, `optional`, or exclusions.
9. Check for duplicate versions and duplicate classes inside `lib/`.
10. Rebuild the distribution from a clean build and test in an environment without an IDE or extra classpath.

For example, if `NoClassDefFoundError: com/example/json/JsonReader` appears, find the module providing `JsonReader`, check whether it is in the runtime graph, and check for its JAR in `lib/`. If the JAR is present, inspect the actual classpath or manifest. If the JAR is absent, check dependency copy configuration and scopes.

## 17. Practice Exercise

Practice on a small Java application with at least two runtime dependencies:

1. Create an application with main class `com.example.app.Main` and add two external libraries.
2. Create a Thin JAR using the Gradle Java plugin or Maven JAR Plugin.
3. Inspect the JAR contents and confirm external dependencies are not embedded in the archive.
4. Try running only the application JAR and observe the error when dependencies are missing.
5. Copy runtime dependencies into a `lib/` directory and run via `java -cp`, using the correct OS separator.
6. Configure `Main-Class` and `Class-Path` in the manifest, then run via `java -jar`.
7. Move both the JAR and `lib/` directory to another location, then run again to confirm relative paths work.
8. With Gradle, try the Application plugin and run `installDist`, `distZip`, or `distTar`. With Maven, try the Dependency Plugin and Assembly Plugin.
9. Open the distribution package and confirm all required runtime dependencies, scripts, and resources are present.
10. Run the script from another working directory and verify it still resolves the installation directory properly.

After completing the exercise, you should be able to explain how a Thin JAR differs from a Fat JAR, how the JVM locates dependencies from the classpath and manifest, why `java -jar` does not use `-cp` like class execution mode, and how to build a distribution with all external libraries included. This forms the basis for packaging Java applications cleanly, traceably, and reliably outside the IDE.
