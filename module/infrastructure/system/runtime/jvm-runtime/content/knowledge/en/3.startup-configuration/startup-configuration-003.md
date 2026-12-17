# Running Main Classes, Executable JARs, Modules, and Source Files

## Lesson Objectives

Once you have bytecode, you need to choose the right way to invoke the Java launcher to start the program. An application can be run by main class name on the classpath, by an executable JAR declaring an entry point, by a module on the module path, or directly from a `.java` file on JDKs supporting source-file mode. Each launch method has its own rules for finding classes, resolving dependencies, and passing arguments.

This lesson focuses on how to launch Java applications in practice. After completing it, you will be able to:

- Run a main class using `java` and configure the classpath.
- Package, inspect, and run an executable JAR.
- Distinguish the classpath from the module path and run a named module.
- Run a source file directly using source-file mode, while recognizing JDK version constraints.
- Place JVM options and application arguments in their proper positions, and diagnose common startup errors.

## 1. How Does the Java Launcher Choose How to Run?

The `java` command is the runtime launcher. It accepts options for the JVM, identifies the launch target, creates the execution environment, and invokes the program's entry point. Depending on the syntax, the target can be a class name, JAR file, module, or source file.

```mermaid
flowchart TD
    A["java command"] --> B{"Target type?"}
    B -->|"Class name"| C["Locate class on classpath"]
    B -->|"-jar app.jar"| D["Read manifest and Main-Class"]
    B -->|"-m module[/Main]"| E["Locate module on module path"]
    B -->|".java file"| F["Source-file mode: compile and run"]
    C --> G["Load class and invoke main"]
    D --> G
    E --> G
    F --> G
    G --> H["Application runs inside JVM"]
```

Common command forms:

| Launch Mode | Example | Specified Target |
|---|---|---|
| Main class | `java -cp out com.example.Main` | Fully qualified class name, located on classpath |
| Executable JAR | `java -jar app.jar` | JAR file whose manifest declares `Main-Class` |
| Module | `java --module-path mods -m com.example.app` | Named module on the module path |
| Source file | `java src/com/example/Main.java` | `.java` source file, compiled by the launcher in source-file mode |

In these examples, `java` and `javac` must come from compatible JDK/runtime installations. Check your environment before investigating errors:

```bash
java -version
javac -version
```

If the two commands point to different JDK versions, you might compile with a newer version yet run with an older runtime, leading to `UnsupportedClassVersionError`.

## 2. Running a Main Class on the Classpath

### 2.1. Program Entry Point

In the traditional Java application model, the launcher invokes a `public static void main` method accepting a `String` array:

```java
package com.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from Java");
        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d] = %s%n", i, args[i]);
        }
    }
}
```

The fully qualified class name is `com.example.Main`, including the package. This name is case-sensitive. If the class resides in package `com.example`, the launch command must use the fully qualified name, not just `Main`.

Newer Java versions have expanded the forms of `main` methods usable for simple programs. However, `public static void main(String[] args)` remains the broadly compatible form and is the clear choice for traditional application examples in this lesson.

### 2.2. Compiling and Running

Given the project structure:

```text
project/
  src/
    com/example/Main.java
```

Compile:

```bash
javac -d out src/com/example/Main.java
```

After this command, the class file is located at `out/com/example/Main.class`. Run the main class:

```bash
java -cp out com.example.Main
```

Pass arguments to the application:

```bash
java -cp out com.example.Main dev --port 8080
```

Inside the `main` method, the `args` array receives three elements: `dev`, `--port`, and `8080`. The main class name and launcher options were processed before invoking `main`; elements appearing after the class name are passed to the application.

### 2.3. Classpath Is Where Classes and Resources Are Located

The classpath tells the class loader which directories and JARs to search for application classes. It can be configured via `-cp`, `-classpath`, or `--class-path`:

```bash
java --class-path out com.example.Main
```

If the application depends on libraries in a `lib` directory, you can add those JARs to the classpath. The classpath entry separator character depends on the operating system:

| Operating System | Separator | Example |
|---|---|---|
| Windows | Semicolon `;` | `out;lib/*` |
| Linux / macOS | Colon `:` | `out:lib/*` |

