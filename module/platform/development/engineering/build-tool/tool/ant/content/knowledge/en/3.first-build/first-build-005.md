# Packaging and Running Your First JAR

After compiling Java source code, the next step is usually packaging the compiled classes into a JAR file for easier distribution and execution. With Apache Ant, the `jar` task creates an archive in JAR format; the `java` task can run a main class or run a JAR directly. If you want users to launch the application using the short `java -jar` command, the JAR needs to declare the entry-point class in its manifest.

This lesson builds a small Java application, uses Ant to compile it, packages it into an executable JAR, and runs the application. Through this, you will understand JAR structure, the role of the manifest, how to pass arguments, and how to handle dependencies when an application needs external libraries.

## 1. What is a JAR?

A JAR (Java Archive) is a ZIP-format archive file used to bundle Java components into a single package. A JAR can contain:

- Compiled `.class` bytecode files.
- Application resources such as configurations, images, sample data, and text files.
- Metadata in the `META-INF/` directory, including the manifest.
- Digital signatures or additional metadata in cases where origin and integrity verification are needed.

For example, instead of sending multiple directories full of individual class files, you can distribute a single `hello-ant.jar` file. The JVM reads classes inside a JAR just as it reads classes from a classpath directory.

A regular JAR can be used as a library by other applications. An **executable JAR** (a JAR that can be launched directly) also declares a main class in its manifest so Java knows which `main` method to call.

These concepts are related but not identical:

| JAR Type | Contents and Usage |
|---|---|
| Library JAR | Contains classes and resources for other applications to place on the classpath |
| Application JAR | Contains the classes of an application; can be run via classpath and main class name |
| Executable JAR | Has a manifest declaring `Main-Class`, runnable via `java -jar` |

Having a `.jar` extension does not automatically mean a file can be run with `java -jar`. Without a valid `Main-Class` in the manifest, Java does not know the application's entry point.

## 2. Preparing the Sample Java Application

Create a project directory with the following structure:

```text
hello-ant/
├── build.xml
└── src/
    └── com/
        └── example/
            └── hello/
                └── Main.java
```

File `Main.java`:

```java
package com.example.hello;

public class Main {

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Ant";
        System.out.println("Xin chào, " + name + "!");
    }
}
```

The class has one method:

```java
public static void main(String[] args)
```

This is the entry point the Java launcher can invoke. When running the program, arguments following the class name or JAR name are passed into the `args` array. In this example, if the user passes an argument, the program prints a greeting with that value; otherwise, it defaults to `Ant`.

The package name and file location must match. With `package com.example.hello`, the source code lives in `com/example/hello`; after compilation, the bytecode file will reside in the corresponding path beneath the output directory.

## 3. Writing build.xml to Compile and Package

Create `build.xml` in the project root directory:

```xml
<project name="hello-ant" default="jar" basedir=".">

    <property name="src.dir" location="${basedir}/src"/>
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${basedir}/dist"/>
    <property name="jar.file" location="${dist.dir}/hello-ant.jar"/>

    <property name="main.class" value="com.example.hello.Main"/>
    <property name="java.version" value="17"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac
            srcdir="${src.dir}"
            destdir="${classes.dir}"
            includeantruntime="false"
            encoding="UTF-8"
            source="${java.version}"
            target="${java.version}"/>
    </target>

    <target name="jar" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${jar.file}" basedir="${classes.dir}">
            <manifest>
                <attribute
                    name="Main-Class"
                    value="${main.class}"/>
            </manifest>
        </jar>
        <echo message="Created ${jar.file}"/>
    </target>

    <target name="run" depends="jar">
        <java jar="${jar.file}" fork="true" failonerror="true"/>
    </target>

</project>
```

This example uses Java 17 as an illustrative source/bytecode level. Change the `java.version` property to match the JDK and Java level supported by your project. The `source` and `target` values must be supported by the compiler in use; on newer JDKs, consider the `release` attribute of the `javac` task to constrain platform APIs to the target version as well when supported by your Ant version.

### Role of Each Part

**Properties**

- `src.dir`: source code directory.
- `build.dir`: directory containing intermediate outputs.
- `classes.dir`: location where compiled bytecode is saved.
- `dist.dir`: location holding distributable artifacts.
- `jar.file`: output JAR path.
- `main.class`: fully qualified name of the class containing the `main` method, including its package.
- `java.version`: Java level used for compilation.

