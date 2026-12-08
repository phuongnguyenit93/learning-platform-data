# JDK, `javac`, `java`, and `jar` in the Java Build Chain

When developing a Java program, source code must go through a sequence of steps before it can run. You write code in `.java` files, use a compiler to generate `.class` bytecode, package classes and resources into a library or application, and then launch the program with the Java Virtual Machine (JVM).

In that chain, the **JDK** provides the development toolkit; **`javac`** compiles source code; **`jar`** packages files; and **`java`** launches the application. Build tools such as Gradle or Maven orchestrate these steps, manage dependencies, and make the process repeatable.

## 1. Overview of the Build Chain

A basic Java workflow can be visualized as follows:

```text
.java source code     Resources         Dependencies
      |                  |                    |
      v                  v                    v
   javac            copy/process         dependency classpath
      |
      v
.class bytecode   +  resources
      |
      v
     jar  ---------------------->  .jar file
                                      |
                                      v
                                    java
                                      |
                                      v
                              JVM executes application
```

This is a simplified description. In a real project, a build tool may also compile test source code, run tests, process resources, generate metadata, run quality checks, and produce multiple types of artifacts. The exact order depends on the build tool and project configuration.

| Component | Primary Role | Common Inputs | Output |
|---|---|---|---|
| JDK | Toolkit used for Java development and building | Installed on a machine or build agent | Tools such as `javac`, `java`, `jar`, and platform libraries |
| `javac` | Compiles Java source code | `.java` files, classpath/module path | `.class` bytecode |
| `jar` | Packages classes, resources, and metadata | Files generated in the build directory | `.jar` archive file |
| `java` | Launches the application on the JVM | Main class name or JAR file, classpath/module path | Running application process |
| Gradle/Maven | Orchestrates the build process | Source code, build configuration, dependencies | Artifacts and check/test results |

## 2. What Is the JDK?

The **JDK (Java Development Kit)** is the Java development toolkit. Installing the JDK provides the environment needed to compile, run, package, and support developing Java programs.

A JDK typically contains:

- **Java compiler (`javac`)**: converts Java source code into bytecode.
- **Java launcher (`java`)**: launches an application using the JVM.
- **JAR tool (`jar`)**: creates, inspects, and manipulates JAR files.
- **Other supporting tools**: such as `javadoc` to generate API documentation, `jshell` to interactively run Java expressions, and JVM diagnostic tools.
- **Java platform modules/libraries**: the standard APIs that Java programs can use.

The JDK is the environment intended for development and building. A machine that only needs to run a packaged application can use an appropriate Java runtime, whereas a build machine needs a JDK because it must have the compiler and development tools. In modern Java releases, the runtime is typically included right inside the JDK; whether a separate JRE is distributed depends on the vendor and version.

### Checking Whether a JDK Is Installed

Open a terminal and run:

```bash
java -version
javac -version
jar --version
```

These commands show which programs your shell is finding. If `java` runs but `javac` is not recognized, the machine may only have a runtime installed, or `PATH` does not yet point to the JDK's `bin` directory.

Two common environment variables are:

- `JAVA_HOME`: points to the JDK root directory, for example `C:\Program Files\Java\jdk-21` on Windows or `/usr/lib/jvm/jdk-21` on Linux (the actual path depends on how it was installed).
- `PATH`: should include the JDK's `bin` directory so that `java`, `javac`, and `jar` can be invoked from any directory.

On Windows, you can check command locations with `where java` and `where javac`; on Linux/macOS, you can use `which java` and `which javac`. If these commands point to different installations, build and runtime results may be unexpected.

A project may also require a specific JDK version. For example, a project configured for Java 21 should be built with a compatible JDK 21, or with a newer JDK using appropriate compilation settings. It is important to distinguish between the JDK version running the build and the bytecode/API version the product is required to support.

## 3. `javac`: Compiling Source Code into Bytecode

`javac` is the Java compiler. It reads `.java` source files, checks syntax and data types, resolves referenced types, and generates bytecode in `.class` files.

Bytecode is not machine code specific to a single CPU. The JVM reads, verifies, and executes bytecode; at runtime, the JVM may interpret bytecode or compile frequently executed code paths into machine code using a JIT compiler.

### Minimal Example

Create a file named `Hello.java`:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

Compile it:

```bash
javac Hello.java
```

