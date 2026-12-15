# Running Modules with java --module or -m

## Objective

After compiling a modular application, you need to launch the right main module so that Java locates dependencies on the module path and invokes the class containing the `main` method. The Java launcher provides two forms for the same option:

- **-m** is the short form.
- **--module** is the full form.

Both specify the module to run. You can explicitly write the main class after a forward slash, or let the launcher use the main class declared in the modular JAR's metadata.

This guide focuses on running JPMS applications on modern JDKs, with examples compatible with Java 17 and later.

## 1. Basic Syntax

General syntax:

~~~bash
java [options] --module module[/mainclass] [application-args...]
~~~

Equivalent short form:

~~~bash
java [options] -m module[/mainclass] [application-args...]
~~~

Where:

- **java** is the launcher that starts the Java runtime environment.
- **options** contains options such as module path, runtime configuration, or diagnostic flags.
- **module** is the name of the module to launch, taken from the module descriptor.
- **mainclass** is the fully qualified name of the class containing the `main` method, separated from the module name by a forward slash.
- **application-args** are the arguments passed into the `main` method.

Example:

~~~bash
java --module-path mods -m com.acme.app/com.acme.app.Main
~~~

The command above instructs the launcher to find the `com.acme.app` module on the `mods` module path, then invoke the `com.acme.app.Main` class.

An equivalent way to write this:

~~~bash
java -p mods --module com.acme.app/com.acme.app.Main
~~~

`-p` is the short form of `--module-path`. `-m` and `--module` are two forms of the exact same option; they are not two different execution modes.

## 2. Module Path and How the Launcher Resolves Modules

A modular application typically consists of multiple modules. The main module can require other modules via `requires` in `module-info.java`.

Example:

~~~java
module com.acme.app {
    requires com.acme.greeter;
}
~~~

When running:

~~~bash
java --module-path mods -m com.acme.app/com.acme.app.Main
~~~

the launcher locates the root module `com.acme.app`, reads its module descriptor, and resolves the dependencies that this module requires. Dependency modules must also be available on the module path or belong to the platform modules provided by the runtime.

### What can the module path contain?

The module path can point to:

- A directory containing compiled module directories (exploded modules), each with `module-info.class`.
- A directory containing modular JARs.
- Other module inputs supported by the module finder, including automatic modules when a library lacks a module descriptor.

Example:

~~~text
project/
├── src/
│   ├── com.acme.greeter/
│   └── com.acme.app/
├── out/
│   ├── com.acme.greeter/
│   │   ├── module-info.class
│   │   └── com/acme/greeter/api/Greeter.class
│   └── com.acme.app/
│       ├── module-info.class
│       └── com/acme/app/Main.class
└── mods/
    ├── com.acme.greeter.jar
    └── com.acme.app.jar
~~~

With this structure:

- `out` is the module path for compiled modules in directory form.
- `mods` is the module path for modular JARs.

A module's name is determined from its module descriptor or automatic module naming rules. You should not infer a module name solely from the JAR filename.

### Module path vs. classpath

| Option | Role |
|---|---|
| --module-path or -p | Supplies modules for the module resolver to locate and resolve |
| --class-path or -cp | Supplies classes and JARs on the classpath, belonging to the unnamed module in a JPMS context |

When running a named module with `-m`, place the modular modules and their dependencies on the module path. The classpath remains useful for libraries or code not yet migrated to JPMS, but it does not satisfy the `requires` relationship of a named module.

If a modular JAR is placed on the classpath, its module descriptor is not used to resolve it as a named module. Therefore, a command using `-m` needs an appropriate module path.

## 3. Specifying the Main Class Explicitly

The clearest way to run a compiled module is to write both the module name and the main class name:

~~~bash
java -p out -m com.acme.app/com.acme.app.Main
~~~

The part before the forward slash is the module name. The part after the slash is the fully qualified Java class name, including the package.

The main class must reside in the specified module and have a `main` method suitable for the launcher. For typical Java applications, the commonly used signature is:

~~~java
public static void main(String[] args)
~~~

The class name must be fully qualified. For example, if the class declares `package com.acme.app` and the class name is `Main`, the name to pass is `com.acme.app.Main`, not just `Main`.

### When a module lacks main class metadata