Declaring paths via properties allows changing the project layout in one place. Ant properties are generally immutable once set; you can pass different values from the command line to override defaults when running a build.

**Target `clean`**

`delete` removes old outputs so you can rebuild from scratch. This target is not strictly required before every compile, but it is useful when you want to clear out stale bytecode or JARs left over from a previous configuration.

**Target `compile`**

`mkdir` creates the destination directory if it does not exist yet. The `javac` task compiles Java files found in `src.dir` and writes bytecode into `classes.dir`.

The `includeantruntime="false"` attribute prevents inadvertently adding Ant's internal libraries to the compilation classpath. For projects with dependencies, declare the application classpath explicitly using a nested `<classpath>` element.

**Target `jar`**

This target depends on `compile`, so Ant performs compilation before packaging. The `jar` task takes the contents of `classes.dir` and creates `hello-ant.jar`.

The nested `<manifest>` element adds metadata to the JAR. The `Main-Class` attribute specifies the main class the Java launcher should invoke. Its value must be a fully qualified class name, such as `com.example.hello.Main`, not a file path like `com/example/hello/Main.class`.

**Target `run`**

The `run` target depends on `jar`, so the application is compiled and packaged before running. The `jar` attribute of the `java` task tells Ant to run that JAR; `fork="true"` runs it in a separate JVM process, and `failonerror="true"` fails the build if the program exits with an error.

## 4. Running the Build and Creating the JAR

Open a terminal in the `hello-ant` directory. First, verify the tools:

```bash
ant -version
java -version
javac -version
```

Ant must be runnable, and the build environment needs a compatible JDK. If only a JRE is present or no suitable compiler is available, the `compile` target may fail.

Run the default target:

```bash
ant
```

Because the project declares `default="jar"`, this command is equivalent to:

```bash
ant jar
```

If the build succeeds, the project directory looks like:

```text
hello-ant/
├── build/
│   └── classes/
│       └── com/
│           └── example/
│               └── hello/
│                   └── Main.class
├── dist/
│   └── hello-ant.jar
├── build.xml
└── src/
    └── com/
        └── example/
            └── hello/
                └── Main.java
```

In this structure:

- `src/` is the source code managed by developers.
- `build/classes/` is the intermediate compilation output.
- `dist/` is where the JAR for distribution is stored.

You can also pass property values when running Ant:

```bash
ant -Djava.version=17 clean jar
```

This command sets the Java level to 17 for this run, then runs `clean` and `jar`. If you change it to another version, the JDK in use must support that level.

## 5. Inspecting the Contents Inside the JAR

Because a JAR is a ZIP archive, you can inspect its contents using the `jar` tool included with the JDK:

```bash
jar tf dist/hello-ant.jar
```

The output should look similar to:

```text
META-INF/
META-INF/MANIFEST.MF
com/
com/example/
com/example/hello/
com/example/hello/Main.class
```

Things to verify:

1. `Main.class` is present under the path matching its package.
2. `META-INF/MANIFEST.MF` exists.
3. The manifest has the `Main-Class` attribute with the exact main class name.

You can view the manifest by extracting the JAR or using a ZIP utility. Its contents will look like:

```text
Manifest-Version: 1.0
Main-Class: com.example.hello.Main
```

Ant generates a valid manifest automatically when using the nested `<manifest>` element; you do not need to concatenate strings or handle manifest line formatting yourself.

## 6. Running the Executable JAR

When a JAR has `Main-Class`, you can run it from the terminal:

```bash
java -jar dist/hello-ant.jar
```

Output:

```text
Xin chào, Ant!
```

Pass arguments to the program by placing them after the JAR path:

```bash
java -jar dist/hello-ant.jar Java
```

Output:

```text
Xin chào, Java!
```

The `java -jar` command reads `Main-Class` from the manifest and invokes that class's `main` method. Values after the JAR name are passed as elements of `String[] args`.

You can also run it through Ant:

```bash
ant run
```

If you want to pass a fixed argument in the target, add a nested `<arg>` element:

```xml
<target name="run" depends="jar">
    <java jar="${jar.file}" fork="true" failonerror="true">
        <arg value="Java"/>
    </java>
</target>
```

The argument in this example is passed to the application, not as a configuration parameter to Ant.

## 7. Including Resources in the JAR

Real-world applications often need configuration files or other resources. These files must be included in the JAR if the program reads them from the classpath.