If compilation succeeds, `javac` creates `Hello.class` in the current directory. At this point the program has bytecode, but it has not yet been packaged into a JAR.

### Compiling into a Separate Directory

In a project with a clear directory structure, compilation output should be placed in a build directory rather than mixing `.class` files with source code. The `-d` option specifies where to write class files:

```bash
javac -d out src/Hello.java
```

With a class declaring a package:

```java
package com.example;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from com.example");
    }
}
```

Assuming the source file is located at `src/com/example/Hello.java`, you can compile it as follows:

```bash
javac -d out src/com/example/Hello.java
```

The output file will have the path `out/com/example/Hello.class`. The package name determines the fully qualified name of the class (`com.example.Hello`) and the corresponding directory structure in the output.

### Common `javac` Options

| Option | Meaning |
|---|---|
| `-d <dir>` | Writes `.class` files into the specified output directory |
| `-cp` or `-classpath` | Specifies where to find dependent classes and libraries |
| `--release <version>` | Compiles for the target Java version, including the corresponding language rules, bytecode, and platform APIs |
| `-encoding <charset>` | Specifies the character encoding of source files, e.g., `UTF-8` |
| `-parameters` | Stores method parameter names in bytecode so tools/runtime can read them via reflection |
| `-g` | Generates debug information for debugging |

Example compiling with JDK 21, targeting the Java 21 platform, and using UTF-8:

```bash
javac --release 21 -encoding UTF-8 -d out src/com/example/Hello.java
```

`--release` is usually the right choice when you need to control which Java version an artifact supports. Setting `-source` and `-target` alone does not guarantee the compiler will only allow APIs from the target version; `--release` handles this more consistently.

### Classpath During Compilation

If source code references an external library, the compiler must be able to find that library. The classpath (`-cp`) specifies directories containing classes or the required JAR files.

Example:

```bash
javac -cp "lib/example-library.jar" -d out src/com/example/Hello.java
```

The classpath separates multiple entries with `;` on Windows and `:` on Linux/macOS. When writing commands, wrap the classpath value in quotes if the shell might interpret separators or wildcards.

## 4. `java`: Launching a Program on the JVM

After compiling, use the `java` command to launch the application. For a standard class-based application, pass the fully qualified name of the class containing the `main` method and specify where the JVM can find that class.

Using the example above:

```bash
java -cp out com.example.Hello
```

In this command:

- `-cp out` puts the `out` directory on the classpath.
- `com.example.Hello` is the fully qualified name of the main class, consisting of the package and class name.
- The JVM loads the class, locates the `public static void main(String[] args)` entry point, and begins execution.

If the program uses external libraries, those libraries must also be on the classpath at runtime:

```bash
# Windows
java -cp "out;lib/*" com.example.Hello

# Linux/macOS
java -cp "out:lib/*" com.example.Hello
```

The wildcard `lib/*` tells the JVM to include JAR files located directly inside the `lib` directory. It does not search recursively through subdirectories.

### Common `java` Options

| Option | Meaning |
|---|---|
| `-cp` or `-classpath` | Specifies the classpath when running a main class |
| `-jar <file>` | Runs an application from a JAR that declares a main class in its manifest |
| `-Dname=value` | Sets a system property for the Java process |
| `-Xms<size>` | Sets the initial heap size |
| `-Xmx<size>` | Sets the maximum heap size limit |
| `--module-path` | Specifies where to find modules when running an application using the Java Module System |
| `-m` or `--module` | Runs the specified module and main class |

Example:

```bash
java -Xms256m -Xmx1g -Dapp.environment=dev -cp out com.example.Hello
```

These arguments configure the JVM process. They do not alter the compiled bytecode.

### Running by Class Name vs. Running by JAR

There are two common ways to specify an application's entry point:

```bash
# Run a main class from the classpath
java -cp out com.example.Hello

# Run a JAR with Main-Class in its manifest
java -jar app.jar
```

When using `-jar`, the JVM gets the main class from the `Main-Class` attribute in the manifest. The command-line classpath option is not used in the normal way in this mode; if the application needs dependency JARs, they must be declared according to the appropriate packaging/distribution mechanism, such as `Class-Path` in the manifest or a build tool's packaging mechanism.

## 5. `jar`: Packaging Classes and Resources