For compiled module directories or modular JARs that have not declared a main class, specify the main class directly:

~~~bash
java --module-path out --module com.acme.app/com.acme.app.Main
~~~

If you omit `/mainclass` when the module lacks main class metadata, the launcher does not know which class to invoke and reports an error stating that the module does not have a main class.

## 4. Running a Module Without Writing the Main Class Name

You can run using just the module name if the modular JAR already declares a main class. Use the `--main-class` option of the `jar` tool during packaging:

~~~bash
jar --create --file mods/com.acme.app.jar --main-class com.acme.app.Main -C out/com.acme.app .
~~~

This option writes the module's main class into the modular JAR's metadata. Afterward, you can run:

~~~bash
java --module-path mods --module com.acme.app
~~~

Or the short form:

~~~bash
java -p mods -m com.acme.app
~~~

The launcher retrieves the main class from the packaged metadata and invokes its `main` method. This is a convenient way to distribute a modular application with a predefined entry point.

You can inspect the JAR's metadata:

~~~bash
jar --describe-module --file mods/com.acme.app.jar
~~~

The module description will show the module name, dependencies, packages, and main class if that metadata was declared. If the JAR has no main class metadata, use the `/mainclass` syntax.

## 5. Complete Example with Two Modules

The example consists of two modules:

- `com.acme.greeter` exports an API package containing the `Greeter` class.
- `com.acme.app` requires `com.acme.greeter` and invokes the `Main` class.

Source structure:

~~~text
src/
├── com.acme.greeter/
│   ├── module-info.java
│   └── com/acme/greeter/api/Greeter.java
└── com.acme.app/
    ├── module-info.java
    └── com/acme/app/Main.java
~~~

### Library module

File `src/com.acme.greeter/module-info.java`:

~~~java
module com.acme.greeter {
    exports com.acme.greeter.api;
}
~~~

File `src/com.acme.greeter/com/acme/greeter/api/Greeter.java`:

~~~java
package com.acme.greeter.api;

