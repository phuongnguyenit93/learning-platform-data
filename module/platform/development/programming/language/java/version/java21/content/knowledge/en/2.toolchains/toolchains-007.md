# Creating a Java 21 Project with the Appropriate Classpath or Module Path

When creating a Java 21 project, choose the library resolution mechanism that fits your application structure. For a small application or a project not yet using the Java Platform Module System (JPMS), the **classpath** is simple and widely compatible. When a project is divided into named modules requiring explicit dependency control and API encapsulation, use the **module path** with `module-info.java`.

Both approaches are supported in Java 21. Choosing the module path is not mandatory just because the project uses JDK 21; choose based on the architecture and libraries the project actually needs.

## 1. Preparing JDK 21

The project needs a JDK to compile and a compatible runtime to run. Open a terminal in any directory and check:

```shell
java --version
javac --version
```

Both commands must point to the JDK 21 installation the project intends to use. `java` is the application launcher; `javac` is the compiler. If `java` reports version 21 while `javac` does not exist or reports a different version, check `JAVA_HOME` and the order of `bin` directories in `PATH` so the terminal uses the same JDK.

When compiling, use `--release 21` to constrain both language syntax and Java APIs to release 21. This option is especially helpful when compiling on a newer JDK while still targeting Java 21 at runtime. Setting the JDK version in the IDE or environment variables alone does not guarantee source code will not accidentally call newer APIs; `--release` enforces that check at compile time.

## 2. Understanding Classpath vs. Module Path

| Criterion | Classpath | Module Path |
|---|---|---|
| How to specify | `--class-path` or `-cp` | `--module-path` or `-p` |
| Source structure | `module-info.java` is not required | Each explicit module has `module-info.java` |
| Dependency declaration | Put class directories or JARs on the classpath | Declare `requires` in the module descriptor and place required modules on the module path |
| Encapsulation scope | Classes typically belong to the unnamed module | Named modules can declare exported or opened packages |
| Best suited when | Simple apps, classpath-oriented libraries/frameworks, or when module boundaries are not needed yet | Multi-module apps, libraries with module descriptors, or when explicit dependency boundaries and encapsulation are needed |

The classpath is a list of directories containing `.class` files and JARs that the compiler or JVM searches. Classes run via the classpath belong to the unnamed module. This remains a valid and common organization for many Java applications.

The module path contains packaged or compiled modules. An explicit module has a name and describes its dependencies in `module-info.java`. JPMS allows a module to expose only the necessary packages via `exports`, while declaring required modules via `requires`.

Do not mix the two mechanisms arbitrarily. If running an application with JPMS, place required modules on the module path and launch the module by module name. If the application uses the classpath, ensure required JARs appear on the classpath at both compile time and runtime.

## 3. Creating a Java 21 Project Using the Classpath

This structure is suitable for a small application, a practice exercise, or a project that does not yet need to be split into JPMS modules:

```text
java21-classpath/
├── src/
│   └── com/
│       └── example/
│           └── app/
│               └── Main.java
├── lib/
└── out/
```

`src` holds source code, `lib` is where external JAR libraries can be placed, and `out` holds compiled bytecode. Create these directories before running compilation commands.

Contents of `src/com/example/app/Main.java`:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from Java 21");
    }
}
```

The package name must match the directory hierarchy beneath `src`. From the `java21-classpath` root directory, compile with:

```shell
javac --release 21 --source-path src -d out src/com/example/app/Main.java
```

Meaning of the options:

- `--release 21`: compiles against Java 21 language rules and APIs.
- `--source-path src`: where `javac` searches for additional referenced source files when needed.
- `-d out`: writes `.class` files into `out`, preserving the package structure.
- `src/com/example/app/Main.java`: the input source file.

After successful compilation, run the main class using its fully qualified name:

```shell
java --class-path out com.example.app.Main
```

The JVM locates `com.example.app.Main` under the classpath root directory `out`, then invokes the `main` method. Expected output:

```text
Hello from Java 21
```

### Adding JAR Libraries to the Classpath

Suppose the project has JARs located directly inside `lib`. Add them to the classpath when compiling:

```shell
javac --release 21 --class-path "lib/*" --source-path src -d out src/com/example/app/Main.java
```

When running, the classpath must include both the project's bytecode and the libraries:

```shell
# Windows PowerShell
java --class-path "out;lib/*" com.example.app.Main