JAR (Java Archive) is a ZIP-based archive format used to bundle related files into a single file. A JAR typically contains:

- `.class` bytecode files.
- Application resources such as `.properties`, `.xml`, images, or packaged configuration files.
- A `META-INF/` directory, which may contain the manifest and other metadata.

`jar` is a packaging tool. It neither compiles `.java` files nor executes programs by itself.

### Creating a Standard JAR

Assuming the classes have been compiled into the `out` directory, create a JAR:

```bash
jar --create --file hello-library.jar -C out .
```

Meaning:

- `--create` instructs `jar` to create a new archive.
- `--file hello-library.jar` sets the output file name.
- `-C out .` changes into the `out` directory and adds its contents to the archive.

The command above creates a JAR containing the files in `out`. It is not necessarily a JAR that can be run directly with `java -jar`, because no main class has been specified.

### Creating an Executable JAR

If the application has a main class `com.example.Hello`, you can create a JAR with a manifest specifying the entry point:

```bash
jar --create \
    --file hello-app.jar \
    --main-class com.example.Hello \
    -C out .
```

The `--main-class` option writes the `Main-Class` attribute into the manifest. You can then run:

```bash
java -jar hello-app.jar
```

In Windows PowerShell or Command Prompt, you can write the command on a single line or use the corresponding shell line-continuation character.

A JAR with `Main-Class` is often called an executable JAR. This name means the JVM knows which class to launch; it does not mean all of the application's dependencies are automatically included inside the JAR.

### Inspecting Contents and Manifest

Common commands for inspecting a JAR:

```bash
# List entries in the JAR
jar --list --file hello-app.jar

# Extract the JAR into the current directory
jar --extract --file hello-app.jar

# Display module information provided by the JAR (if any)
jar --describe-module --file hello-app.jar
```

`--describe-module` is useful when the JAR contains module information. If you only need to inspect the contents of `META-INF/MANIFEST.MF`, you can open the JAR with a ZIP tool or extract it and read the manifest file.

A minimal manifest for an executable JAR can look like this:

```text
Manifest-Version: 1.0
Main-Class: com.example.Hello
```

If the application needs external library dependencies, the manifest can include `Class-Path` with relative paths to those JARs. The paths must match the actual deployment layout. Another approach is to use a build plugin that produces an archive containing dependencies or a framework-specific executable archive format.

### Standard JARs vs. JARs Containing Dependencies

A standard JAR only packages the files passed to the archive creation command. If the application references `example-library.jar` but that JAR is neither included in the archive nor placed on the runtime classpath, the JVM may throw errors such as `ClassNotFoundException` or `NoClassDefFoundError`.

Therefore, it is important to distinguish:

- **Library JAR**: provides classes for other applications to use; usually does not need `Main-Class`.
- **Executable JAR**: has `Main-Class` so the JVM knows which class to start running; dependencies still need to be provided.
- **Fat JAR/Uber JAR or framework executable archive**: a packaging approach performed by a build tool/plugin to bundle or organize dependencies for standalone execution. Its internal structure and startup mechanism may differ from a standard JAR.

## 6. Putting the Commands Together into a Manual Workflow

The following example illustrates the complete chain of compiling, packaging, and running with a main class. Assume the source code is at `src/com/example/Hello.java` and declares `package com.example;`.

**Step 1 — Check tools**

```bash
java -version
javac -version
jar --version
```

**Step 2 — Compile source code**

```bash
javac --release 21 -encoding UTF-8 -d build/classes src/com/example/Hello.java
```

After this step, the compiled class is located at `build/classes/com/example/Hello.class`.

**Step 3 — Package into an executable JAR**

```bash
jar --create \
    --file build/hello-app.jar \
    --main-class com.example.Hello \
    -C build/classes .
```

**Step 4 — Run the application**

```bash
java -jar build/hello-app.jar
```

This workflow makes each tool's responsibility clear. In a real project, you do not usually type each command manually for every build; a build tool stores those rules in configuration so both the team and CI can execute them consistently.

## 7. Build Tools Like Gradle or Maven Orchestrate the Tools

Gradle and Maven do not replace the JDK. They use the JDK and appropriate Java tools to execute build steps according to project configuration.

A build tool typically handles the following tasks:

