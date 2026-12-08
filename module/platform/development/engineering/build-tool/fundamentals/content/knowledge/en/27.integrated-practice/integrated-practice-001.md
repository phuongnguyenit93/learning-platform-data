# Mapping the Manual Build Process of a Small Java Application

Build tools like Gradle or Maven automate many steps: locating source code, invoking the compiler, processing resources, compiling tests, running tests, packaging JARs, and managing dependencies. To understand what a build tool is doing, a useful exercise is to perform those steps manually using the JDK and command line, then record the inputs, tools, outputs, and relationships between each step.

This lesson builds a small Java CLI application without external libraries. We will go from source code to class files, copy resources, compile and run a simple test, create an executable JAR, inspect the archive contents, and run the application. The example uses Java 17 or later so that release 17 can be specified with `javac`.

The goal is not to create a process that replaces Gradle/Maven for large projects. The goal is to clearly understand the tasks that a build tool performs automatically, know which outputs are created where, and be able to diagnose errors when a step fails.

## 1. Overall Map of a Manual Build

A small Java application can go through the following steps:

~~~text
Source files (.java)         Resource files (.properties)
       |                               |
       v                               v
Compile with javac             Copy resources
       |                               |
       v                               |
Class files (.class) <----------------+
       |
       v
Compile test sources
       |
       v
Run test program
       |
       v
Package classes + resources with jar
       |
       v
Executable JAR
       |
       v
Run with java -jar
       |
       v
Application output
~~~

Each step takes specific inputs and produces observable outputs:

| Step | Inputs | Tool | Outputs |
|---|---|---|---|
| Prepare | JDK, source tree, resources, release configuration | Shell and JDK | Output directories |
| Compile main | `.java` files | javac | `.class` files in the classes directory |
| Process resources | `.properties` or static files | cp/Copy-Item | Resources in class output |
| Compile tests | Test sources and main class output | javac | Test classes in test-classes |
| Run tests | Main classes, resources, and test classes | java | Pass/fail result |
| Package | Main classes and resources | jar | Executable JAR |
| Inspect | Created JAR | jar, unzip, or archive tool | Entry list and manifest |
| Run application | JAR and Java runtime | java -jar | Application behavior |

Build tools typically model these steps as tasks with inputs/outputs and dependencies. When running the final task, it determines the execution order, checks stale outputs, runs only the necessary parts, and reports errors at the failing step.

## 2. Preparing the JDK and Environment

### 2.1. Distinguishing the JDK from the Runtime

To compile manually, a JDK is required because the JDK provides the following tools:

- javac: compiles Java source into bytecode.
- java: runs Java programs.
- jar: creates and inspects JAR archives.
- javadoc: generates API documentation if needed.
- jshell: quickly tests Java expressions in an interactive environment.

Check the versions:

~~~bash
java -version
javac -version
jar --version
~~~

The JDK used to run `javac` must support the chosen release option. For example, to use `--release 17`, use a JDK 17 or later compiler.

On Windows PowerShell, you can run the same commands above. To see which executable the shell finds:

~~~powershell
Get-Command java
Get-Command javac
$env:JAVA_HOME
~~~

On Linux/macOS:

~~~bash
command -v java
command -v javac
echo "$JAVA_HOME"
~~~

The output helps detect cases where `java` and `javac` come from two different JDKs or `JAVA_HOME` is not configured.

### 2.2. Determining the Target Java Release

In the example, we choose Java 17. The `javac --release 17` option instructs the compiler to check syntax, bytecode, and Java SE APIs against release 17.

If the application needs to run on Java 17, all external dependencies must also be compatible with Java 17. This example has no external dependencies, making control simpler.

### 2.3. Recording Build Conditions

Before running, record:

- JDK vendor and version.
- Operating system and architecture.
- Target Java release.
- Working directory.
- Source revision if the project is in Git.
- Environment variables that affect the program.

This is useful when comparing results between a personal machine and CI. The same `javac` command running on a different compiler or source tree can still produce different output.

## 3. Creating the Project Source Structure

Create a project directory named `manual-notes` with the structure:

~~~text
manual-notes/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/
│   │   │       └── example/
│   │   │           └── notes/
│   │   │               ├── Main.java
│   │   │               ├── Note.java
│   │   │               ├── NoteFormatter.java
│   │   │               └── AppConfig.java
│   │   └── resources/
│   │       └── app.properties
│   └── test/
│       └── java/
│           └── com/
│               └── example/
│                   └── notes/
│                       └── NoteFormatterTest.java
└── build/
    └── manual/
~~~

The directories mean:

- src/main/java: main application source code.
- src/main/resources: resources packaged with the application.
- src/test/java: test sources.
- build/manual/classes: location storing application class files and resources.
- build/manual/test-classes: location storing test class files.
- build/manual: location containing the JAR and manual outputs.

