# Configuring Class Path, Module Path, and Additional Modules in Java

Java has two common mechanisms for locating and resolving library code: the **class path** for code running in the unnamed module and the **module path** for named modules in the Java Platform Module System (JPMS). When you need to activate an additional module that the application does not automatically pull into the initial module graph, you can use the `--add-modules` option.

These options are used when compiling and running programs. The examples below use current syntax compatible with Java 17 and later; the commands were verified with JDK 24.

## 1. What Is the Class Path?

The class path is a list of directories, JAR files, or ZIP files where the compiler and JVM search for Java classes. It is commonly used for applications that do not declare modules or libraries included in the traditional way.

Two primary commands:

- `javac --class-path <path>` or `javac -cp <path>`: specifies where `javac` looks for dependent classes when compiling.
- `java --class-path <path>` or `java -cp <path>`: specifies where the JVM looks for application and library classes when running.

A class path entry can be:

- A root directory containing a compiled package tree, such as `out/`.
- A JAR file containing classes, such as `lib/textlib.jar`.
- A ZIP file containing classes.
- A list of multiple directories or archives.

If a directory contains the class `com.example.text.Text`, the structure must start from the class path root directory as follows:

~~~text
out/
└── com/
    └── example/
        └── text/
            └── Text.class
~~~

The JVM looks up the class by its fully qualified name `com.example.text.Text`, corresponding to the relative path `com/example/text/Text.class` under each class path entry. Entries are searched in order; if the same class name appears in multiple locations, the first entry found can shadow the others. Therefore, avoid placing multiple different versions of the same library on the class path.

### Example: Using a Library JAR on the Class Path

Suppose the library is compiled and packaged as `lib/textlib.jar`, containing the following class:

~~~java
package com.example.text;

public class Text {
    public static String message() {
        return "Hello from class path";
    }
}
~~~

The application using that class:

~~~java
package com.example.app;

import com.example.text.Text;

public class Main {
    public static void main(String[] args) {
        System.out.println(Text.message());
    }
}
~~~

In PowerShell, create the output directories, compile the library, and package the JAR:

~~~powershell
New-Item -ItemType Directory -Force lib,lib-classes,out | Out-Null
javac --release 17 -d lib-classes src-lib/com/example/text/Text.java
jar --create --file lib/textlib.jar -C lib-classes .
~~~

Compile the application with the library on the class path:

~~~powershell
javac --release 17 --class-path "lib/textlib.jar" -d out src/com/example/app/Main.java
~~~

Run the application on Windows:

~~~powershell
java --class-path "out;lib/textlib.jar" com.example.app.Main
~~~

Output:

~~~text
Hello from class path
~~~

On Linux or macOS, the separator between class path entries is a colon (`:`), so the corresponding run command is:

~~~bash
java --class-path "out:lib/textlib.jar" com.example.app.Main
~~~

You can use a wildcard to include JARs directly inside a directory on the class path, such as `lib/*`. This wildcard avoids listing every JAR individually; it does not search recursively for JARs in subdirectories.

## 2. What Is the Module Path?

The module path is a list of locations where Java searches for named modules. A named module is identified by a `module-info.class` file in a compiled module or in a modular JAR. The `module-info.java` source file declares the module name, its dependencies, and packages exported to other modules.

Key options:

- `javac --module-path <path>` or `javac -p <path>`: where the compiler searches for dependent modules.
- `java --module-path <path>` or `java -p <path>`: where the JVM searches for modules at runtime.
- `java --module <module>` or `java -m <module>`: launches the specified module; `/fully.qualified.MainClass` can be appended to specify the main class explicitly.

A module path entry can point to a modular JAR or a directory containing exploded modules. For example, if the `mods` directory contains `com.example.app` and `com.example.greeter`, you can use `mods` as the module path.

### Module Descriptors and Dependencies

A module declares what it requires and which packages are accessible from the outside. For example:

~~~java
module com.example.greeter {
    exports com.example.greeter;
}
~~~

`exports` exposes a package to other modules that read this module. It does not turn every internal package into public API.

An application module declares dependencies using `requires`:

