# Manifest and Declaring the Main-Class Entry Point

A JAR can contain bytecode, resources, metadata, and the libraries required for a Java application. However, having `.class` files inside the JAR is not enough for the Java launcher to know which class to invoke first when a user runs the application.

A JAR can contain a special metadata file, `META-INF/MANIFEST.MF`. The manifest describes information about the archive and can declare the entry point via the **`Main-Class`** attribute. When the manifest is configured properly, users can run the application as:

```bash
java -jar application.jar
```

`Main-Class` tells the Java launcher the name of the class containing the `main` method to start the application. This attribute makes the JAR directly launchable, but it does not automatically bundle external dependencies, create runtime configuration, or turn every JAR into a self-contained application.

## 1. What Is the Manifest?

The manifest is a metadata file located at a standard path inside the JAR:

```text
META-INF/MANIFEST.MF
```

A JAR is a ZIP-based archive format. The manifest is a text file following Java's defined format stored inside the archive. It contains attribute-value pairs, such as:

```text
Manifest-Version: 1.0
Created-By: 21.0.2 (Eclipse Adoptium)
Main-Class: com.example.Application
```

Some common manifest attributes:

| Attribute | Purpose |
|---|---|
| `Manifest-Version` | Manifest format version |
| `Main-Class` | Entry-point class name when running the JAR with `java -jar` |
| `Class-Path` | Space-separated list of relative URLs/paths referencing locations to add to the JAR's class path |
| `Implementation-Title` | Product or implementation title |
| `Implementation-Version` | Implementation version |
| `Implementation-Vendor` | Implementation vendor |
| `Specification-Title` | Specification title implemented by the package/classes |
| `Specification-Version` | Specification version |
| `Automatic-Module-Name` | Automatic module name when the JAR lacks an explicit module descriptor and is used as an automatic module |
| `Multi-Release` | Marks a multi-release JAR when set to `true` |

Not every attribute is mandatory. Packaging tools can automatically generate `Manifest-Version` and some other metadata. For applications run via `java -jar`, the most important attribute in this lesson is `Main-Class`.

## 2. Manifest Structure and Basic Rules

A manifest consists of sections. The main section is at the top of the file; after a blank line, subsequent sections can describe individual entries or groups of resources.

Example:

```text
Manifest-Version: 1.0
Main-Class: com.example.Application
Implementation-Title: Order Service
Implementation-Version: 2.4.0

Name: com/example/
Specification-Title: Order API
Specification-Version: 2.4
```

Key points to remember:

- Each attribute has the form `Name: Value`.
- A blank line separates the main section from the next section.
- Attribute names are case-insensitive in the manifest format; values such as Java class names remain case-sensitive.
- A long manifest line can be continued on the following line by starting the next line with a single space. This is the continuation-line rule of the manifest format.
- Manifests use UTF-8 encoding under the modern specification; when authoring files manually, prefer JDK tools or build plugins to avoid formatting bugs.
- `Manifest-Version`, if present, must be the first attribute in the main section.

In practice, let the `jar` tool, Gradle, or Maven generate the manifest rather than writing the file manually. The tools handle archive formatting and attributes according to specification.

## 3. What Does `Main-Class` Mean?

`Main-Class` is the manifest attribute pointing to the class that the Java launcher uses as the entry point when running a JAR via `java -jar`.

Example:

```text
Main-Class: com.example.Application
```

The value must be the **binary name** of the Java class—typically the package name plus class name separated by dots. Do not append `.class`, do not use `/` path separators, and do not write the JAR filename.

Given the source code:

```java
package com.example;

public class Application {
    public static void main(String[] args) {
        System.out.println("Application started");
    }
}
```

The correct name in the manifest is:

```text
Main-Class: com.example.Application
```

The following values are wrong:

```text
Main-Class: com/example/Application.class
Main-Class: Application.class
Main-Class: com.example.Application.class
```

If a class is in the default package, the value is just the class name, though real applications should place classes inside named packages to avoid collisions and organize source code better.

## 4. The Main-Class Needs a Suitable `main` Method

In the traditional Java application model, the entry-point class usually provides:

