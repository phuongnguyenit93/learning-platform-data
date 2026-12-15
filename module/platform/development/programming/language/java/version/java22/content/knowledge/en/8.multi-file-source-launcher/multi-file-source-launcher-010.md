# When to Use the Source Launcher and When to Switch to a Full Build Workflow

The Java launcher can run programs directly from `.java` source files. Starting in Java 22, source-file mode was extended to automatically find and compile additional required source files within the same source tree. As a result, you can write a program consisting of multiple classes, split across multiple files, and run it with a single `java` command without creating a class output directory beforehand.

This feature is suited for learning examples, scripts, small utilities, and prototypes. When a project needs dependency management, automated testing, resource processing, annotation processing, packaging, or a CI/CD pipeline, you should switch to a full build workflow using Maven, Gradle, or an equivalent tool.

The multi-file source-code launcher was standardized in Java 22 under JEP 458. It is a final feature, not a preview or incubator feature. JDK 27 reached GA on September 15, 2026 and is the latest feature release as of November 25, 2026; JDK 25 is the latest LTS. The source launcher works on modern JDKs that support this feature, including JDK 25 and JDK 27.

## 1. What Problem Does the Source Launcher Solve?

Before Java 22, source-file mode primarily ran a single source file. If a program needed helper classes located in other `.java` files, users usually had to compile those files first with `javac` and then run the compiled class.

Java 22 adds the ability for the launcher to automatically locate required source files in the source tree and compile them alongside the specified program. Classes are compiled in memory for that run, so there is no need to create `out/` or `target/classes/` just to run a small example.

For example, suppose a program has the structure:

```text
demo/
└── src/
    └── com/
        └── example/
            ├── Main.java
            └── Greeter.java
```

`Main.java`:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        String name = args.length == 0 ? "Java" : args[0];
        System.out.println(Greeter.message(name));
    }
}
```

`Greeter.java`:

```java
package com.example;