~~~java
module com.example.app {
    requires com.example.greeter;
}
~~~

When the application module requires `com.example.greeter`, the module resolver must locate that module on the module path. Dependencies declared with `requires` are included in the module graph when resolving the application.

### Example: Two Modules Running on the Module Path

Source code structure:

~~~text
src/
├── com.example.greeter/
│   ├── module-info.java
│   └── com/example/greeter/Greeter.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

`src/com.example.greeter/module-info.java`:

~~~java
module com.example.greeter {
    exports com.example.greeter;
}
~~~

`src/com.example.greeter/com/example/greeter/Greeter.java`:

~~~java
package com.example.greeter;

public class Greeter {
    public String message() {
        return "Hello from module path";
    }
}
~~~

`src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.greeter;
}
~~~

`src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.greeter.Greeter;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Greeter().message());
    }
}
~~~

Compile both modules from the project root directory:

~~~bash
javac --release 17 -d mods --module-source-path src -m com.example.greeter,com.example.app
~~~

`--module-source-path src` specifies how to locate source code according to the module directory layout; `-m` selects the modules to compile; `-d mods` places the compiled output in the `mods` directory.

After compilation, the output directory looks like:

~~~text
mods/
├── com.example.greeter/
│   ├── module-info.class
│   └── com/example/greeter/Greeter.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

Run the application module:

~~~bash
java --module-path mods --module com.example.app/com.example.app.Main
~~~

Output:

~~~text
Hello from module path
~~~

You can package each module directory into a modular JAR with the `jar` tool:

~~~bash
mkdir -p mlib
jar --create --file mlib/com.example.greeter.jar -C mods/com.example.greeter .
jar --create --file mlib/com.example.app.jar -C mods/com.example.app .
java --module-path mlib --module com.example.app/com.example.app.Main
~~~

At runtime, the JVM locates the two modular JARs in `mlib`, reads their descriptors, resolves `requires com.example.greeter`, and launches the main class of `com.example.app`.

## 3. Differences Between Class Path and Module Path

| Criterion | Class path | Module path |
|---|---|---|
| Search unit | Class directories, JARs, ZIPs | Modular JARs or exploded module directories |
| Code model | Unnamed module | Named modules |
| Dependency declaration | Typically relies on libraries placed on the class path | `requires` in `module-info.java` |
| Package exposure | Class path code has no JPMS export boundaries | `exports` specifies packages accessible to other modules |
| Common run style | Specify the main class | Specify the module with `-m` or `--module` |
| How specified | `-cp` or `--class-path` | `-p` or `--module-path` |

Class path and module path can appear together in the same launch command. In that case, classes from the class path belong to the unnamed module; named modules are resolved from the module path. Ensure the application and libraries are placed under the mechanism their structure requires.

If you place a JAR containing `module-info.class` onto the class path, the application uses that JAR as a class path library; the descriptor is not used to create a named module during that run. Thus, a JAR's placement can change how Java applies module boundaries.

A JAR without `module-info.class` placed on the module path can be treated as an **automatic module**. The module name can come from the `Automatic-Module-Name` attribute in the manifest or be derived from the JAR filename. This mechanism supports gradual library adoption; for modules you develop yourself, an explicit descriptor keeps names, dependencies, and APIs more stable.

## 4. Adding Modules with --add-modules

`--add-modules` instructs the resolver to add one or more modules as additional root modules alongside the application's initial modules. This option is available on both `java` and `javac`.

Syntax:

~~~bash
java --add-modules module.name --class-path out com.example.Main
javac --add-modules module.name --class-path lib/example.jar -d out src/com/example/Main.java
~~~

You can specify multiple modules separated by commas:

~~~bash
java --add-modules java.sql,jdk.httpserver --class-path out com.example.Main
~~~

Several special values are supported:

- `ALL-DEFAULT`: the default modules.
- `ALL-SYSTEM`: all system modules.
- `ALL-MODULE-PATH`: all modules found on the module path.

Only use broad values when you genuinely need to expand the set of resolved modules. Usually, it is better to specify concrete module names so the configuration remains easy to understand and limits unexpected dependencies.