```java
public static void main(String[] args)
```

Complete example:

```java
package com.example;

public class Application {
    public static void main(String[] args) {
        System.out.println("Application started");

        for (String arg : args) {
            System.out.println("Argument: " + arg);
        }
    }
}
```

`main` is a `static` method because the launcher needs to invoke it without instantiating the main class. `String[] args` holds the arguments passed to the application.

Recent Java versions have expanded certain launch rules in their respective language/runtime releases, but `public static void main(String[] args)` remains the standard, broadly compatible choice for traditionally packaged applications.

Declaring `Main-Class` does not cause the compiler to check that the class has a valid `main` method. A JAR can still be created with an invalid manifest value; the error usually appears only at runtime.

## 5. Project Structure and Class File Location

Suppose a project has the structure:

```text
application/
├── src/
│   └── main/
│       └── java/
│           └── com/
│               └── example/
│                   └── Application.java
├── build.gradle
└── settings.gradle
```

After compilation, the class file typically resides at:

```text
build/classes/java/main/com/example/Application.class
```

When packaged, the JAR needs to contain the corresponding entry:

```text
com/example/Application.class
```

The manifest does not point to a filesystem path on the build machine. It stores the logical class name so the launcher can locate the class through the application's classpath.

If the manifest declares `com.example.Application` but the JAR does not contain that class and nothing else on the classpath provides it, the launcher/JVM cannot load the entry point.

## 6. Creating an Executable JAR with the `jar` Tool

The JDK provides the `jar` command to create and manipulate JARs.

Suppose the main class was compiled into the `out` directory:

```text
out/
└── com/example/Application.class
```

You can create a JAR and set `Main-Class` using the `--main-class` option:

```bash
jar --create \
    --file application.jar \
    --main-class com.example.Application \
    -C out .
```

Meaning:

- `--create`: creates a new archive.
- `--file application.jar`: output JAR filename.
- `--main-class com.example.Application`: writes the `Main-Class` attribute into the manifest.
- `-C out .`: changes the working directory of the `jar` operation to `out` and adds that directory's contents to the archive.

Common equivalent short syntax:

```bash
jar cfe application.jar com.example.Application -C out .
```

Here `c` stands for create, `f` specifies the archive file, and `e` declares the entry point. You can check the help for your JDK version with:

```bash
jar --help
```

After creation, inspect the contents:

```bash
jar tf application.jar
```

Read the manifest:

```bash
unzip -p application.jar META-INF/MANIFEST.MF
```

`unzip` is a common system utility though not necessarily installed on every machine. You can open the JAR with a ZIP tool or use Java APIs to read the manifest if `unzip` is unavailable.

Run the application:

```bash
java -jar application.jar
```

Pass arguments to `main`:

```bash
java -jar application.jar --port 8080 --profile local
```

Arguments after the JAR name are passed to `String[] args`.

## 7. How Running a JAR with `java -jar` Differs from `-cp`

There are two common ways to launch:

### 7.1. Using `java -jar`

```bash
java -jar application.jar
```

The launcher reads `Main-Class` from the JAR's manifest to determine the entry-point class. When `-jar` is used, ordinary classpath settings on the command line or the `CLASSPATH` environment variable are not used as they are in `-cp` mode; the specified JAR is the primary source of user classes, along with locations declared via manifest `Class-Path` if present.

### 7.2. Using `-cp` and Specifying the Main Class Explicitly

```bash
java -cp "application.jar:lib/*" com.example.Application
```

On Windows, use `;`:

```powershell
java -cp "application.jar;lib\*" com.example.Application
```

In this mode, the caller specifies the classpath and main class name directly. `Main-Class` in the manifest is not used to pick the entry point.

| Launch Method | Where Entry Point Comes From | Where Classpath Comes From |
|---|---|---|
| `java -jar application.jar` | Manifest `Main-Class` | The specified JAR and manifest `Class-Path` |
| `java -cp ... com.example.Application` | Class name on the command line | The `-cp`/`-classpath` value |

When you need explicit custom classpath control, `-cp` is usually suitable. When you want users to run a JAR with one simple command, `-jar` and manifest `Main-Class` are more convenient.