# Linux or macOS
java --class-path "out:lib/*" com.example.app.Main
```

The separator between classpath entries is `;` on Windows and `:` on Linux/macOS. The `lib/*` notation includes JARs located directly in `lib`; it does not recursively scan subdirectories. Every required library must be present at both compile time and runtime. The JVM also does not automatically locate JARs nested inside another JAR.

For projects with multiple source files, you can pass all `.java` files to `javac` or specify the entry class and let `--source-path` resolve dependent source files. As a project grows, let Maven or Gradle manage source sets, libraries, and classpaths instead of maintaining long manual command lists.

## 4. Creating a Java 21 Project Using the Module Path

Choose JPMS when a project has genuine module boundaries, such as a multi-module application or a library wanting to expose APIs per package. Each explicit module has a `module-info.java` file at the module's source root.

Example project with one application module:

```text
java21-modules/
├── src/
│   └── com.example.app/
│       ├── module-info.java
│       └── com/
│           └── example/
│               └── app/
│                   └── Main.java
└── out/
```

The directory name `com.example.app` is the module name in this example. Contents of `src/com.example.app/module-info.java`:

```java
module com.example.app {
}
```

Contents of `src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from the com.example.app module");
    }
}
```

From the `java21-modules` root directory, compile the module:

```shell
javac --release 21 --module-source-path src -d out --module com.example.app
```

`--module-source-path src` informs `javac` of the source directory layout organized by module name. `--module com.example.app` compiles that module; `-d out` writes the output into the output directory using the module layout. After compilation, `out` contains the compiled module and can be used as a module path.

Run the main class using the module name combined with the fully qualified class name:

```shell
java --module-path out --module com.example.app/com.example.app.Main
```

In the `--module` syntax, the part before `/` is the module name and the part after is the main class name. This launch style instructs the JVM to resolve the `com.example.app` module from the module path.

### Declaring Module Dependencies

If the source code uses another module belonging to the JDK, declare the dependency with `requires`. For example, when using APIs in the `java.sql` module:

```java
module com.example.app {
    requires java.sql;
}
```

The name after `requires` is the module name, not a package name or JAR file name. Declare only the modules that the source code actually needs.

For an external library packaged as a module, place the library JAR in `lib`, add `requires <module.name>` to `module-info.java`, and include `lib` on the module path when compiling:

```shell
javac --release 21 --module-path lib --module-source-path src -d out --module com.example.app
```

When running, the module path must contain both the application module and its dependent modules. Use the appropriate OS path separator:

```shell
# Windows PowerShell
java --module-path "out;lib" --module com.example.app/com.example.app.Main

# Linux or macOS
java --module-path "out:lib" --module com.example.app/com.example.app.Main
```

If you do not know the module name declared by a JAR, inspect the JAR's metadata instead of guessing from its filename:

```shell
jar --describe-module --file lib/example-library.jar
```

The module name used in `requires` must match the module name declared by the JAR. A JAR without a module descriptor may be treated as an automatic module when placed on the module path, though the derived module name can depend on metadata or filename. For JPMS projects requiring stable configuration, prefer libraries that declare an explicit module name and verify it with the `jar` tool.

### What Are `exports` and `opens` Used For?

A module descriptor can also control package accessibility:

```java
module com.example.library {
    exports com.example.library.api;
}
```

`exports` allows other modules to access `public` types in the exported package. Packages that are not exported remain encapsulated inside the module under JPMS encapsulation rules.

`opens` enables deep reflection access, often required by certain frameworks or data-mapping libraries. Open only the specific packages needed and only to specific modules when possible; do not add `opens` broadly unless the project requires it. `exports` and `opens` serve two different purposes and do not substitute for one another.

## 5. Choosing How to Organize the Project

| Scenario | Recommended Starting Choice | Reason |
|---|---|---|
| Exercises, small apps, or internal tools | Classpath | Minimal configuration, easy to run directly with the JDK |
| Projects using classpath-oriented libraries/frameworks | Classpath | Matches how those libraries are packaged and documented |
| Applications split into multiple named modules | Module path | Explicit dependency declarations and clear package export boundaries |
| Libraries wanting to define public APIs and hide implementation details | Module path | Leverages `exports` and JPMS encapsulation rules |
| Existing projects running smoothly on the classpath without needing module boundaries | Stay on classpath | No need to add module descriptors without a concrete architectural benefit |

A project can use library JARs on the classpath without creating modules itself. Conversely, once JPMS is chosen, you need to understand module names, `requires` relationships, and module placement on the module path. Do not decide solely based on how many Java files the project has; base the decision on how the project needs to manage dependencies and expose APIs.

## 6. Using Maven or Gradle to Manage Projects

The `javac` and `java` commands above help build a direct understanding of the compiler, output directory, and class/module loading mechanisms. For real-world applications with many libraries, Maven or Gradle manages dependencies, source sets, and repeatable builds. The build tool still invokes the JDK compiler; configure the supported Java level explicitly.

With Maven, set the release in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Ensure the project's Maven Compiler Plugin version supports `maven.compiler.release` and that Maven runs on a compatible JDK. If the project includes `module-info.java`, configure the compiler and dependencies according to the project's JPMS model.

With Gradle Groovy DSL, you can request JDK 21 via a Java toolchain:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

The toolchain lets Gradle choose the JDK used for Java tasks. You can also set the target API/language level explicitly for compile tasks:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

When using a build tool, add libraries through Maven/Gradle's dependency mechanism. The build tool prepares the classpath for standard projects; for JPMS projects, maintain `module-info.java` and dependency configuration so the compiler can resolve the required modules. Avoid maintaining both a manual list of JARs and a build-tool dependency list simultaneously, as the two configuration sources easily drift out of sync.

## 7. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Fix |
|---|---|---|
| `invalid source release: 21` | `javac` is running from a JDK older than 21 | Check `javac --version`, `JAVA_HOME`, and `PATH`; select JDK 21 |
| `package ... does not exist` | Missing dependency JAR, wrong classpath, or wrong source path/package | Check `--class-path`, `--source-path`, and `package` declaration against directory layout |
| `Could not find or load main class` | Wrong class name specified, or classpath does not point to the package root directory | Add `out` to the classpath and run with the fully qualified class name, e.g., `com.example.app.Main` |
| `Module ... not found` | Missing module on the module path or wrong module name | Check directories/JARs on `--module-path` and run `jar --describe-module` to verify the name |
| `module ... does not read ...` or package inaccessible | Missing `requires` relationship or missing `exports` permission | Inspect the module descriptors of both the consuming module and the API-providing module |
| Compiles cleanly, but fails with missing class at runtime | Library was on the compile classpath but missing at runtime | Include the same required dependencies on the runtime classpath; for JPMS, include modules on the module path |

When debugging, check in order: JDK version, actual compile command, output directory, package/module names, and then the dependency list at both compile time and runtime. Classpath errors usually involve class/JAR locations; JPMS errors also involve module names and module read edges.

## 8. Project Handoff Checklist

- `java --version` and `javac --version` both point to the intended JDK 21.
- The project uses classpath or module path based on architectural needs.
- Compilation commands set `--release 21` when Java 21 API compatibility must be guaranteed.
- All required dependencies are present at both compile time and runtime.
- If using JPMS, each explicit module has `module-info.java`, `requires` relationships are valid, and the module path contains all required modules.
- The launch command uses the exact fully qualified class name for classpath, or the exact module/class name for module path.

Once these steps are complete, the project can be compiled and run consistently with JDK 21. When evolving from a simple project to a multi-module architecture, start by identifying API boundaries and dependencies, then add module descriptors per module rather than adding `module-info.java` without a clear purpose.