This structure matches the common source layout convention of Gradle/Maven, even though in this exercise we are not using a build tool yet.

### 3.1. Creating Directories

Linux/macOS:

~~~bash
mkdir -p src/main/java/com/example/notes
mkdir -p src/main/resources
mkdir -p src/test/java/com/example/notes
mkdir -p build/manual/classes
mkdir -p build/manual/test-classes
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path src/main/java/com/example/notes
New-Item -ItemType Directory -Force -Path src/main/resources
New-Item -ItemType Directory -Force -Path src/test/java/com/example/notes
New-Item -ItemType Directory -Force -Path build/manual/classes
New-Item -ItemType Directory -Force -Path build/manual/test-classes
~~~

The directory creation commands can be re-run without damaging existing sources. In an actual workflow, build tool tasks automatically create output directories when needed.

## 4. Writing the Main Source Code

The application will read the application name from a resource, create a note from command-line arguments, and print the formatted content.

### 4.1. Note.java

File src/main/java/com/example/notes/Note.java:

~~~java
package com.example.notes;

public record Note(String title, String body) {
}
~~~

`Note` is a Java record containing two components: `title` and `body`. Records are suitable for simple data types that need compiler-generated constructors, accessors, and basic methods.

Since records have been available since Java 16, the project needs a compatible compiler and runtime. We choose release 17 to have a clear target.

### 4.2. NoteFormatter.java

File src/main/java/com/example/notes/NoteFormatter.java:

~~~java
package com.example.notes;

public final class NoteFormatter {
    private NoteFormatter() {
    }

    public static String format(String applicationName, Note note) {
        return applicationName + " | " + note.title() + ": " + note.body();
    }
}
~~~

This class takes the application name and a `Note`, then returns a formatted line. It does not depend on external frameworks or libraries.

### 4.3. AppConfig.java

File src/main/java/com/example/notes/AppConfig.java:

~~~java
package com.example.notes;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class AppConfig {
    private AppConfig() {
    }

    public static String loadApplicationName() throws IOException {
        Properties properties = new Properties();

        try (InputStream input =
                     AppConfig.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Resource app.properties was not found");
            }

            properties.load(input);
        }

        return properties.getProperty("app.name", "Notes CLI");
    }
}
~~~

This class locates the `app.properties` resource from the classpath. The leading slash in the resource name means searching from the root of the classpath. When running the application, the resource file must be copied to the class output or reside inside a JAR on the classpath.

### 4.4. Main.java

File src/main/java/com/example/notes/Main.java:

~~~java
package com.example.notes;

import java.io.IOException;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        String applicationName = AppConfig.loadApplicationName();

        String title = args.length > 0
                ? args[0]
                : "Manual build";

        String body = args.length > 1
                ? args[1]
                : "The build process is visible.";

        Note note = new Note(title, body);

        System.out.println(
                NoteFormatter.format(applicationName, note));
    }
}
~~~

`Main` is the entry point of the application. The JVM invokes the `main` method when launching this class. The program reads the resource, creates the object, and prints the result.

### 4.5. app.properties

File src/main/resources/app.properties:

~~~properties
app.name=Notes CLI
~~~

This is a resource, not Java source. `javac` does not automatically copy this file into the output directory. We must perform a separate copy step or let a build tool manage resource processing.

## 5. Compiling Java Source with javac

### 5.1. Compiling All Sources in a Single Invocation

Stand at the `manual-notes` root directory.

Linux/macOS:

~~~bash
javac --release 17 -encoding UTF-8 \
  -d build/manual/classes \
  src/main/java/com/example/notes/Note.java \
  src/main/java/com/example/notes/NoteFormatter.java \
  src/main/java/com/example/notes/AppConfig.java \
  src/main/java/com/example/notes/Main.java
~~~

Windows PowerShell:

~~~powershell
javac --release 17 -encoding UTF-8 -d build/manual/classes src/main/java/com/example/notes/Note.java src/main/java/com/example/notes/NoteFormatter.java src/main/java/com/example/notes/AppConfig.java src/main/java/com/example/notes/Main.java
~~~

Meaning of the options:

| Option | Effect |
|---|---|
| --release 17 | Compile targeting Java 17 language/API/bytecode |
| -encoding UTF-8 | Read sources using UTF-8 |
| -d build/manual/classes | Write class files into the output directory |
| .java paths | The source files to compile |

`javac` can compile multiple source files in a single invocation and automatically link types declared in those files. Therefore, there is no need to manually compile `Note` first and then compile `Main` if all sources are passed in the same command.

### 5.2. Inspecting the Output

After successful compilation, the `classes` directory has a structure similar to:

~~~text
build/manual/classes/
└── com/
    └── example/
        └── notes/
            ├── AppConfig.class
            ├── Main.class
            ├── Note.class
            └── NoteFormatter.class
~~~

Use the listing command:

~~~bash
find build/manual/classes -type f
~~~

PowerShell:

~~~powershell
Get-ChildItem build/manual/classes -Recurse -File
~~~

Class files contain JVM bytecode, not Java source code. You can inspect bytecode with `javap`:

~~~bash
javap -classpath build/manual/classes -c com.example.notes.Main
~~~

`javap` helps observe bytecode and confirm that classes were created. It does not run the application.

### 5.3. If the Compiler Reports Errors

Some common errors:

- javac is not recognized: JDK is not on PATH or JAVA_HOME/PATH is incorrect.
- invalid source release: JDK compiler does not support the requested release.
- package does not exist: source imports a package missing from the compile classpath/module path.
- cannot find symbol: class, method, or field does not exist or is not visible.
- file not found: source path is incorrect relative to the working directory.
- class public should be declared in a file named...: filename and public top-level class do not match.

Read the first error and identify the file/line before changing multiple configurations. One source error can cascade into many other `cannot find symbol` errors.

## 6. Processing Resources by Copying to Class Output

`javac` only compiles Java sources. Resources must be placed onto the classpath separately.

Linux/macOS:

~~~bash
cp -R src/main/resources/. build/manual/classes/
~~~

Windows PowerShell:

~~~powershell
Copy-Item -Path src/main/resources/* -Destination build/manual/classes -Recurse -Force
~~~

After copying, the output will contain:

~~~text
build/manual/classes/
├── app.properties
└── com/
    └── example/
        └── notes/
            ├── AppConfig.class
            ├── Main.class
            ├── Note.class
            └── NoteFormatter.class
~~~

Because `app.properties` is at the classpath root, the call `getResourceAsStream("/app.properties")` can find it.

### 6.1. Why Is a Separate Resource Step Needed?

In build tools, resource processing is typically a separate task:

- Gradle has `processResources`.
- Maven has the resources plugin and `resources` phase.

These tasks copy resources from the source directory to the output directory, and can support filtering, encoding, and exclude/include rules. When building manually, we perform the copy directly, so we must ensure the correct location and content ourselves.

### 6.2. Testing Execution from Class Output

~~~bash
java -cp build/manual/classes com.example.notes.Main "Build map" "Classes and resources are ready."
~~~

On Windows PowerShell, the classpath has only one directory, so the command is similar:

~~~powershell
java -cp build/manual/classes com.example.notes.Main "Build map" "Classes and resources are ready."
~~~

Expected output:

~~~text
Notes CLI | Build map: Classes and resources are ready.
~~~

If it reports `Resource app.properties was not found`, check whether the file was copied to `build/manual/classes/app.properties` and whether the command uses the right classpath root.

## 7. Compiling and Running Tests Manually

Build tools typically have a separate source set for tests, a test classpath, and a test runner. To understand that boundary, we create a small Java test without using JUnit.

### 7.1. NoteFormatterTest.java

File src/test/java/com/example/notes/NoteFormatterTest.java:

~~~java
package com.example.notes;

public final class NoteFormatterTest {
    private NoteFormatterTest() {
    }

    public static void main(String[] args) {
        Note note = new Note("Release", "Ready");

        String actual = NoteFormatter.format("Notes CLI", note);
        String expected = "Notes CLI | Release: Ready";

        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected: " + expected + ", actual: " + actual);
        }

        System.out.println("NoteFormatterTest: PASS");
    }
}
~~~

This is a simple test harness: if the result is wrong, the program throws `AssertionError` and the process exits with a non-zero code. If correct, it prints `PASS`. It is not a JUnit test and lacks the discovery/reporting capabilities of a test framework.

### 7.2. Compiling Test Sources

Test sources need to see the compiled main classes. Therefore, add the main classes to the compile classpath.

Linux/macOS:

~~~bash
javac --release 17 -encoding UTF-8 \
  -classpath build/manual/classes \
  -d build/manual/test-classes \
  src/test/java/com/example/notes/NoteFormatterTest.java
~~~

Windows PowerShell:

~~~powershell
javac --release 17 -encoding UTF-8 -classpath build/manual/classes -d build/manual/test-classes src/test/java/com/example/notes/NoteFormatterTest.java
~~~

After compiling, the test class is located in:

~~~text
build/manual/test-classes/
└── com/
    └── example/
        └── notes/
            └── NoteFormatterTest.class
~~~

### 7.3. Running the Test

Linux/macOS uses a colon to separate classpath entries:

~~~bash
java -ea -classpath build/manual/classes:build/manual/test-classes com.example.notes.NoteFormatterTest
~~~

Windows uses a semicolon:

~~~powershell
java -ea -classpath "build/manual/classes;build/manual/test-classes" com.example.notes.NoteFormatterTest
~~~

The `-ea` option enables Java assertions. The example test uses `AssertionError` directly so it still detects errors even without `-ea`; however, keeping `-ea` is useful when tests use the `assert` keyword.

Expected output:

~~~text
NoteFormatterTest: PASS
~~~

### 7.4. Test Classpath Differs from Main Classpath

Tests typically need:

- Main output to use application classes.
- Test output so the JVM can find test classes.
- Resources needed for testing.
- Test frameworks and test dependencies if any.

In the example, resources are already in main classes so the test classpath can read them. When using JUnit, you need to add the JUnit API to the compile classpath and the JUnit engine to the appropriate runtime classpath. Build tools manage these configurations instead of manually concatenating each JAR.

## 8. Creating an Executable JAR with jar

After compiling main sources and copying resources, we can package all contents of the class output into a JAR.

~~~bash
jar --create --file build/manual/notes-app.jar --main-class com.example.notes.Main -C build/manual/classes .
~~~

On PowerShell, you can use the same command on one line.

Meaning:

- `--create` requests creating an archive.
- `--file` specifies the output JAR file.
- `--main-class` writes the class name containing the `main` method into the manifest.
- `-C` changes into the `classes` directory before adding contents.
- The dot `.` adds all contents in the current directory to the archive.

The JAR is created at `build/manual/notes-app.jar`.

### 8.1. Manifest and Main-Class

A JAR can contain a `META-INF/MANIFEST.MF` file. With the command above, `jar` writes `Main-Class` information so the Java launcher knows which class to invoke when running `java -jar`.

The manifest has the general form:

~~~text
Manifest-Version: 1.0
Created-By: ...
Main-Class: com.example.notes.Main

~~~

The main class name must be the fully qualified name including the package. If the name is wrong or the class does not have a `main` method with the right signature, `java -jar` will fail.

### 8.2. Inspecting JAR Contents

List entries:

~~~bash
jar --list --file build/manual/notes-app.jar
~~~

The output should contain:

~~~text
META-INF/
META-INF/MANIFEST.MF
app.properties
com/example/notes/AppConfig.class
com/example/notes/Main.class
com/example/notes/Note.class
com/example/notes/NoteFormatter.class
~~~

Entry names use forward slashes even on Windows because JAR/ZIP has its own path convention. You should not expect `.java` sources or test classes to appear in the application JAR if you only package main classes.

You can extract the manifest into a separate inspection directory:

Linux/macOS:

~~~bash
mkdir -p build/manual/inspect
cd build/manual/inspect
jar --extract --file ../notes-app.jar META-INF/MANIFEST.MF
cat META-INF/MANIFEST.MF
cd ../../..
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path build/manual/inspect
Push-Location build/manual/inspect
jar --extract --file ../notes-app.jar META-INF/MANIFEST.MF
Get-Content META-INF/MANIFEST.MF
Pop-Location
~~~

A separate `inspect` directory prevents overwriting files in the source tree.

## 9. Running the Application from the Executable JAR

Run:

~~~bash
java -jar build/manual/notes-app.jar "Release checklist" "Manual packaging is complete."
~~~

Expected output:

~~~text
Notes CLI | Release checklist: Manual packaging is complete.
~~~

This command tells the Java launcher which JAR to run. The launcher reads `Main-Class` from the manifest, loads classes and resources inside the JAR, and invokes `main`.

### 9.1. Distinguishing -cp and -jar

Running a class directly:

~~~bash
java -cp build/manual/classes com.example.notes.Main
~~~

Running a JAR:

~~~bash
java -jar build/manual/notes-app.jar
~~~

The two approaches have different purposes:

- `-cp` specifies a caller-provided classpath and the main class name.
- `-jar` instructs the launcher to use the specified JAR and `Main-Class` in the manifest.

When using `-jar`, external classpath options are not used the way `-cp` uses them. If the application needs external dependencies, they must be packaged or runtime dependencies must be declared via an appropriate mechanism.

### 9.2. Working Directory Affects Relative Files

The classpath resource in the example does not depend on the working directory because it is loaded from the JAR. However, if the application reads files like `./config/app.yml` or writes output to `./data`, relative paths are resolved from the process's working directory.

Therefore, deployment needs to define the working directory or use explicit configuration paths. Do not confuse resources inside the JAR with configuration files outside the JAR.

## 10. If the Application Has External Dependencies

The current example uses only the Java standard library, so the compile classpath needs no external JARs. In real-world applications, external dependencies must be present at both compile and runtime according to how the sources use them.

Suppose the source imports a class from `lib/formatter.jar`.

### 10.1. Compiling with a Dependency

Linux/macOS:

~~~bash
javac --release 17 -classpath "lib/formatter.jar" -d build/manual/classes src/main/java/com/example/notes/*.java
~~~

Windows PowerShell:

~~~powershell
javac --release 17 -classpath "lib/formatter.jar" -d build/manual/classes src/main/java/com/example/notes/*.java
~~~

When there are multiple dependencies, the classpath can contain multiple JARs. Linux/macOS uses a colon; Windows uses a semicolon.

### 10.2. Running with a Dependency

Linux/macOS:

~~~bash
java -classpath "build/manual/classes:lib/*" com.example.notes.Main
~~~

Windows PowerShell:

~~~powershell
java -classpath "build/manual/classes;lib/*" com.example.notes.Main
~~~

The classpath wildcard `lib/*` allows the launcher to load JARs in the `lib` directory according to Java's classpath rules.

### 10.3. Thin JARs Are Not Self-Contained for Dependencies

If you only package `build/manual/classes`, the application JAR does not contain `formatter.jar`. When running, dependencies must be provided externally.

A distribution might have the structure:

~~~text
notes-distribution/
├── notes-app.jar
└── lib/
    └── formatter.jar
~~~

If using manifest `Class-Path`, paths are written relative to the JAR location and separated by spaces. For example:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.notes.Main
Class-Path: lib/formatter.jar

~~~

Do not use the `lib/*` wildcard character in manifest `Class-Path` the way command-line classpath does. List each required JAR or use an application distribution/plugin that packages dependencies.

### 10.4. Why Should You Not Arbitrarily Merge All JARs?

A fat/uber JAR can be convenient for single-file deployment, but merging archives must properly handle:

- Files with the same name across multiple dependencies.
- `META-INF/services` and Java ServiceLoader.
- Dependency manifests.
- Signature metadata.
- License/notice files.
- Resources that need merging or preserving.
- Module descriptors and package sealing if present.

Dedicated build tools/plugins usually handle these rules better than extracting every JAR and overwriting files. For small applications, an application distribution containing the JAR and a `lib` directory is often easier to understand and less prone to mutation.

## 11. Mapping Every Input and Output

At this point, the process can be documented as a detailed map:

| Input | Processing Step | Output | Used in Next Step |
|---|---|---|---|
| Note.java, NoteFormatter.java, AppConfig.java, Main.java | javac | .class in classes | Run/test/package |
| app.properties | Copy resources | app.properties in classes | Runtime classpath/JAR |
| Main classes + resources | javac test sources | Test classes in test-classes | Test execution |
| classes + test-classes | java | Exit code and test output | Decision to continue packaging |
| classes + resources | jar | notes-app.jar | Inspect/run |
| notes-app.jar | jar --list, manifest inspection | Entry list/manifest | Package confirmation |
| notes-app.jar + JDK runtime | java -jar | Application output | Smoke check |

A build tool typically records dependency relationships between tasks:

~~~text
compileJava ----+
                |
processResources+----> classes output ----+----> jar
                |                         |
                +----> compileTestJava ---+----> test
~~~

The diagram above shows the conceptual flow. In actual Gradle/Maven builds, tasks/phases and dependency graphs are more detailed. Tests typically require compiled main output and resources before running.

### 11.1. Source Input and Generated Input

In the example, all Java sources are written manually. Real projects may add generated sources from:

- Annotation processors.
- OpenAPI/Protobuf/schema generators.
- Code generation plugins.
- Parser/compiler generators.
- Tasks that generate version/build metadata.

Generated sources also need to be fed into the compile task at the right time. If compile runs before the generator creates the files, the compiler may report `cannot find symbol`.

### 11.2. Outputs Need to Be Distinguished

Different output types are not the same:

- Class output: directory containing `.class` files.
- Resource output: copied configuration/resource files.
- Test output: test classes and reports.
- Archive output: JAR/WAR/ZIP.
- Runtime output: logs, application-generated files, data, or processing results.

Do not place runtime data into the `classes` directory and accidentally package it into the JAR. Build outputs and runtime application data need separate locations.

## 12. Manual Clean Builds and Incremental Builds

### 12.1. Cleaning Outputs

A clean build starts by deleting old outputs and re-running the steps:

Linux/macOS:

~~~bash
rm -rf build/manual
mkdir -p build/manual/classes
mkdir -p build/manual/test-classes
~~~

Windows PowerShell:

~~~powershell
Remove-Item -LiteralPath build/manual -Recurse -Force
New-Item -ItemType Directory -Force -Path build/manual/classes
New-Item -ItemType Directory -Force -Path build/manual/test-classes
~~~

Only delete the output directory designated for the exercise. Do not delete sources or global caches.

### 12.2. Why Does a Manual Build Lack Incremental Checking?

If `javac` is invoked with all sources every time, the compiler reprocesses all passed sources. We have not built an input/output tracking mechanism to know which files changed and only compile what is necessary.

Build tools add:

- Input tracking: sources, resources, compiler options, and dependencies.
- Output tracking: generated classes/resources/archives.
- Up-to-date checking: skipping tasks when inputs/outputs have not changed.
- Incremental compilation: processing only affected sources when possible.
- Build cache: reusing task outputs from cache for matching inputs.
- Task dependency graph: ordering work according to necessary relationships.

If `NoteFormatter.java` changes, a build tool can recognize that `compileJava` needs to re-run and tests depend on the new output. With manual commands, the operator must decide which files to recompile or simply recompile all sources.

### 12.3. Why Is a Clean Build Needed for Diagnosis?

Stale outputs can hide errors. For example, a class might be deleted from source, yet the old `.class` file remains in `build/manual/classes`; the application might run thanks to the old class even though current sources no longer produce it.

A clean build helps confirm that all outputs can be produced from current sources and inputs. It is especially useful when suspecting stale classes, old resources, or un-updated generated outputs.

## 13. Step-by-Step Checking and Diagnosis

When an application fails to build or run, identify the first failing step.

### 13.1. javac Not Found

Symptom: the shell reports `javac` is not recognized.

Check:

~~~bash
java -version
javac -version
~~~

If `java` exists but `javac` does not, only a runtime might be installed or `PATH` is pointing to an environment without a JDK compiler. Install a JDK and configure `PATH`/`JAVA_HOME` appropriately.

### 13.2. Compile Reports cannot find symbol

Check:

- Was the source file passed to the `javac` command?
- Do the package declaration and source directory match?
- Is the referenced class in the source list or on the classpath?
- Does the dependency version contain the needed class/method?
- Have generated sources been generated yet?

Do not resolve the error by copying an arbitrary JAR into the output directory. Identify the artifact providing the symbol and add it to the compile classpath properly.

### 13.3. Running a Class Reports ClassNotFoundException

If compilation succeeds but running by class name fails, check the classpath root. For example, if the file is at:

~~~text
build/manual/classes/com/example/notes/Main.class
~~~

The classpath root must be:

~~~text
build/manual/classes
~~~

Do not set the classpath to the package directory `com/example/notes` when invoking the fully qualified name `com.example.notes.Main`.

### 13.4. Resource Not Found

If the program reports `app.properties` is missing, check:

- Is the file in `src/main/resources`?
- Did the resource copy step run?
- Is the file at the classpath root?
- Does the JAR have an `app.properties` entry?
- Is the resource name's case sensitivity exact?

A resource placed mistakenly under `META-INF` or a package directory will require the corresponding path when calling `getResourceAsStream`.

### 13.5. JAR Has No Main Manifest Attribute

This error usually means the manifest does not contain `Main-Class`. Recreate the JAR using `--main-class` or a manifest file with the correct `Main-Class` attribute.

### 13.6. NoClassDefFoundError at Runtime

The application may compile successfully yet lack a runtime dependency. Compile classpath and runtime classpath are two sets that can differ. Check whether dependency JARs were packaged or placed in the `lib` directory and declared properly.

### 13.7. UnsupportedClassVersionError

The runtime JVM is too old for the class file bytecode. Check:

~~~bash
java -version
javap -verbose -classpath build/manual/classes com.example.notes.Main
~~~

Find the major version in the `javap` output and compare it against the target Java runtime. If older Java versions must be supported, compile using a suitable JDK with `--release` and ensure dependencies are also compatible.

## 14. Comparing the Manual Process with Gradle and Maven

| Task | Manual | Typical Gradle | Typical Maven |
|---|---|---|---|
| Compile main sources | javac | compileJava | compiler:compile in compile phase |
| Copy resources | cp/Copy-Item | processResources | resources:resources |
| Compile tests | javac with main output on classpath | compileTestJava | testCompile |
| Run tests | java invoking test harness | test | surefire:test in test phase |
| Package JAR | jar | jar | jar:jar in package phase |
| Create executable distribution | Manually prepare manifest/classpath/scripts | application plugin tasks | assembly/other packaging plugin depending on configuration |
| Dependency resolution | Manually download and concatenate classpath | Dependency configurations/resolution | Dependencies/scopes/resolution |
| Clean | Delete output directory | clean | clean |
| Publish library | Manually copy artifact and metadata | maven-publish | deploy lifecycle/plugin |
| Deploy application | Manually copy/run on target environment | Not automatic just from build | Not automatic just from Maven deploy |

This table describes conceptual mappings. Exact tasks/goals depend on plugins and project configuration. Gradle/Maven also perform dependency resolution, task ordering, caching, test reports, variants/metadata, and many other steps.

### 14.1. Build Tools Do Not Replace javac and jar

Gradle/Maven typically invoke the corresponding compiler and archiver or integrated APIs/tooling to perform the work. Build tools add declarative configuration and work orchestration; they do not change the nature of outputs: the compiler still produces class files and archives still contain classes/resources/metadata.

### 14.2. Build Tools Reduce Error-Prone Manual Steps

In the manual example, the operator had to remember:

- All sources to compile.
- Compiler release and encoding.
- Where to store class files.
- Resources to copy.
- Test compile classpath.
- Runtime classpath.
- JAR `Main-Class`.
- External dependencies if any.
- Order of steps.

Build tools store these rules in build scripts/POMs so everyone uses the same model. As projects grow, performing these manually becomes hard to repeat and verify.

## 15. Process Map as a Task Table

A build map for a small application can be constructed as follows:

| ID | Task | Inputs | Outputs | Preconditions to Run | How to Verify |
|---|---|---|---|---|---|
| B1 | Check JDK | PATH, JAVA_HOME, JDK | Compiler/runtime available | JDK installed properly | java/javac --version |
| B2 | Create output directories | Project layout | classes, test-classes | Build directory writable | List directory |
| B3 | Compile main | Main sources, release, encoding | Main .class files | B1, B2 succeed | javac exit code, class files |
| B4 | Copy resources | Resource sources | Resource output | B2 succeeds | File exists at classpath root |
| B5 | Compile tests | Test sources, main classes | Test .class files | B3 succeeds | Test class file exists |
| B6 | Run tests | Main/test classes, resources | Pass/fail | B4, B5 succeed | Exit code and test output |
| B7 | Package | Main classes and resources | Application JAR | B3, B4 succeed; B6 passes per policy | JAR exists |
| B8 | Inspect archive | Application JAR | Entry list/manifest | B7 succeeds | jar --list and Main-Class |
| B9 | Smoke run | JAR, runtime, arguments | Application output | B8 is valid | Exit code and output |

This order shows task dependencies. For example, compiling tests depends on main classes; packaging requires main classes and resources; smoke running requires the packaged JAR.

## 16. Lightweight Automation with a Script

Once each command is understood, they can be grouped into a script to avoid retyping. This is still a manual build at a simple level: the script merely orchestrates JDK commands, without dependency resolution or an incremental engine like a build tool.

Example shell script `build-manual.sh`:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

OUT="build/manual"
CLASSES="$OUT/classes"
TEST_CLASSES="$OUT/test-classes"

rm -rf "$OUT"
mkdir -p "$CLASSES" "$TEST_CLASSES"

javac --release 17 -encoding UTF-8 \
  -d "$CLASSES" \
  src/main/java/com/example/notes/Note.java \
  src/main/java/com/example/notes/NoteFormatter.java \
  src/main/java/com/example/notes/AppConfig.java \
  src/main/java/com/example/notes/Main.java

cp -R src/main/resources/. "$CLASSES/"

javac --release 17 -encoding UTF-8 \
  -classpath "$CLASSES" \
  -d "$TEST_CLASSES" \
  src/test/java/com/example/notes/NoteFormatterTest.java

java -ea \
  -classpath "$CLASSES:$TEST_CLASSES" \
  com.example.notes.NoteFormatterTest

jar --create \
  --file "$OUT/notes-app.jar" \
  --main-class com.example.notes.Main \
  -C "$CLASSES" .

java -jar "$OUT/notes-app.jar" "Build script" "The manual pipeline completed."
~~~

The script stops immediately when a command fails thanks to `set -e`. The `CLASSES` and `TEST_CLASSES` variables reduce path repetition. The script needs execute permissions:

~~~bash
chmod +x build-manual.sh
./build-manual.sh
~~~

For Windows, you can create a `build-manual.ps1` file with the corresponding `New-Item`, `Remove-Item`, `Copy-Item`, `javac`, `java`, and `jar` commands. The test classpath needs to use a semicolon.

Do not treat this short script as a complete build system. When there are hundreds of source files, many dependencies, multiple modules, annotation processors, test frameworks, packaging variants, and CI caching, Gradle/Maven provide a more suitable model.

## 17. Factors That Make Manual Processes Hard to Scale

### 17.1. Many Source Files

Typing each source path makes it easy to miss files. You can use a `javac` argument file. Example content of `build/manual/sources.txt`:

~~~text
--release
17
-encoding
UTF-8
-d
build/manual/classes
src/main/java/com/example/notes/Note.java
src/main/java/com/example/notes/NoteFormatter.java
src/main/java/com/example/notes/AppConfig.java
src/main/java/com/example/notes/Main.java
~~~

Then run:

~~~bash
javac @build/manual/sources.txt
~~~

Argument files help manage long lists and avoid command-line length limits. Paths in the file must follow `javac` argument file syntax; if there are spaces, proper quoting is required.

### 17.2. Many Dependencies

Manually downloading JARs and concatenating classpaths causes difficulties:

- Having to know direct and transitive dependencies.
- Having to choose compatible versions.
- Having to avoid duplicate classes and version conflicts.
- Having to verify checksums/artifact origins.
- Having to distinguish compile, runtime, test, and processor paths.

Build tools manage graphs and metadata from repositories to solve these issues.

### 17.3. Multiple Modules

If a `persistence` module depends on a `domain` module, `domain` must be compiled first and its output placed on the classpath of `persistence`. If `application` depends on both, both must be compiled before `application`.

A build tool's task graph models these relationships and executes them in the proper order. If done manually, the operator must maintain the module list and dependency order.

### 17.4. Incremental Compilation and Caching

The script above deletes outputs and recompiles all sources. For large projects, this is time-consuming. Build tools can track inputs/outputs, incremental compilation, up-to-date checks, and build caches to reduce repeated work.

### 17.5. Cross-Platform Differences

Classpath separators, shell quoting, file permissions, path separators, line endings, and resource copying methods differ between Windows and Unix. Manual scripts must handle these differences. Build tools standardize many parts, though builds may still depend on OS/architecture if the project uses native libraries or custom tasks.

## 18. Exercise: Draw Your Own Build Map

After running the commands, fill out the following table for your project:

| Question | Recorded Note |
|---|---|
| Which JDK runs the compiler? | |
| What is the target Java release? | |
| Where are main sources located? | |
| Where are resource sources located? | |
| Where is main class output located? | |
| Where is resource output located? | |
| What classpath do test sources need? | |
| Where is test output located? | |
| From which directory is the JAR created? | |
| What is `Main-Class` in the manifest? | |
| Where are runtime dependencies provided from? | |
| Which command runs the application? | |
| Which outputs need to be deleted on clean? | |
| Which steps need to re-run when only a resource is modified? | |

This table is the operational map of the build. When an error occurs, you can identify which step failed and which outputs to inspect.

## 19. Extended Exercises

### Exercise 1: Modify Source

Change `NoteFormatter` to alter the output format. Only recompile main sources, copy resources if needed, then run tests. Record which `.class` files changed.

### Exercise 2: Modify Resource

Change `app.name` in `app.properties` without altering Java sources. Copy resources again and run the application. Observe why invoking `javac` is unnecessary when only a resource changes.

### Exercise 3: Introduce a Resource Error

Rename `app.properties` or skip the resource copy step. Run the application and record the error message. Then restore the file and identify which build step was missed.

### Exercise 4: Introduce a Manifest Error

Create the JAR without specifying `Main-Class`. Run with `java -jar`, record the error, and fix the manifest. Compare running a class directly with `-cp` versus running an archive with `-jar`.

### Exercise 5: Separate Test Output

Try running the test with `test-classes` omitted from the classpath. Observe `ClassNotFoundException`. Then add `test-classes` and run again.

### Exercise 6: Add a Dependency

Add an external library to the sources, download the JAR from a trusted repository, compile with the JAR on the classpath, and run with the same dependency. Record why the dependency must exist at both compile and runtime if the sources directly use it.

### Exercise 7: Check Release Target

Try compiling with `--release 17` and running on Java 17. Then compile with a newer JDK using release 17, confirming the artifact still runs on Java 17. Do not use APIs only present in the newer JDK.

### Exercise 8: Perform a Clean Build

Delete `build/manual`, re-run the entire process, and compare outputs. Confirm no stale class/resource causes the application to behave incorrectly.

## 20. When to Transition from Manual Builds to Build Tools?

Manual builds are suitable for learning the compiler, classpath, resources, and archives; they are also useful for small experiments. When a project has many dependencies, modules, test frameworks, or CI requirements, managing commands manually becomes fragile.

Use Gradle or Maven when you need:

- Dependency resolution from repositories and version management.
- Compiling/testing/packaging via a lifecycle/task graph.
- Multiple source sets, modules, and variants.
- Annotation processors and generated sources.
- Resource filtering and complex packaging.
- Incremental builds, caching, and parallel execution.
- Plugins for quality, testing, publishing, and reporting.
- CI integration and Wrapper for consistent builds.
- Publishing metadata for consumers.
- Creating application distributions or container pipelines.

Build tools do not eliminate the steps learned here. They describe those steps via shareable configuration and execute them automatically according to the dependency graph.

## 21. Principles for Maintaining a Build Map

- Every step must have defined inputs and outputs.
- Compiling sources and copying resources are two distinct tasks.
- Tests need main output, test output, and appropriate dependencies.
- A JAR is an archive; an executable JAR needs `Main-Class`.
- Compile and runtime dependencies must be supplied on the appropriate classpath.
- Do not include test classes or runtime data in application artifacts unintentionally.
- Clean only deletes designated outputs, not sources or shared caches.
- Explicitly document the JDK/compiler and release target.
- Inspect the archive and manifest before deployment.
- Separate building the artifact from running the application in the target environment.
- When errors occur, identify the first failing step and inspect its inputs/outputs.
- Transition to Gradle/Maven when the dependency graph and workflow exceed what manual scripts can manage.

After this exercise, we can read a Gradle or Maven build script and recognize what operations it automates: compilation, resource processing, testing, packaging, dependency resolution, and execution. The manual map helps explain why one task must run before another, where classpaths come from, and what the final artifact contains.