## 8. `Main-Class` Does Not Bundle Dependencies Automatically

This is a frequent point of confusion: a JAR with `Main-Class` only knows which class to invoke first. It does not automatically contain external libraries used by the application.

Example:

```text
application.jar
  └── com/example/Application.class

lib/
  ├── jackson-databind.jar
  └── logging-api.jar
```

If `Application` uses Jackson and a logging API, running only:

```bash
java -jar application.jar
```

may fail with `NoClassDefFoundError` or a class-loading error because dependencies are absent from the runtime classpath.

Several solutions exist:

1. Declare dependencies in manifest `Class-Path`.
2. Run the application via a script that builds the proper classpath.
3. Create a fat/uber JAR containing dependencies (mindful of resources and licenses).
4. Package the application in a distribution layout with a `lib/` directory and launch scripts.

Which option to choose depends on distribution goals, artifact size, library updatability, and deployment requirements.

## 9. Manifest `Class-Path`

The `Class-Path` attribute in a manifest can add JAR/directory locations required by the application. The value is a space-separated list of URLs. Relative references are interpreted relative to the URL of the JAR containing the manifest.

Example layout:

```text
distribution/
├── application.jar
└── lib/
    ├── jackson-databind.jar
    └── logging-api.jar
```

Manifest inside `application.jar`:

```text
Manifest-Version: 1.0
Main-Class: com.example.Application
Class-Path: lib/jackson-databind.jar lib/logging-api.jar
```

When a user runs `java -jar application.jar` from this distribution, the launcher can locate dependencies via the relative URLs declared in `Class-Path`.

Important points:

- Entries are separated by spaces, not by `:` or `;` as on a command-line classpath.
- References are resolved relative to the location of the JAR containing the manifest.
- Because these are URL references, names with special characters or spaces must follow appropriate URL encoding rules.
- Never hard-code machine-dependent absolute paths such as `C:\Users\...` or `/home/alice/...` into a release manifest.
- `Class-Path` is not a full dependency management mechanism like Maven/Gradle; it merely points to runtime locations.

When configuring via a build tool, let the plugin generate this attribute instead of concatenating OS-dependent strings manually.

### 9.1. `Class-Path` Is Not a Wildcard

Do not assume the manifest supports wildcard syntax such as:

```text
Class-Path: lib/*
```

the way the launcher handles `-cp lib/*`. Manifest `Class-Path` uses explicit URL references. If many JARs are needed, list each JAR individually or use a launch script that builds the classpath.

### 9.2. Keep Dependency Paths Relative

For a distribution:

```text
app/
├── bin/
│   ├── app
│   └── app.bat
├── lib/
│   ├── application.jar
│   └── dependency-a.jar
└── conf/
```

The `bin/app` or `bin/app.bat` script can resolve the installation directory and construct the classpath. This is usually more flexible than writing absolute paths into a manifest, especially when users install the application in different locations.

## 10. Creating an Executable JAR with Gradle

With the Gradle Java plugin, you can configure the `jar` task's manifest using `manifest.attributes`.

Groovy DSL example:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

tasks.named('jar') {
    manifest {
        attributes(
            'Main-Class': 'com.example.Application',
            'Implementation-Title': 'Example Application',
            'Implementation-Version': project.version
        )
    }
}
```

When running:

```bash
./gradlew jar
```

Gradle writes the JAR in the build directory, typically:

```text
build/libs/<project-name>-1.0.0.jar
```

Verify the manifest:

```bash
jar --list --file build/libs/application-1.0.0.jar
```

To read the manifest contents, use `unzip -p` or open the archive with a ZIP tool. Run:

```bash
java -jar build/libs/application-1.0.0.jar
```

Actual filenames depend on `archiveBaseName`, version, classifier, and archive task configuration.

### 10.1. Gradle Kotlin DSL

In `build.gradle.kts`:

```kotlin
plugins {
    java
}

group = "com.example"
version = "1.0.0"