final class Greeter {
    static String message(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

From the `demo` directory, run:

```bash
java src/com/example/Main.java Phuong
```

Output:

```text
Xin chào, Phuong!
```

The launcher recognizes `Main.java`, determines the source root from the `com.example` package and the file location, and then uses the `src` directory as the source path. When `Main` references `Greeter`, the launcher locates the corresponding source file in the source tree and compiles it if needed. The argument `Phuong` appears after the source file name, so it is passed to `main`.

## 2. How Source-File Mode Works

When the first non-option argument to the `java` command is a file with a `.java` extension, the launcher selects source-file mode. You can think of this operation as equivalent to compiling the required sources into memory and then running the main class using the class loader dedicated to source-file mode.

```mermaid
flowchart TD
    A[java Main.java args...] --> B[Select source-file mode]
    B --> C[Read package and determine source root]
    C --> D[Compile specified source file]
    D --> E[Find and compile referenced auxiliary sources]
    E --> F[Load compiled classes in memory]
    F --> G[Invoke main entry point]
    G --> H[Pass args after source file]
```

Several important rules:

- The source root is computed from the package of the launched class. If the class belongs to package `com.example` and the file resides at `src/com/example/Main.java`, the source root is `src`.
- Auxiliary source files are searched in that source tree when needed to compile the program.
- If the source root contains `module-info.java`, source classes are compiled into the corresponding named module. If not, they run in an unnamed module.
- The main class selected is the first top-level class in the specified source file, and that class must have an entry `main` method.
- Classes are compiled in memory for the current run; the launcher does not create an output directory to replace a project's build output.

## 3. Passing the Class Path and JAR Libraries

The source launcher can still use libraries already compiled into JARs. Place `--class-path` before the source file:

```bash
java --class-path lib/commons-text.jar src/com/example/Main.java
```

The class path option is used for both compilation and execution environments. Multiple JARs or directories can be specified; the path separator depends on the operating system (`:` on Linux/macOS, `;` on Windows).

Example with multiple dependencies on Linux/macOS:

```bash
java --class-path "lib/json.jar:lib/http-client.jar" \
     src/com/example/Main.java input.json
```

On Windows:

```bat
java --class-path "lib\json.jar;lib\http-client.jar" src\com\example\Main.java input.json
```

This is useful when a small utility needs a few prebuilt JARs. However, the source launcher does not resolve dependency coordinates, transitive dependencies, conflict resolution, downloading libraries from repositories, or version locking. The user must prepare all JARs and the exact class path manually.

Options related to the compilation environment such as `--class-path`, `--module-path`, `--add-modules`, `--add-exports`, and `--enable-preview` must be placed before the source file so the launcher applies them to the compilation step. Arguments after the source file are treated as program arguments.

## 4. When Should You Use the Source Launcher?

The source launcher is appropriate when the primary goal is to run a Java program quickly and the cost of setting up a build project outweighs the benefits.

| Situation | Why the Source Launcher Fits |
| --- | --- |
| Learning Java, demoing syntax, or sharing examples | Learners only need the JDK and the `java` command, without setting up a build project |
| Data-processing scripts or one-off tasks | Logic can be kept in a few `.java` files with input passed on the command line |
| Prototypes or proofs of concept | Easy to test ideas before deciding on the official project structure |
| Small internal utilities | Helper classes can be split across multiple files while still running directly |
| Bug reproducers or small benchmarks | Easy to share the source tree and run command to reproduce |
| Tools using a few prebuilt JARs | JARs can be added via `--class-path` without creating a build project yet |

Example of a script reading an input file:

```bash
java src/com/example/ReportTool.java data/orders.csv --summary
```

`ReportTool.java` can use auxiliary classes such as `CsvReader.java` or `Summary.java` located in the same source tree. The launcher will compile the required sources at launch time.

## 5. When Should You Switch to Maven, Gradle, or a Full Build Tool?

When a project has a well-defined development and release lifecycle, the source launcher is no longer sufficient. At that point, a build tool describes dependencies, compiles, tests, packages, and reproduces build outputs in a unified workflow.

| Project Sign | Practical Need | Why Use a Build Tool |
| --- | --- | --- |
| Many dependencies and transitive dependencies | Managing versions, repositories, and conflicts | Maven/Gradle resolves the dependency graph instead of manual class paths |
| Unit tests and integration tests | Running tests by lifecycle, reporting, and categorizing results | Build tools integrate test frameworks and test tasks/phases |
| Resources alongside source code | Copying/filtering resources, environment-specific configuration | Build processes manage resource directories and resource processing |
| Annotation processors or code generation | Generating sources/classes during compilation | Source-file mode disables annotation processing and lacks general compiler options such as `-processor` |
| Needing a compiler warning policy or compiler plugins | Using `-Werror`, processors, plugins, or detailed compiler configuration | Source-file mode does not support passing arbitrary compiler options as when invoking `javac` directly |
| Multiple modules or artifacts | Building by inter-module dependencies and packaging separately | Build tools manage the module graph, build order, and artifacts |
| Needing JAR/WAR/container for deployment | Packaging manifest, resources, dependencies, and metadata | Build tools provide packaging tasks/phases and deployment plugins |
| CI/CD and multiple team members | Repeatable builds, consistent testing, and versioning | Build files store configuration in the repository and CI executes identically to local |
| Needing JDK version control and reproducibility | Identical toolchain, dependencies, and build workflow across machines | Build tools support toolchains and controllable build configuration |

Example with Maven Wrapper:

```bash
./mvnw test
./mvnw package
```

On Windows:

```bat
mvnw.cmd test
mvnw.cmd package
```

Example with Gradle Wrapper:

```bash
./gradlew test
./gradlew build
```

A build task can perform many more steps than compiling and running one file: resolving dependencies, compiling main/test source sets, running tests, processing resources, checking code quality, and creating artifacts per project configuration. How a runnable JAR is packaged depends on project plugins and configuration; not every `package` or `build` command automatically produces a JAR runnable with `java -jar`.

## 6. Limitations of the Source Launcher to Know

The source launcher is a convenient launch mechanism, not a stripped-down build system. The following limitations usually determine when to switch tools:

### 6.1. No Dependency Management

The launcher accepts a pre-prepared class path or module path. It does not read a Maven `pom.xml`, Gradle build file, or version catalog to automatically download and resolve dependencies. If a library requires many other JARs, the user must supply all of those JARs.

### 6.2. Annotation Processing Is Disabled

Source-file mode compiles as if annotation processing were disabled (`-proc:none`). Therefore, it is unsuitable for projects needing Lombok, MapStruct, or other annotation processors to generate code. For such projects, use Maven/Gradle or invoke `javac` with an appropriate processor configuration.

### 6.3. Not All Compiler Options Can Be Passed

The launcher accepts a set of options for the compile/runtime environment, but has no mechanism to pass arbitrary `javac` options, such as `-processor` or `-Werror`. If detailed compiler flags are needed, use `javac` or a build tool.

If you only need explicit compilation without Maven/Gradle yet, you can use `javac` as an intermediate step:

```bash
javac -d out src/com/example/Main.java src/com/example/Greeter.java
java -cp out com.example.Main
```

This is an explicit class-file compilation workflow, though dependency management, testing, and packaging are still organized manually by the developer.

### 6.4. Class Loader Limitations

Classes compiled from source files are loaded by the class loader for source-file mode, and this loader delegates to the application class loader. Thus, a class already on the application class path cannot reference back to a class compiled only from source files during that run.

Additionally, if the application class path already contains a class with the same name as the main class launched from a source file, the launcher reports an error. This is another reason to use normal build outputs and class loaders when an application has tightly coupled components.

### 6.5. Does Not Replace Complex Module and Packaging Workflows

If the source root contains `module-info.java`, the launcher can compile sources in the named module. However, multi-module applications, multiple artifacts, complex module paths, or creating runtime images are usually better suited to build tools and dedicated packaging tools.

## 7. Quick Comparison of Ways to Run Java

| Way to Run | Suitable When | Main Outcome |
| --- | --- | --- |
| `java Main.java` | Examples or small programs, including with auxiliary sources | Compiles required sources in memory and runs |
| `javac ...` then `java -cp ...` | Needing control over compile options or keeping class outputs while project is still simple | `.class` files are explicitly generated; class path is managed by the user |
| Maven or Gradle | Applications with dependencies, tests, resources, multiple modules, or a release workflow | Build lifecycle, dependency management, tests, and configured artifacts |

There is no fixed file-count threshold for switching tools. A program with ten source files that uses only the JDK and runs once can still fit the source launcher. Conversely, a program with only two files that needs annotation processing, automated tests, versioned dependencies, and production packaging should use a build tool.

## 8. Process for Migrating from the Source Launcher to a Build Project

You can migrate gradually without rewriting program logic:

1. **Keep packages and source splits unchanged**: place files into `src/main/java` following the package structure.
2. **Declare dependencies**: convert manual class path JARs into dependencies with coordinates and versions in `pom.xml` or `build.gradle`.
3. **Separate tests**: place unit tests and integration tests into the corresponding test source set/directory.
4. **Bring resources into the build**: manage configuration files, templates, and sample data in resource directories.
5. **Configure compiler/toolchain**: choose the target JDK, compiler options, encoding, and annotation processors if needed.
6. **Build artifacts**: configure JAR/WAR or container image, manifest, and how dependencies are packaged for runtime.
7. **Automate CI**: run the same wrapper commands locally and in CI for consistent builds/tests.

For example, initial source tree:

```text
src/com/example/Main.java
src/com/example/Greeter.java
```

Can migrate to Maven:

```text
src/main/java/com/example/Main.java
src/main/java/com/example/Greeter.java
src/test/java/com/example/GreeterTest.java
pom.xml
```

The `Main` and `Greeter` classes keep the same packages and most of their source code. The build file adds how dependencies are fetched, tests are run, and artifacts are built.

## 9. Decision Tree for Choosing How to Run

```mermaid
flowchart TD
    A[Need to run a Java program from source?] --> B{Only need a quick run or demo?}
    B -->|Yes| C{Can auxiliary sources be found in the same source tree?}
    C -->|Yes| D[Use java Main.java]
    C -->|No| E[Use javac or organize the source tree]
    B -->|No| F{Need dependency management, tests, resources, processors, or packaging?}
    F -->|Yes| G[Use Maven/Gradle or an equivalent build tool]
    F -->|No| H{Need explicit compiler options and class outputs?}
    H -->|Yes| I[Use javac then java]
    H -->|No| D
```

## 10. Notes on Versions and Preview

The multi-file source-code launcher under JEP 458 was finalized in Java 22. When running on JDK 25 LTS or JDK 27, `--enable-preview` is not needed for this feature. Do not confuse source-file mode with other preview language features: if a program uses a separate preview feature, it must still follow the preview requirements of that exact JDK.

If you need to select a language/API version for source-file mode, you can use `--source N` before the source file. On JDK 27, the value `N` must be a version supported by that JDK; this option simultaneously restricts the public APIs allowed to the corresponding release.

```bash
java --source 25 src/com/example/Main.java
```

This command tells the compiler to process the source according to Java 25's language and APIs, even though the launcher belongs to JDK 27. Only select a lower version when the application needs compatibility with that release; otherwise, leaving the default for the running JDK makes current APIs available.

## 11. References

- [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [The `java` Command — Java SE 27 Tools Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [The `javac` Command — Java SE 27 Tools Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Java SE 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