Example on Windows:

```powershell
java -cp "out;lib/*" com.example.Main
```

Example on Linux or macOS:

```bash
java -cp 'out:lib/*' com.example.Main
```

The wildcard `lib/*` instructs the launcher to include JARs in the `lib` directory on the classpath. It does not mean subdirectories are searched automatically. If you have classes in a separate directory, add the root directory containing the package hierarchy to the classpath.

The classpath is typically used for application code and libraries on the classpath. Those classes belong to the unnamed module of their respective class loader in the module system environment. The classpath does not provide named-module constraints like `requires`, `exports`, and `opens`.

### 2.4. JVM Options and Application Arguments

JVM options must be placed before the launch target. Application arguments are placed after the class name:

```bash
java -Xms256m -Xmx1g -Dapp.env=prod -cp out com.example.Main --port 8080
```

In this command:

- `-Xms256m` sets the initial heap according to JVM configuration.
- `-Xmx1g` sets the maximum Java heap limit.
- `-Dapp.env=prod` creates a system property named `app.env` with value `prod`.
- `-cp out` configures the classpath.
- `com.example.Main` is the main class.
- `--port 8080` is an application argument and appears in `args`.

You can read the system property in Java via `System.getProperty("app.env")`. Operating system environment variables are read via `System.getenv("NAME")`; these are two distinct mechanisms. The `-D` option does not create an environment variable.

## 3. Packaging and Running an Executable JAR

### 3.1. Why Use an Executable JAR?

A JAR (Java Archive) is a structured ZIP package for Java classes, resources, and metadata. Instead of requiring the runner to remember the main class name and build output classpath, an executable JAR declares its entry point in the manifest. Users can run it with a short command:

```bash
java -jar app.jar
```

JARs make distributing applications convenient, though the JAR format itself does not automatically bundle all dependency libraries. You must choose an appropriate dependency distribution strategy.

### 3.2. Creating a JAR with `Main-Class`

Suppose the source code is at `src/com/example/Main.java`. Compile:

```bash
javac -d out src/com/example/Main.java
```

Create an executable JAR using the JDK's `jar` tool:

```bash
jar --create --file app.jar --main-class com.example.Main -C out .
```

Command components:

- `--create`: creates a new archive.
- `--file app.jar`: specifies the output JAR filename.
- `--main-class com.example.Main`: writes the main class name into the manifest.
- `-C out .`: changes working directory to `out` and adds its contents to the JAR, preserving the package structure.

Inspect JAR contents:

```bash
jar --list --file app.jar
```

Inspect the manifest:

```bash
jar --extract --file app.jar META-INF/MANIFEST.MF
```

The manifest will include key attributes such as:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
```

The `Main-Class` value must be the fully qualified class name without the `.class` extension. The class name must point to a class with a valid entry point for the Java version used to run it.

Run:

```bash
java -jar app.jar
```

Place application arguments after the JAR filename:

```bash
java -jar app.jar --port 8080
```

Elements after `app.jar` are passed into `main(String[] args)` of the main class.

### 3.3. Handling Dependency Libraries

Suppose the application needs `lib/example-library.jar`. Common strategies include:

1. **Directory distribution with libraries:** place the application JAR and dependency JARs side by side, then provide an explicit classpath when running.
2. **Declare `Class-Path` in the manifest:** list relative URLs to dependency JARs so the launcher locates them when running the executable JAR.
3. **Create a fat JAR or uber JAR:** bundle application classes and library contents into one archive, carefully handling duplicate resource names, service descriptors, and JAR signatures.
4. **Use a build or application packaging tool:** to manage dependencies, versions, and release layouts reproducibly.

For example, a manifest can declare:

```text
Manifest-Version: 1.0
Main-Class: com.example.Main
Class-Path: lib/example-library.jar lib/another-library.jar
```

Paths in the `Class-Path` attribute are URLs resolved relative to the location of the JAR containing the manifest. They must point to resources accessible at runtime. This attribute is not meant for declaring arbitrary absolute paths across environments.

One common pitfall: when using `java -jar app.jar`, the specified JAR is the source of primary application classes. External classpath settings such as `-cp` are not used to supplement application classes in this mode; declare dependencies in the manifest or package/distribute them according to your chosen strategy. Do not rely on `-cp` to fix missing library errors while still running with `-jar`.

### 3.4. Verifying a JAR Before Release

Before handing a JAR to others, verify:

- The main class exists and the manifest declares `Main-Class` accurately.
- The package structure inside the archive matches the class names.
- All required dependencies are packaged or have valid distribution paths.
- Configuration resources, templates, and service descriptors are present.
- Class file versions match the target runtime.
- Test running the JAR in a clean environment without relying on an IDE classpath or local build directory.

## 4. Running a Modular Application

### 4.1. What Problem Does the Module System Solve?

Starting in Java 9, the Java Platform Module System (JPMS) allows applications to be split into named modules. A module can declare module dependencies, exported packages, and packages opened for reflective access. The module system adds a layer of structural and access control on top of class loaders.

For example, an application module might have the structure:

```text
src/
  com.example.app/
    module-info.java
    com/example/app/Main.java