tasks.jar {
    manifest {
        attributes(
            mapOf(
                "Main-Class" to "com.example.Application",
                "Implementation-Title" to "Example Application",
                "Implementation-Version" to project.version
            )
        )
    }
}
```

The Groovy and Kotlin examples differ only in DSL; both configure the JAR archive's manifest.

### 10.2. Configuring `Class-Path` in Gradle

If a distribution places dependencies in a `lib/` directory alongside the application JAR, you can add the `Class-Path` attribute:

```groovy
tasks.named('jar') {
    manifest {
        attributes(
            'Main-Class': 'com.example.Application',
            'Class-Path': configurations.runtimeClasspath.files
                .collect { "lib/${it.name}" }
                .join(' ')
        )
    }
}
```

This snippet illustrates generating a list of relative JAR names. It only works if the distribution process actually copies the dependencies into `lib/` with matching filenames and paths. In complex builds, use the application/distribution plugin or explicit archive/publication configuration instead of assuming filenames and paths.

Do not write `configurations.runtimeClasspath.files` directly as absolute paths on the build machine. Those paths are meaningless when the JAR moves to another machine.

### 10.3. Gradle's Application Plugin

The Gradle Application plugin lets you declare the main class:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'com.example.Application'
}
```

This plugin provides:

- A `run` task to run the application in the development environment.
- Generation of an application distribution with `bin/` and `lib/` directories.
- Generation of launch scripts for Unix-like systems and Windows.
- Inclusion of the main class in the launch scripts.

Example:

```bash
./gradlew run
./gradlew installDist
```

After `installDist`, the distribution typically lives in `build/install/<application-name>/`. Users can run the scripts inside `bin/`.

`application.mainClass` configures the entry point for the `run` task and application start scripts. If the goal is a single JAR launched with `java -jar`, you still must configure the JAR's manifest properly and handle dependencies. The Application plugin does not automatically turn a standard JAR into a fat JAR containing all dependencies.

## 11. Creating an Executable JAR with Maven

The Maven JAR Plugin allows setting `Main-Class` in the manifest via `archive/manifest/mainClass`.

`pom.xml` example:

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
            <mainClass>com.example.Application</mainClass>
          </manifest>
        </archive>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Run:

```bash
mvn package
```

The artifact is typically created at:

```text
target/<artifactId>-<version>.jar
```

Inspect the manifest inside the JAR, then run:

```bash
java -jar target/application-1.0.0.jar
```

Actual filenames depend on `artifactId`, version, and Maven's final name configuration.

### 11.1. Adding Other Manifest Attributes in Maven

Additional attributes can be configured:

```xml
<archive>
  <manifest>
    <mainClass>com.example.Application</mainClass>
  </manifest>
  <manifestEntries>
    <Implementation-Title>Example Application</Implementation-Title>
    <Implementation-Version>${project.version}</Implementation-Version>
    <Implementation-Vendor>Example Team</Implementation-Vendor>
  </manifestEntries>
</archive>
```

`manifestEntries` lets you add custom entries. Never put secrets, tokens, or passwords in the manifest because the manifest is inside the artifact and readable by any recipient.

## 12. Maven Assembly and Executable Archives with Dependencies

The Maven JAR Plugin creates a standard JAR from project outputs. If the application requires external dependencies, several packaging options exist:

- Manifest `Class-Path` pointing to a `lib/` directory in a distribution.
- Maven Assembly Plugin creating a ZIP/TAR containing the application and libraries.
- Maven Shade Plugin creating an uber/fat JAR by merging dependency contents into one archive.

### 12.1. Using Manifest `Class-Path` with Maven

The Maven JAR Plugin can add the dependency classpath to the manifest via `addClasspath` and `classpathPrefix`:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-jar-plugin</artifactId>
  <version>3.4.2</version>
  <configuration>
    <archive>
      <manifest>
        <mainClass>com.example.Application</mainClass>
        <addClasspath>true</addClasspath>
        <classpathPrefix>lib/</classpathPrefix>
      </manifest>
    </archive>
  </configuration>
</plugin>
```

The plugin generates the `Class-Path` attribute from the dependency classpath according to configuration. However, generating the manifest alone is not enough: the distribution must copy dependencies to the matching `lib/` directory and preserve matching names.

Consequently, real projects typically pair this with an Assembly/Distribution plugin to produce a layout like:

```text
application-distribution/
├── application.jar
└── lib/
    ├── dependency-a.jar
    └── dependency-b.jar