public final class Greeter {
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

### Application module

File `src/com.acme.app/module-info.java`:

~~~java
module com.acme.app {
    requires com.acme.greeter;
}
~~~

File `src/com.acme.app/com/acme/app/Main.java`:

~~~java
package com.acme.app;

import com.acme.greeter.api.Greeter;

public class Main {
    public static void main(String[] args) {
        String name = args.length == 0 ? "Java" : args[0];
        System.out.println(new Greeter().greet(name));
    }
}
~~~

### Compiling the modules

Open a terminal in the directory containing `src/` and run:

~~~bash
javac --release 17 -d out --module-source-path src -m com.acme.greeter,com.acme.app
~~~

Explanation:

- `--release 17` selects the language level, Java SE APIs, and class file format compatible with Java 17.
- `-d out` places the `.class` files into the `out` directory.
- `--module-source-path src` specifies where the module sources are located.
- `-m com.acme.greeter,com.acme.app` instructs `javac` to compile the two listed modules.

Note: in the `javac` command, `-m`/`--module` selects the modules to compile. In the `java` command, `-m`/`--module` selects the module to launch. The meaning depends on the tool being invoked.

After compilation, the `out` structure looks like:

~~~text
out/
├── com.acme.greeter/
│   ├── module-info.class
│   └── com/acme/greeter/api/Greeter.class
└── com.acme.app/
    ├── module-info.class
    └── com/acme/app/Main.class
~~~

### Running with module name and main class

~~~bash
java --module-path out --module com.acme.app/com.acme.app.Main Ada
~~~

Output:

~~~text
Hello, Ada!
~~~

You can use the short form:

~~~bash
java -p out -m com.acme.app/com.acme.app.Main Linh
~~~

Output:

~~~text
Hello, Linh!
~~~

### Packaging into modular JARs

Create the `mods` directory and package each module:

~~~bash
mkdir mods
jar --create --file mods/com.acme.greeter.jar -C out/com.acme.greeter .
jar --create --file mods/com.acme.app.jar --main-class com.acme.app.Main -C out/com.acme.app .
~~~

The greeter JAR contains the module descriptor and the API package. The app JAR contains the module descriptor, the `Main` class, and the main class metadata.

Run the application using the module name:

~~~bash
java --module-path mods --module com.acme.app Minh
~~~

Output:

~~~text
Hello, Minh!
~~~

You can use `-m` instead of `--module`:

~~~bash
java -p mods -m com.acme.app
~~~

When no application argument is provided, the program uses the default value `Java` and prints:

~~~text
Hello, Java!
~~~

The example was compiled with `javac --release 17` and run on JDK 24. Both `-m` and `--module` forms run properly with the specified main class; a modular JAR with main class metadata also runs when only the module name is given.

## 6. Passing Arguments to the Application

Arguments placed after the module and main class specification are passed into `args` of the `main` method:

~~~bash
java -p mods -m com.acme.app/com.acme.app.Main --name Ada --verbose
~~~

In this case, `args` receives the strings:

~~~text
args[0] = --name
args[1] = Ada
args[2] = --verbose
~~~

The launcher processes Java's own options before the module specification. Arguments appearing after the module selector are forwarded to the application. Therefore, place the forward slash and arguments in the right positions to avoid confusing JVM options with program arguments.

If the application needs configuration arguments, parse `args` inside `main` or pass them to a command-line parsing library. `java -m` only selects the entry point; it does not parse application business options on its own.

## 7. Useful Launcher Options When Running Modules

| Option | Purpose |
|---|---|
| --module-path, -p | Specifies where to locate modules |
| --module, -m | Specifies the module to run |
| --show-module-resolution | Prints information about resolved modules |
| --list-modules | Lists modules observable by the runtime |
| --describe-module | Displays a description of a module |
| --add-modules | Adds root modules to the resolution process when needed |
| --add-reads | Supplements readability relationships in migration or special integration scenarios |
| --add-exports | Supplements package export access at runtime for a target module |

Example of diagnosing the resolution process:

~~~bash
java --show-module-resolution --module-path mods -m com.acme.app/com.acme.app.Main
~~~

Listing modules:

~~~bash
java --list-modules
~~~

Inspecting a specific module:

~~~bash
java --describe-module com.acme.app
~~~

`--add-reads` and `--add-exports` can be helpful during system migration or temporary compatibility workarounds. In stable modular applications, dependencies and APIs should be expressed in the module descriptor so runtime configuration remains clear and reproducible.

## 8. Common Errors When Using -m or --module

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Error: Module ... not found | The module path does not contain the module or the module name is wrong | Check `-p`/`--module-path` and the name in the module descriptor |
| Module ... does not have a main class | `/mainclass` was omitted and the modular JAR does not declare a main class | Specify `/com.example.Main` or package with `jar --main-class` |
| Main class not found | Wrong class name, missing package, or class is not inside the module | Check the package, class name, and compiled output contents |
| Package not readable | Missing `requires` or dependency was not resolved | Check `module-info.java` and the module path |
| Package not accessible | Providing module has not exported the required package | Check `exports` or qualified `exports` |
| NoClassDefFoundError at runtime | Runtime dependency is missing or module path/classpath configuration is wrong | Verify dependencies are packaged and present at runtime |
| Wrong main class executed | Wrong module selector or main class metadata used | Specify `module/mainclass` explicitly or check `jar --describe-module` |

When diagnosing issues, separate the questions: did the launcher find the module, was the module resolved, does the main class exist, and can the application access the dependency? Each step corresponds to a different part of the configuration.

## 9. Pre-Deployment Checklist

- Verify the exact module name from the module descriptor or `jar --describe-module` output.
- Ensure all required dependencies are present on the module path.
- Specify the main class explicitly using `/mainclass` or declare the main class when packaging the modular JAR.
- Test the launch command on the exact JDK/runtime supported by the product.
- Place application arguments after the module selector so they are passed into `args`.
- Inspect module resolution when the application fails to launch as expected.
- Use `--release` during compilation to control the Java SE baseline, and verify that external dependencies are compatible with that baseline.

## Conclusion

`java -m` and `java --module` are two equivalent ways to launch a named module. The module path provides modules and dependencies for resolution. You can specify the main class directly with `module/mainclass`; if the modular JAR already records main class metadata via `jar --main-class`, the launcher can run using just the module name.

When deploying, check the module path, module name, main class, and runtime dependencies together. Mastering these four elements keeps modular launch commands clear, easy to diagnose, and aligned with JPMS organization in modern Java.