1. Reading project configuration and determining the Java/toolchain version to use.
2. Resolving and downloading dependencies from configured repositories.
3. Identifying source sets, source directories, and resources.
4. Invoking the compiler with the appropriate classpath, options, and output directory.
5. Compiling and running tests.
6. Packaging classes, resources, and metadata into artifacts.
7. Managing task ordering, inputs/outputs, and re-execution when necessary.

With the Gradle Java plugin, familiar tasks include:

| Task | Work Performed |
|---|---|
| `compileJava` | Compiles main Java source code, typically via `javac` |
| `processResources` | Copies/processes main resources into the output directory |
| `classes` | Aggregates steps that produce main classes, including compilation and resource processing |
| `compileTestJava` | Compiles test source code |
| `test` | Runs the configured test suite |
| `jar` | Packages main classes and resources into a JAR |
| `assemble` | Builds the project's artifacts |
| `build` | Runs the full build steps, typically including testing and assembly |

You can run a build using the project's Gradle Wrapper:

```bash
# Linux/macOS
./gradlew clean build

# Windows
gradlew.bat clean build
```

The Wrapper ensures the project uses the declared Gradle version, reducing reliance on a globally installed Gradle on the machine. Even so, a compatible JDK is still required to run Gradle and compile source code.

In a Spring Boot project, the `bootJar` task can produce an executable archive with Spring Boot's dependency loading mechanism. That artifact can have a different structure from a standard JAR produced by the `jar` task. Therefore, check the project's actual tasks and configuration before assuming all `.jar` files are run the same way.

## 8. Diagnosing Errors by Build Stage

When building or running Java fails, identifying which stage caused the error helps find the root cause faster.

| Symptom | Usually Related Stage | What to Check |
|---|---|---|
| `javac` is not recognized | JDK installation or `PATH` | Check JDK, `JAVA_HOME`, `PATH`, `where javac`/`which javac` |
| `error: cannot find symbol` | Compilation | Check class name, package, imports, dependencies, and compiler classpath |
| `package ... does not exist` | Compilation | Check dependencies and classpath/module path |
| `Could not find or load main class` | Launching by class name | Check fully qualified class name, classpath, and `.class` directory structure |
| `no main manifest attribute` | Launching with `java -jar` | Check whether the manifest has `Main-Class` |
| `ClassNotFoundException` | Runtime class loading | Check classpath or whether dependencies are distributed with the application |
| `NoClassDefFoundError` | Runtime class/dependency loading | Check whether the required class or library is present in the runtime environment |
| `UnsupportedClassVersionError` | Bytecode compatibility | Check the JDK version used to compile and the Java version used to run |

One thing to keep in mind: a successful build does not guarantee the application will run successfully. The compiler may find dependencies at compile time, yet the runtime environment can still miss dependencies if the packaging/distribution process does not deliver them to the right place.

## 9. The Java Module System and Module Path

In addition to the traditional classpath, Java has the Java Platform Module System (JPMS). A module can declare its name, exported packages, and module dependencies in `module-info.java`.

Example module declaration:

```java
module com.example.app {
    requires java.logging;
}
```

When a project uses the module system, the compiler and JVM can receive modules via `--module-path`. In that case, distinguish between:

- **Classpath**: the traditional class lookup mechanism, where JARs are generally treated as entries on the classpath.
- **Module path**: where the JVM/compiler locates modules that have explicit identities and dependency rules.

Not every Java project needs module declarations. Most introductory examples and many applications still use the classpath. Only use the module path when the project structure actually adopts JPMS.

## 10. Key Takeaways

- The JDK is the development toolkit; always verify the exact JDK that the terminal and build tool are using.
- `javac` converts `.java` source code into `.class` bytecode; it must be able to locate referenced types and libraries.
- `java` launches the JVM and loads the main class along with dependencies from the classpath or module path.
- `jar` packages classes, resources, and metadata. A JAR with `Main-Class` can be run with `java -jar`, but dependencies are not automatically included solely because of this attribute.
- Gradle/Maven orchestrate compilation, resource processing, testing, and packaging so the build process is repeatable.
- The JDK version used to build, the target bytecode/API version, and the Java version used to run are related pieces of information, not synonyms.

When reading a Java build command, identify one by one which tool is being invoked, what its inputs are, where its outputs are placed, and how the next stage uses those outputs. Reading commands this way helps you understand both manual build workflows and the tasks that Gradle or Maven automate.