```

### 12.2. Using a Fat/Uber JAR

A fat JAR (also called an uber JAR) contains the application's classes and resources together with dependencies inside one archive. The application then usually needs only a single JAR file to run, provided the archive is packaged correctly and needs no external native libraries or resources.

The Maven Shade Plugin is a popular tool for creating uber JARs. Configuration usually includes:

- Selecting input artifacts.
- Merging dependency contents.
- Setting `Main-Class` in the manifest via a manifest transformer.
- Handling duplicate resources, service descriptors, and JAR signatures.

Condensed configuration example:

```xml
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
            <mainClass>com.example.Application</mainClass>
          </transformer>
        </transformers>
      </configuration>
    </execution>
  </executions>
</plugin>
```

The plugin version in this example is illustrative; projects should align versions per build policy. Shade has many other options and must be configured carefully when dependencies share resource names.

### 12.3. Risks When Building a Fat JAR

Simply unpacking every dependency and combining files into one JAR is not always safe:

- Multiple libraries may share the same resource paths.
- `META-INF/services` may need merging instead of overwriting.
- Signature files in `META-INF` may become invalid once archive contents change.
- Duplicate packages/classes can cause shadowing or linkage errors.
- Dependency licenses and notices must be retained per distribution requirements.
- Native libraries or files required outside the archive may not work as expected.

Therefore, test the artifact after shading, particularly service loading, logging providers, JDBC drivers, and frameworks that rely on resource metadata.

## 13. Manifest and the Java Module System (JPMS)

A JAR can be a classpath JAR or a modular JAR containing `module-info.class`. These two launch models must be distinguished.

For traditional classpath applications:

```bash
java -jar application.jar
```

the launcher uses `Main-Class` in the manifest.

For modular applications, the launcher can use the module path and specify the module/entry point:

```bash
java --module-path mods -m com.example.app/com.example.Application
```

`-m`/`--module` specifies the module and can include the main class name after `/`. The module descriptor declares the module name, `requires`, `exports`, and related information.

A modular JAR can carry module main-class metadata when built/configured appropriately. Manifest `Main-Class` and module entry-point metadata are related, but should not be confused with declaring `module-info.java`. When releasing a modular application, verify packaging and JPMS launch commands rather than checking `Main-Class` alone.

## 14. Inspecting the Manifest After Packaging

Do not just read the build script configuration and assume the manifest is right. Inspect the generated archive.

### 14.1. Listing JAR Contents

```bash
jar tf application.jar
```

Ensure it includes:

```text
META-INF/MANIFEST.MF
com/example/Application.class
```

### 14.2. Reading the Manifest

You can use:

```bash
unzip -p application.jar META-INF/MANIFEST.MF
```

Or extract the archive and open `META-INF/MANIFEST.MF` in a text editor.

Check:

- Whether `Main-Class` is present.
- Whether the class name has the exact package and casing.
- Whether it was overwritten by another plugin's configuration.
- Whether `Class-Path` points to the exact locations of distributed dependencies.
- That no attributes contain secret information.

### 14.3. Inspecting the Main Class

```bash
javap -classpath application.jar -public com.example.Application
```

This command checks whether the class exists and which public methods are declared. To confirm `main` has the right signature, inspect the output for `public static void main(java.lang.String[])`.

### 14.4. Test-Running the Artifact

```bash
java -jar application.jar
```

Check exit codes, startup logs, and basic behavior. If the application needs environment variables or runtime configuration, supply the corresponding test environment.

## 15. Common Errors When Running an Executable JAR

| Message / Symptom | Common Cause | How to Fix |
|---|---|---|
| `no main manifest attribute` | Manifest lacks `Main-Class` | Configure manifest in Gradle/Maven or recreate with `jar --main-class` |
| `Could not find or load main class` | Wrong class name, class missing from JAR/classpath, or package mismatch | Check `Main-Class`, `jar tf`, and binary class name |
| `Main method not found` or entry-point error | Class exists but lacks a `main` method accepted by the launcher | Check `public static void main(String[] args)` signature and JDK in use |
| `NoClassDefFoundError` | Missing runtime dependency | Add dependencies via manifest `Class-Path`, distribution script, or fat JAR |
| `ClassNotFoundException` | Classloader cannot find requested class at runtime | Check runtime classpath and dependencies |
| Runs in IDE but fails with `java -jar` | IDE constructs full classpath, while JAR only has project output | Bundle dependencies or create a distribution with `lib/` |
| Manifest has `Class-Path` yet JAR still missing | Relative path does not match archive location or dependency was not copied | Check distribution layout and manifest URLs |
| JAR runs wrong library version | Runtime classpath contains older JAR or duplicate classes | Inspect class origin and dependency graph |
| Service provider disappears after creating fat JAR | `META-INF/services` was overwritten | Use appropriate transformer/merge strategy and test `ServiceLoader` |
| `Invalid signature file digest` or signature error | Old signature files remain in archive after shading | Handle signatures per plugin guide and re-sign final artifact if needed |
| Modular app reports module errors | Confused classpath with module path or invalid module descriptor | Check `module-info`, module path, and `-m` command |

## 16. Workflow for Creating and Releasing an Executable JAR

A reliable workflow can include:

1. **Identify the entry point:** choose the main class and ensure it has an appropriate `main` method.
2. **Compile:** generate class files with the right package and target bytecode version.
3. **Configure the manifest:** declare `Main-Class` and required metadata.
4. **Decide dependency packaging:** standard JAR with manifest `Class-Path`, application distribution, or fat JAR.
5. **Package:** use Gradle/Maven or JDK `jar` to build the artifact.
6. **Inspect the archive:** verify manifest, class entries, resources, and dependency layout.
7. **Run smoke tests:** launch the artifact with the exact command users will run.
8. **Verify portability:** run in an environment resembling the target machine, without relying on absolute paths from the build machine.
9. **Release:** publish the artifact along with launch command docs, runtime configuration, and JDK requirements.

## 17. Minimal Complete Example

Given source code:

```text
src/main/java/com/example/Application.java
```

Contents:

```java
package com.example;