```

Contents of `module-info.java`:

```java
module com.example.app {
    requires java.logging;
    exports com.example.app;
}
```

`requires java.logging` declares that the module depends on the `java.logging` module. `exports com.example.app` allows other modules to access public types in that package according to module rules. If a package is strictly internal, it does not need to be exported.

Main class:

```java
package com.example.app;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName())
                .info("Application module started");
    }
}
```

### 4.2. Compiling a Module

With a modern JDK, you can compile the module using `javac`:

```bash
javac -d mods/com.example.app \
    src/com.example.app/module-info.java \
    src/com.example.app/com/example/app/Main.java
```

The `mods` directory is the output module path. After compilation, the basic structure is:

```text
mods/
  com.example.app/
    module-info.class
    com/example/app/Main.class
```

On Windows PowerShell, you can write the command on a single line or use PowerShell's line continuation character instead of the Unix-style `\` backslash.

### 4.3. Running a Named Module

Run a module using `--module-path` (short `-p`) and `--module` (short `-m`). With the module compiled above, specify the main class in `module/class` syntax:

```bash
java -p mods -m com.example.app/com.example.app.Main
```

The part before `/` is the module name; the part after is the fully qualified main class name. When the main class is specified, the launcher uses that class as the module's entry point.

If you want to run using only the module name, the module needs `ModuleMainClass` metadata. When packaging a modular JAR, you can set this metadata with `jar --main-class`:

```bash
jar --create --file app.jar --main-class com.example.app.Main \
    -C mods/com.example.app .
java --module-path app.jar --module com.example.app
```

For the exploded module directory compiled above, there is no main class metadata yet, so use the syntax that explicitly specifies the main class.

You can pass application arguments after the target module:

```bash
java -p mods -m com.example.app/com.example.app.Main --mode batch
```

### 4.4. How Do Classpath and Module Path Differ?

| Aspect | Classpath | Module Path |
|---|---|---|
| Lookup unit | Directories and JARs on the classpath | Named modules, typically exploded modules or modular JARs |
| Module name | Classes typically belong to the unnamed module | Named module with a module descriptor |
| Dependency declaration | Typically relies on placing libraries on the classpath | `requires` in `module-info.java` |
| Package access | Traditional Java access rules and class loaders | Adds `exports`, `opens`, and module readability |
| Launch command | `java -cp ... package.Main` | `java -p ... -m module[/Main]` |

An application can combine the module path and classpath. Named modules can depend on libraries on the classpath through the unnamed module under appropriate conditions, though explicit module design generally makes dependency management easier to understand. Do not assume that every JAR on the classpath automatically becomes a named module.

### 4.5. Modular JARs and Automatic Modules

A modular JAR contains `module-info.class` at the root of the archive. You can inspect module metadata with:

```bash
jar --describe-module --file app.jar
```

A JAR without a module descriptor placed on the module path can be treated as an **automatic module**. The automatic module name is typically derived from metadata or the JAR filename. This is a migration mechanism for legacy libraries; the derived name can be unstable if the filename changes. For application modules needing a clear interface, declare `module-info.java` explicitly.

## 5. Running Directly from a Source File

### 5.1. Source-File Mode

Starting in JDK 11, the Java launcher supports running a source file directly using source-file mode. Given `Hello.java`:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from source-file mode");
    }
}
```

