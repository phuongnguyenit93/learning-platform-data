# Running a JAR with `jar`, Classpath, and Manifest Configuration

## 1. JAR, Classpath, and Manifest

A Java program is typically compiled into multiple `.class` files and may require libraries or configuration resources. A JAR (Java ARchive) bundles classes, resources, and metadata into a single ZIP-format archive file for convenient distribution.

Three concepts need to be distinguished:

- **JAR** is a package containing the classes, resources, and metadata of an application or library.
- **Classpath** is the list of locations where the JVM searches for classes and resources. These locations can be class directories, JARs, or supported ZIP files.
- **Manifest** is the metadata file located at `META-INF/MANIFEST.MF` inside a JAR. The manifest can declare the entry-point class, dependency classpath, and version information.

The JDK's `jar` command is used to create, inspect, and manipulate archives. It does not run applications by itself. The Java launcher `java` is the program that starts the JVM and executes a class or JAR.

There are two common ways to launch:

1. `java -jar app.jar`: runs an executable JAR. The manifest needs to declare `Main-Class`; external dependencies can be declared in `Class-Path`.
2. `java -cp ... com.example.Main`: explicitly specifies the classpath and the name of the class containing the `main` method to run.

Apache Ant provides the `<jar>` task to create archives and the `<java>` task to launch Java programs. These tasks can be combined to build and run an application during a build.

## 2. Structure of a Java Application with Dependencies

Suppose an application has a main class, configuration resources, and an external library:

```text
project/
├── build.xml
├── lib/
│   └── gson-2.11.0.jar
└── src/
    └── main/
        ├── java/
        │   └── com/example/Main.java
        └── resources/
            └── app.properties
```

After compiling and packaging, the deployment structure may look like:

```text
build/
├── app.jar
└── lib/
    └── gson-2.11.0.jar
```

`app.jar` contains the application's classes and the `app.properties` resource. The Gson library is kept in a separate JAR under `build/lib`.

This layout does not require unpacking or copying library classes into the main JAR. The manifest can point to the location of dependency JARs so the Java launcher finds them when running the executable JAR.

If you want to create a standalone JAR containing all dependencies, a fat/uber JAR packaging process is required, including handling duplicate resources and library metadata. The basic `<jar>` task only packages the files provided to it; it does not automatically resolve dependencies and merge libraries.

## 3. Manifest and the `Main-Class` Attribute

A manifest typically looks like:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Implementation-Title: Sample Application
Implementation-Version: 1.0.0
```

`Main-Class` specifies the startup class of an executable JAR. The value is the fully qualified class name including the package, using dots and without the `.class` extension.

For example:

- Correct: `com.example.Main`
- Incorrect: `com/example/Main.class`

The specified class must have an appropriate entry-point method:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Application started");
    }
}
```

When running:

```bash
java -jar build/app.jar
```

The Java launcher reads the manifest, retrieves the class name from `Main-Class`, creates a JVM, and calls the `main` method. If the manifest lacks `Main-Class`, you will typically encounter the error:

```text
no main manifest attribute, in build/app.jar
```

An ordinary library JAR does not need `Main-Class`. This attribute is required when you want to run the JAR directly with `java -jar`.

## 4. Manifest `Class-Path` for Locating Dependencies

If the application uses external libraries, the JVM must find those library classes at runtime. The manifest supports the `Class-Path` attribute to declare additional locations.

Example:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/gson-2.11.0.jar
```

When `app.jar` resides in the `build` directory, the `lib/gson-2.11.0.jar` entry is interpreted relative to the location of the JAR containing the manifest. Therefore, the deployment structure must have:

```text
build/
├── app.jar
└── lib/
    └── gson-2.11.0.jar