public class Application {
    public static void main(String[] args) {
        String environment = args.length == 0 ? "local" : args[0];
        System.out.println("Starting application in " + environment);
    }
}
```

With Gradle:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

tasks.named('jar') {
    manifest {
        attributes('Main-Class': 'com.example.Application')
    }
}
```

Build and run:

```bash
./gradlew clean jar
java -jar build/libs/<project-name>-1.0.0.jar staging
```

With Maven, add the `maven-jar-plugin` configuration with `mainClass` as shown above, then:

```bash
mvn clean package
java -jar target/<artifactId>-1.0.0.jar staging
```

Example output:

```text
Starting application in staging
```

This minimal example has no external dependencies. If libraries are added, design the runtime classpath or distribution accordingly.

## 18. Principles to Remember

- The manifest sits inside the JAR at `META-INF/MANIFEST.MF`.
- `Main-Class` is the binary name of the entry-point class, not a `.class` file path.
- The main class must have a `main` method compatible with the launcher being used.
- `java -jar app.jar` reads the entry point from the manifest; `java -cp ... MainClass` takes the entry point from the command line.
- `Main-Class` does not automatically embed dependencies.
- `Class-Path` in the manifest uses space-separated URL references interpreted relative to the JAR containing the manifest.
- Gradle can configure the `jar` task manifest; the Maven JAR Plugin can configure `mainClass`.
- Gradle's Application plugin provides the `run` task and application distribution/start scripts; do not assume a standalone JAR already contains all dependencies.
- Fat JARs must handle duplicate resources, service descriptors, signatures, and licenses.
- Always inspect the manifest and test-run the packaged artifact rather than only running from the IDE.

The manifest is where metadata needed for launchers and other tools to understand a JAR resides. When `Main-Class` is declared properly, users can launch the JAR with a uniform command. For the application to run on another machine, the build must also ensure dependencies, resources, configuration, and the runtime environment are distributed properly.