### Example: Adding the System Module jdk.httpserver

The following application uses the `HttpServer` API from the `jdk.httpserver` system module:

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;

public class HttpModuleCheck {
    public static void main(String[] args) throws Exception {
        HttpServer server =
            HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);

        System.out.println(server.getAddress().getPort() > 0);
        server.stop(0);
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 --add-modules jdk.httpserver -d out src/HttpModuleCheck.java
java --add-modules jdk.httpserver --class-path out HttpModuleCheck
~~~

Output:

~~~text
true
~~~

Port `0` is requested so the operating system picks an available port. The program checks that the assigned port is positive and then stops the server; the result does not depend on a specific port number.

When a named module is already declared in `requires` of an application module, the resolver automatically includes it in the dependency graph. There is no need to add `--add-modules` merely to repeat a declared dependency. This option is useful when adding a root module that the application does not directly require, such as a system module used by a class path application.

## 5. Distinguishing --add-modules from Module Access Options

Some JPMS errors are not caused by a missing module. The following options handle different aspects:

- `--add-reads source=target` adds a readability edge between two modules.
- `--add-exports source/package=target` allows the target module to access the specified package of the source module.
- `--add-opens source/package=target` opens a package for deep reflection from the target module.

These options do not replace `--add-modules`. If a module has not been found or resolved yet, check the module path and module graph first. Only use options that widen access when there is a specific compatibility requirement; for new code, declare `requires`, `exports`, or `opens` properly in the descriptors of modules you control.

## 6. Inspecting and Diagnosing Configuration

The following commands help identify which modules Java sees and why a run configuration fails:

| Command | Purpose |
|---|---|
| `java --list-modules` | List system modules and modules observable from the runtime. |
| `java --describe-module java.sql` | View the descriptor of a specific module. |
| `java --show-module-resolution -m com.example.app/com.example.app.Main` | Display module resolution steps on startup. |
| `java --validate-modules` | Validate observable modules for correctness and conflicts. |
| `javac --module-path mods ...` | Compile when dependent modules need to be located. |

Common error messages:

- **`ClassNotFoundException` or `NoClassDefFoundError`:** check the runtime class path, the fully qualified class name, and whether the JAR actually contains the required class.
- **`package ... does not exist` during compilation:** check the class path or module path passed to `javac`, the package name, and compiled libraries.
- **`module not found`:** check the name in `requires` or `--add-modules`, the module path, and the modular JAR or module directory layout.
- **Package not exported or module not readable:** check `exports` and `requires` in the descriptor. Only consider `--add-exports` or `--add-reads` when special compatibility is needed.
- **Multiple library versions causing inconsistent behavior:** check class path order and remove unnecessary duplicate JARs.

Always verify compilation and execution commands separately. A library present on `javac`'s class path but missing from `java`'s class path can still allow the application to compile successfully while failing at runtime.

## 7. Best Practices for Configuring Dependencies

- Use `--class-path` for class path applications and `--module-path` for named module applications/modules; do not mix the two mechanisms out of habit.
- Declare dependencies of a named module in `module-info.java` using `requires`, and only `exports` packages intended as API.
- Maintain a single clear source for each library version; check class path order when duplicate class names exist.
- Use relative paths or reproducible build configurations; enclose paths in quotes when they contain spaces.
- Remember that the multi-entry separator is `;` on Windows and `:` on Linux/macOS.
- Use `--add-modules` for specific additional root modules; avoid adding all modules if the application does not need them.
- Inspect the module path with `--show-module-resolution` and `--validate-modules` when resolution errors occur.
- For projects using Maven or Gradle, manage dependencies and module configuration via the build script; direct `javac`/`java` commands are useful for understanding or reproducing configuration errors.
- Avoid setting a global class path in shared development environments. Passing explicit class path and module path per command makes configurations easier to reproduce and diagnose.

When chosen appropriately, the class path lets applications and libraries without module descriptors work together; the module path adds named dependency resolution and clear package boundaries. `--add-modules` only expands the set of resolved root modules when necessary.