Suppose the project also has:

```text
src/
├── com/example/hello/Main.java
└── config/
    └── greeting.txt
```

You can extend the `compile` target to copy resources into the same output directory:

```xml
<target name="compile">
    <mkdir dir="${classes.dir}"/>

    <javac
        srcdir="${src.dir}"
        destdir="${classes.dir}"
        includeantruntime="false"
        encoding="UTF-8"
        source="${java.version}"
        target="${java.version}"/>

    <copy todir="${classes.dir}">
        <fileset dir="${src.dir}">
            <exclude name="**/*.java"/>
        </fileset>
    </copy>
</target>
```

Because the `jar` task packages the entire contents of `classes.dir`, `config/greeting.txt` is included in the JAR as well. This approach fits a small example layout. In larger projects, separate source code and resources into two clear directories, such as `src/main/java` and `src/main/resources`, and configure `javac` and `copy` for each directory.

When reading a resource inside a JAR, the application should use a classloader, for example:

```java
try (var input = Main.class.getClassLoader()
        .getResourceAsStream("config/greeting.txt")) {
    if (input == null) {
        throw new IllegalStateException("greeting.txt not found");
    }
    // Read content from input
}
```

Resource paths are resolved from the classpath root, not from the terminal's working directory.

## 8. JARs with External Dependencies

By default, the `jar` task packages the files specified in `basedir` or its filesets. It **does not automatically bundle dependency JARs** used by the application into the output JAR.

For example, if the source code references a library located in `lib/example-library.jar`, two separate tasks must be handled:

1. Include the library on the classpath when compiling and running.
2. Make it possible for the JVM to locate the library when users launch the packaged application.

A common approach is to distribute the application JAR alongside a `lib/` directory and declare `Class-Path` in the manifest.

Suppose the project layout is:

```text
hello-ant/
├── build.xml
├── lib/
│   └── example-library.jar
└── src/
    └── com/example/hello/Main.java
```

Declare the dependency path:

```xml
<path id="application.classpath">
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>
```

Add the classpath to the `javac` task:

```xml
<javac
    srcdir="${src.dir}"
    destdir="${classes.dir}"
    includeantruntime="false"
    encoding="UTF-8">
    <classpath refid="application.classpath"/>
</javac>
```

When packaging, copy dependencies into the distribution directory and declare relative paths in the manifest:

```xml
<target name="jar" depends="compile">
    <mkdir dir="${dist.dir}/lib"/>

    <copy todir="${dist.dir}/lib">
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
    </copy>

    <jar destfile="${jar.file}" basedir="${classes.dir}">
        <manifest>
            <attribute
                name="Main-Class"
                value="${main.class}"/>
            <attribute
                name="Class-Path"
                value="lib/example-library.jar"/>
        </manifest>
    </jar>
</target>
```

If there are multiple dependencies, the `Class-Path` value contains space-separated relative URIs, for example:

```text
Class-Path: lib/example-library.jar lib/logging.jar
```

Paths are resolved relative to the location of the application JAR. Thus, if `hello-ant.jar` is in `dist/`, the library at `dist/lib/example-library.jar` can be referenced as `lib/example-library.jar`. Do not write absolute paths from a developer's machine, because other machines will not have the same directory layout.

### Should You Create a Fat JAR?

Some projects want to create a single JAR containing both application classes and dependency contents. This packaging approach is often called a **fat JAR** or **uber JAR**.

The simple `jar` task above does not automatically create a fat JAR. It is possible to merge contents from dependencies using filesets or appropriate packaging mechanisms, but this must be handled carefully:

- Multiple dependencies may contain files with colliding names.
- Service provider files in `META-INF/services` may need to be merged rather than overwritten.
- Old digital signatures in `META-INF` may become invalid once JAR contents are altered.
- Library manifests may contain attributes inappropriate for merging.
- Dependency licenses and notices must still be distributed as required.

For small applications, an application JAR paired with a `lib/` directory is easier to understand and control. Only create a fat JAR when the project truly needs that distribution format and has rules for handling dependency metadata.

## 9. Running a JAR via Classpath Without Using the Manifest

Not every JAR needs an executable manifest. If a JAR is only a library or you want to specify the main class yourself, you can run it via the classpath:

```bash
java -cp dist/hello-ant.jar com.example.hello.Main
```