Run:

```bash
java Hello.java
```

The launcher compiles the source file and runs the program. This is convenient for small examples, technical scripts, or API experiments without invoking `javac` separately. In normal usage, intermediate class files are not written as build artifacts in the working directory as they are when running `javac -d`.

For files with a package declaration, the source path must match the file location:

```bash
java src/com/example/Hello.java
```

### 5.2. Passing Arguments and Configuration in Source-File Mode

Launcher options and applicable compiler options must precede the source file; application arguments follow the source file:

```bash
java -Dapp.env=dev src/com/example/Hello.java alpha beta
```

In `main`, `args` receives `alpha` and `beta`. The system property `app.env` has the value `dev`.

If the program requires compiled libraries, supply a classpath:

```bash
java -cp "lib/*" src/com/example/Hello.java
```

On Linux or macOS, use `:` to separate classpath entries; on Windows, use `;`. When a specific source language level is needed, the launcher provides the `--source` option on JDKs supporting source-file mode, for example:

```bash
java --source 17 Hello.java
```

The selected source version must be supported by the current JDK. If a project has multiple source files, modules, annotation processors, or a complex build process, use a build tool and `javac` with explicit configuration rather than treating source-file mode as a replacement for the entire project compilation workflow.

### 5.3. Source-File Mode vs. Class-File Mode

The two commands below have different meanings:

```bash
java -cp out com.example.Main
java src/com/example/Main.java
```

The first command instructs the launcher to load a compiled class from the classpath. The second instructs the launcher to process a source file in source-file mode. Do not append `.java` to the class name when running in class-file mode; likewise, do not pass a `.class` file path as if it were the main class name.

Newer JDKs continue expanding the experience of running simple source programs. Syntax capabilities and support levels depend on the JDK version; when sharing scripts or examples with a team, document the minimum required JDK version.

## 6. Placing Options and Arguments in the Right Position

A launch command typically consists of parts in this order:

1. Launcher name `java`.
2. JVM and launcher options, such as `-Xmx`, `-D`, `--class-path`, `--module-path`.
3. Launch target: class name, `-jar`, `-m`, or source file.
4. Application arguments passed to `main`.

Example running a main class:

```bash
java -Xms256m -Xmx1g -Dapp.profile=staging \
    -cp "out:lib/*" com.example.Main --config config/app.yml
```

Example running a JAR:

```bash
java -Xmx1g -Dapp.profile=production -jar app.jar --config config/prod.yml
```

Example running a module:

```bash
java -Xmx1g -p mods -m com.example.app/com.example.app.Main --dry-run
```

Note that the classpath example above uses `:` for Linux/macOS. On Windows, replace it with `;`. With `-jar`, do not rely on `-cp` to add libraries; handle dependencies via the manifest or your chosen packaging approach.

Useful options:

| Option | Effect |
|---|---|
| `-Xms<size>` | Sets initial heap size |
| `-Xmx<size>` | Sets maximum heap limit |
| `-Dname=value` | Sets a system property |
| `-ea` or `-enableassertions` | Enables assertions in applicable classes |
| `--class-path` | Sets the classpath |
| `--module-path` | Sets the module path |
| `--show-version` | Prints version info then continues running the target |
| `--version` | Prints version and exits |
| `--help` | Displays launcher help |

To avoid errors from spaces or special characters in paths, wrap paths in quotes appropriate for your shell. Escaping syntax and line continuation differ across PowerShell, Command Prompt, Bash, and Zsh.