```

`Class-Path` is a space-separated list of URLs. Entries can be relative paths or valid URLs. For applications distributed as a directory layout, relative paths are usually easier to package and relocate than machine-specific absolute paths.

A few notes:

- Paths are resolved from the location of the JAR declaring the manifest, not the terminal's current working directory.
- Directory and file names must match the actual deployment structure.
- If there are multiple dependencies, list each entry separated by spaces.
- Paths containing spaces must be represented using proper URL encoding; avoid directory names with spaces if unnecessary.
- `Class-Path` does not support wildcard syntax like `lib/*`; declare the required JARs in manifest format.
- The manifest does not download libraries from a Maven repository. Dependencies must be placed where the paths in the manifest can access them.

Example with two dependencies:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/gson-2.11.0.jar lib/logging-api.jar
```

If a dependency is missing or the path is incorrect, the application may start but later throw `ClassNotFoundException` or `NoClassDefFoundError` when code needs that class.

## 5. Creating an Executable JAR with Ant

The `<jar>` task packages the contents of a directory or a set of files into a JAR. The manifest can be declared directly inside the task.

Example `build.xml`:

```xml
<project name="sample-app" default="jar" basedir=".">
    <path id="compile.classpath">
        <pathelement location="lib/gson-2.11.0.jar"/>
    </path>

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="compile">
        <mkdir dir="build/classes"/>
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false">
            <classpath refid="compile.classpath"/>
        </javac>

        <copy todir="build/classes">
            <fileset dir="src/main/resources"/>
        </copy>
    </target>

    <target name="stage-dependencies" depends="compile">
        <mkdir dir="build/lib"/>
        <copy file="lib/gson-2.11.0.jar"
              todir="build/lib"/>
    </target>

    <target name="jar" depends="stage-dependencies">
        <jar destfile="build/app.jar"
             basedir="build/classes">
            <manifest>
                <attribute name="Main-Class"
                           value="com.example.Main"/>
                <attribute name="Class-Path"
                           value="lib/gson-2.11.0.jar"/>
                <attribute name="Implementation-Title"
                           value="Sample Application"/>
                <attribute name="Implementation-Version"
                           value="1.0.0"/>
            </manifest>
        </jar>
    </target>
</project>
```

Main steps:

1. `compile` creates the classes directory and compiles the source code. The compile classpath contains the Gson JAR so the compiler can find the types used by the application.
2. Resources in `src/main/resources` are copied into the classes directory. When packaged, they are included in the JAR alongside the classes.
3. `stage-dependencies` creates `build/lib` and copies the dependency JAR into it.
4. `jar` packages the contents of `build/classes` into `build/app.jar` and writes the manifest.

Run the build:

```bash
ant clean jar
```

Once complete, the deployment directory contains `build/app.jar` and `build/lib/gson-2.11.0.jar`. The `Class-Path` value in the manifest matches this layout.

If the application has no external dependencies, you can omit `Class-Path` and the library-copying step. If there are multiple libraries, add the corresponding entries to the manifest and ensure all JARs are placed in the deployment directory.

## 6. Running an Executable JAR with `java -jar`

Basic syntax:

```bash
java -jar build/app.jar
```

You can pass JVM arguments before `-jar`, and pass application arguments after the JAR name:

```bash
java -Xms256m -Xmx1g -Dapp.profile=production -jar build/app.jar --port 8080
```

In the command above:

- `-Xms256m` and `-Xmx1g` are JVM options.
- `-Dapp.profile=production` sets a Java system property.
- `build/app.jar` is the executable JAR.
- `--port 8080` is an argument passed to the application's `main(String[] args)`.

When using `-jar`, the Java launcher uses `Main-Class` in the manifest to determine the entry point. The runtime classpath of an executable JAR is built from the main JAR and the entries in the manifest's `Class-Path`.

A very common pitfall: if the command has the form `java -cp ... -jar app.jar`, the `-cp`/`-classpath` option is ignored when `-jar` is used. Do not rely on `-cp` on the command line to add dependencies for executable JAR mode; instead, configure manifest `Class-Path` or use direct class launching.

## 7. Running a Class Directly with `-cp`

Not every application needs an executable JAR. You can run the main class directly if you know the classpath and the class name:

```bash
java -cp "build/classes:lib/gson-2.11.0.jar" com.example.Main
```

On Linux and macOS, the separator between classpath entries is a colon `:`. On Windows, use a semicolon `;`:

```bat
java -cp "build\classes;lib\gson-2.11.0.jar" com.example.Main
```

If the `lib` directory contains multiple JARs directly at that level, Java supports a wildcard:

```bash
java -cp "build/classes:lib/*" com.example.Main
```

The `lib/*` wildcard includes JARs directly inside `lib` and does not recursively scan subdirectories. When a classpath contains multiple entries, order can matter if multiple JARs contain classes or resources with the same name; avoid putting duplicate versions on the same classpath.

In this mode, the class name is passed explicitly as `com.example.Main`. The `Main-Class` attribute in a manifest does not determine which class is executed. This approach is suitable when you want to control the classpath directly from scripts, an IDE, or the deployment environment.

Quick comparison:

| Criterion | `java -jar app.jar` | `java -cp ... com.example.Main` |
|---|---|---|
| Entry point | `Main-Class` in the manifest | Class name at the end of the command |
| Classpath | Main JAR and manifest `Class-Path` | Entries specified via `-cp` |
| Ease of distribution | Convenient with a JAR and lib directory layout | Requires a script or classpath configuration |
| JVM arguments | Placed before `-jar` | Placed before the class name |
| Application arguments | Placed after the JAR name | Placed after the class name |

## 8. Using Ant's `java` Task to Run a JAR

Ant has the `<java>` task to execute Java programs. When you want to run an executable JAR, use the `jar` attribute and typically set `fork="true"` to launch a separate JVM:

```xml
<target name="run-jar">
    <java jar="build/app.jar"
          fork="true"
          failonerror="true">
        <jvmarg value="-Xmx1g"/>
        <jvmarg value="-Dapp.profile=production"/>
        <arg value="--port"/>
        <arg value="8080"/>
    </java>
</target>
```

In this example:

- `jar` specifies the executable JAR to run.
- `fork="true"` instructs Ant to create a separate JVM process.
- `failonerror="true"` causes the build to fail if the program returns a non-zero exit code.
- `<jvmarg>` passes arguments to the JVM.
- `<arg>` passes arguments to the application.

When running in `jar` mode, the entry point is read from the manifest. Runtime dependencies should be declared in the JAR's manifest `Class-Path`. Do not treat the task's `classpath` attribute as a way to supplement the classpath in `jar` mode; that attribute is used when running via `classname`.

Run the target:

```bash
ant run-jar
```

If you need to pass an argument containing spaces, use a single `<arg>` element for the entire value and choose `value` or `line` depending on the parameter structure. For user-provided data, avoid concatenating a long shell command string yourself because quoting depends on the operating system.

## 9. Using Ant's `java` Task to Run a Class with a Classpath

If you do not want to use manifest `Main-Class`, you can invoke the class directly using the `classname` attribute:

```xml
<path id="runtime.classpath">
    <pathelement location="build/classes"/>
    <pathelement location="lib/gson-2.11.0.jar"/>
</path>

<target name="run-main">
    <java classname="com.example.Main"
          classpathref="runtime.classpath"
          fork="true"
          failonerror="true">
        <jvmarg value="-Xmx1g"/>
        <arg value="--port"/>
        <arg value="8080"/>
    </java>
</target>
```

In this mode:

- `classname` specifies the class with the `main` method.
- `classpathref` points to a Path containing the classes directory and dependency JARs.
- `<jvmarg>` is for the JVM.
- `<arg>` is for the application.

When a classpath is used across multiple targets, declaring a Path with an `id` avoids repeating configuration. If compile and runtime have different dependencies, separate `compile.classpath` and `runtime.classpath` to accurately represent each scope.

## 10. Inspecting JAR Contents and the Manifest

When a JAR fails to run, you need to verify whether the archive contains the right classes and manifest.

List the contents:

```bash
jar tf build/app.jar
```

Inspect the manifest by extracting the entry's contents:

```bash
unzip -p build/app.jar META-INF/MANIFEST.MF
```

Or use the corresponding ZIP utility on your operating system. The manifest should contain at minimum:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/gson-2.11.0.jar
```

Check:

- Whether the main class is inside the JAR at the path matching its package, e.g., `com/example/Main.class`.
- Whether `Main-Class` has the exact fully qualified class name.
- Whether dependency JARs are located at the correct path relative to the main JAR.
- Whether JAR names in `Class-Path` have the exact case and file extension.
- Whether application resources were copied into the output before creating the JAR.

You can run the application with verbose class loading to find the source from which the JVM loads classes:

```bash
java -verbose:class -jar build/app.jar
```

On newer JDKs, `-Xlog:class+load=info` can also be helpful. Class-loading logs are quite long; search for the failing class to determine which JAR or directory the JVM loaded it from.

## 11. Common Errors When Running JARs

### `no main manifest attribute`

The JAR lacks a `Main-Class` attribute or the manifest was not packaged properly. Add `Main-Class` to the manifest section of the `<jar>` task and rebuild the JAR.

### `Could not find or load main class`

The main class name is wrong, the class has not been compiled, or the classpath does not contain the directory/JAR holding that class. Inspect the package structure and JAR contents with `jar tf`.

### `ClassNotFoundException` or `NoClassDefFoundError`

The application found the main class but is missing another class at runtime. Check runtime dependencies, manifest `Class-Path`, dependency JAR locations, and library versions. A dependency may be needed at runtime even though the compiler found it at build time.

### `java -jar` works on the developer machine but fails on deployment

The developer machine may inadvertently supply dependencies via environment variables, the IDE classpath, or the current directory. Verify the deployment layout using only packaged files and confirm the manifest points to the distributed JARs.

### Added `-cp` but `java -jar` still cannot find dependencies

When `-jar` is used, `-cp` is ignored. Update `Class-Path` in the manifest or switch to running the class with `-cp` and an explicit class name.

### `NoClassDefFoundError: Could not initialize class`

This can be a class initialization failure caused by an exception thrown inside a static initializer during an earlier load attempt. Read the first exception in the log to find the root cause; simply adding a JAR to the classpath will not necessarily fix an initialization error.

### Main class runs but cannot read resources

Verify that resources were copied into the classes directory before packaging and that resource names are referenced as classpath paths, e.g., `app.properties`. If a resource is inside the JAR, the application should load it through the classloader instead of assuming it is an external filesystem file.

### Duplicate dependency versions

Multiple JARs containing the same class can cause the JVM to load an unintended version depending on classpath order. Remove duplicate versions and manage dependencies consistently across build, runtime, and CI.

## 12. Packaging and Deployment Principles

- Set `Main-Class` when a JAR needs to be run directly with `java -jar`.
- Use `Class-Path` to list external dependencies using paths relative to the main JAR.
- Keep the deployment directory layout aligned with the manifest entries.
- Ensure runtime dependencies are distributed with the application or present at the configured location.
- Use `-cp` when you want to specify the classpath and entry point directly from the launch command.
- Do not combine `-jar` while expecting `-cp` to add dependencies.
- In Ant, use `<java jar="...">` for executable JARs and `<java classname="..." classpathref="...">` when running a class directly.
- Distinguish `<jvmarg>` from `<arg>` so JVM options and application arguments are not confused.
- Inspect JAR contents, the manifest, and the deployment layout before releasing.
- Control dependency versions and avoid duplicate classes on the runtime classpath.

The `<jar>` task creates the archive, the manifest determines how an executable JAR starts and locates dependencies, and the Java launcher executes the program. When using `java -jar`, configure `Main-Class` and `Class-Path` to match the deployment layout. When using `-cp`, specify the main class and all required runtime locations. Ant supports both approaches through the `<java>` task, enabling consistent automation of the build and execution workflow.