When there are external dependencies, add them to the classpath. The classpath entry separator is a semicolon on Windows and a colon on Linux/macOS:

```text
Windows: java -cp "dist/hello-ant.jar;dist/lib/*" com.example.hello.Main
Linux/macOS: java -cp "dist/hello-ant.jar:dist/lib/*" com.example.hello.Main
```

In `java -jar` mode, Java uses the manifest to find the main class and the JAR's classpath; external classpath options are not applied in the usual way as when running with `-cp`. Therefore, choose a launch method matching how the application and its dependencies are distributed.

In Ant, you can use the `java` task with `classname` and a nested classpath:

```xml
<target name="run-with-classpath" depends="compile">
    <java
        classname="${main.class}"
        fork="true"
        failonerror="true">
        <classpath>
            <pathelement location="${classes.dir}"/>
            <fileset dir="lib">
                <include name="*.jar"/>
            </fileset>
        </classpath>
    </java>
</target>
```

This invokes the main class directly from compiled output and dependencies; it does not require a `Main-Class` manifest. This is also a useful way to test the application before packaging.

## 10. Common Errors

| Error or Symptom | Common Cause | Resolution |
|---|---|---|
| `no main manifest attribute` | Manifest lacks `Main-Class` | Add nested `<manifest>` and declare the exact main class name |
| `Could not find or load main class` | Incorrect class name, package, or classpath | Check `Main-Class`, `.class` location, and package structure |
| `Main method not found` | Class lacks a `main` method with the exact signature | Declare `public static void main(String[] args)` |
| `UnsupportedClassVersionError` | JAR was compiled with a newer Java level than the running JVM supports | Use a compatible JVM or compile targeting a lower Java level |
| `ClassNotFoundException` or `NoClassDefFoundError` | Missing dependency at runtime | Check manifest `Class-Path`, `lib/` directory, or launch classpath |
| JAR is created but lacks application classes | `basedir` points to wrong directory or compile output is empty | Check `destdir` of `javac` and `basedir` of the `jar` task |
| Resource not found | Resource was not copied into the JAR or resource path is wrong | Inspect JAR contents with `jar tf` and check classloader path |
| Runs inside Ant but fails when distributed | Ant provides classpath entries or configuration missing from the distribution package | Test independently with `java -jar` in a clean environment |

An effective diagnostic workflow:

1. Run `ant clean jar` to regenerate outputs from current source code.
2. Use `jar tf dist/hello-ant.jar` to check classes and resources.
3. Read `META-INF/MANIFEST.MF` to confirm `Main-Class` and `Class-Path`.
4. Run directly with `java -jar` to isolate packaging issues from Ant target-specific behavior.
5. Compare the JDK version used for compilation with the JVM version used for execution.

Do not rely solely on Ant's `run` target succeeding. The Ant environment might supply additional classpath entries or properties that end users do not have. Test the exact launch command you plan to document in release notes.

## 11. Common Build Workflow

During development, a concise command sequence is:

```bash
ant clean jar
java -jar dist/hello-ant.jar
```

When you only need to compile and recreate the JAR:

```bash
ant jar
```

When you want to run through the build file:

```bash
ant run
```

When inspecting outputs:

```bash
jar tf dist/hello-ant.jar
java -jar dist/hello-ant.jar Java
```

A distribution-ready JAR needs the main class and required resources, a valid manifest, discoverable dependencies, and a Java level compatible with the user's environment. Save the build and run commands in the project's README so other team members can reproduce the result.

## 12. Key Takeaways

- The `javac` task compiles Java source code into bytecode; the `jar` task packages output files into a JAR.
- `Main-Class` in `META-INF/MANIFEST.MF` specifies the class containing the `main` method that the Java launcher invokes.
- `java -jar app.jar` runs an executable JAR; arguments after the JAR path are passed to the program.
- A JAR does not automatically contain external dependencies. You can distribute libraries in a `lib/` directory and declare manifest `Class-Path`, or use a classpath at launch time.
- The `basedir` of the `jar` task determines what gets packaged; inspect the archive with `jar tf` when diagnosing issues.
- A successful build in Ant does not guarantee the package runs standalone. Verify using the exact `java` command end users will execute.

After this lesson, you have a basic workflow for compiling a Java application with Ant, creating an executable JAR, and running it from the terminal. This forms the foundation for packaging applications with more complex resources, dependencies, and release configurations.