## 7. Diagnosing Startup Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| `Could not find or load main class` | Wrong class name, wrong package, or missing directory/JAR on classpath | Verify fully qualified name, directory structure, and `-cp` |
| `Main method not found` | Class lacks an entry point accepted by the launcher or wrong class was launched | Check main class and main method signature for the target JDK |
| `no main manifest attribute` | JAR lacks `Main-Class` attribute | Inspect `META-INF/MANIFEST.MF` and recreate JAR with `--main-class` |
| `ClassNotFoundException` | Application or library requested a class not found by the current loader | Check classpath, dependencies, and class loaders |
| `NoClassDefFoundError` | Dependency missing at runtime or class previously failed initialization | Find the root cause and verify runtime dependencies |
| `UnsupportedClassVersionError` | Runtime is older than the class file version | Compare `java -version` with compile JDK; compile for target release |
| `Module not found` | Module path is missing the module or module name is wrong | Check `--module-path`, `jar --describe-module`, and module name |
| `Package ... is not visible` or module access error | Package not exported/opened or module does not read dependent module | Check `requires`, `exports`, `opens`, and module graph |
| Runs in IDE but fails in terminal | IDE configures classpath, module path, working directory, or environment variables automatically | Compare the command line and working directory used by the IDE |
| JAR runs on build machine but fails on another | Missing dependencies, resources, configuration, or compatible runtime | Test in a clean environment using the exact distribution command |

An investigation workflow can follow this order:

1. Verify `java -version` and `javac -version`.
2. Confirm whether the launch target is a class name, JAR, module, or source file.
3. Verify the exact class/module name and entry point.
4. Check classpath or module path, manifest, and dependencies.
5. Re-run with a minimal command, then gradually add JVM options and application arguments.
6. Record the command line, working directory, and environment so the issue can be reproduced.

When you need to inspect the command and state of a running process, you can use `jcmd` to list observable JVMs and check supported commands:

```bash
jcmd
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
```

Diagnostic commands require appropriate permissions and syntax may vary across JDK versions. Do not expose logs containing passwords, tokens, or sensitive configuration values when sharing investigation results.

## 8. Hands-On Exercise: Running the Same Program Four Ways

Create `src/com/example/LauncherDemo.java`:

```java
package com.example;

public class LauncherDemo {
    public static void main(String[] args) {
        System.out.println("LauncherDemo started");
        System.out.println("app.env=" + System.getProperty("app.env", "unset"));
        for (int i = 0; i < args.length; i++) {
            System.out.printf("args[%d]=%s%n", i, args[i]);
        }
    }
}
```

Try each approach in turn:

**Method 1 — compile then run main class**

```bash
javac -d out src/com/example/LauncherDemo.java
java -Dapp.env=dev -cp out com.example.LauncherDemo one two
```

**Method 2 — package and run JAR**

```bash
jar --create --file launcher-demo.jar --main-class com.example.LauncherDemo -C out .
java -Dapp.env=jar -jar launcher-demo.jar one two
```

**Method 3 — run source file directly (JDK 11 and later)**

```bash
java -Dapp.env=source src/com/example/LauncherDemo.java one two
```

**Method 4 — run on the module path**

Create `src/com.example.launcher/module-info.java`:

```java
module com.example.launcher {
    exports com.example.launcher;
}
```

Create `src/com.example.launcher/com/example/launcher/Main.java`:

```java
package com.example.launcher;

public class Main {
    public static void main(String[] args) {
        System.out.println("Named module started");
        System.out.println("Module = " + Main.class.getModule().getName());
    }
}
```

Compile and run:

```bash
javac -d mods/com.example.launcher \
    src/com.example.launcher/module-info.java \
    src/com.example.launcher/com/example/launcher/Main.java
java -p mods -m com.example.launcher/com.example.launcher.Main
```

For each method, note the target received by the launcher, where the JVM locates classes, how arguments are passed into the application, and what metadata identifies the entry point. Finally, intentionally omit `Main-Class` from a test JAR or remove the `out` directory from the classpath to observe the errors and explain the messages.

## Takeaways

Running a class name requires the fully qualified name and a proper classpath. Running an executable JAR requires a manifest with `Main-Class`, and dependencies must be distributed explicitly. Running a module uses the module path and `-m`, allowing the JVM to resolve the module graph and package access rules. Source-file mode allows running a `.java` file directly on supported JDKs. In all cases, place JVM options before the target, application arguments after the target, verify the JDK version, and inspect the exact class lookup path when startup fails.
