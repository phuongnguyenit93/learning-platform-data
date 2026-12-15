# Configuring `--module-path` and `--module-source-path`

## Objective

When compiling an application using the Java Platform Module System (JPMS), the compiler needs to know two kinds of inputs: the source code of the modules being compiled and the compiled modules they depend on. The two options `--module-source-path` and `--module-path` address these two different needs.

- `--module-source-path` specifies the location of the source code for one or more modules so `javac` can locate `module-info.java` and the corresponding `.java` files.
- `--module-path` specifies the location of already resolvable modules, such as a directory containing exploded modules or modular JARs. This option is used both at compile time and at launch time.

Understanding these two paths properly helps avoid `module not found` errors, prevents placing libraries onto the class path by mistake, and keeps the build configuration aligned with the runtime configuration.

## 1. Distinguishing the Path Options

| Option | Data Searched | When Used |
|---|---|---|
| `--module-source-path` | Source code of modules, including `module-info.java` and Java classes | Compiling with `javac` |
| `--module-path` (`-p`) | Compiled modules: exploded modules or modular JARs | Compiling and running |
| `--class-path` (`-cp`, `-classpath`) | Classes and JARs belonging to the class path / unnamed module | Compiling and running class path applications or class path libraries |
| `--source-path` | Regular Java source code not organized as a set of modules | Compiling regular source code |

`--module-source-path` does not replace `--module-path`: one path contains `.java` files to compile, while the other contains modules that the module being compiled needs to read. Likewise, `--module-path` is not where uncompiled module source code is placed.

For a named module, `requires` directives are resolved through the module system. Placing a regular JAR on `--class-path` does not make it automatically satisfy a named `requires`. If a library does not yet have a module descriptor, check how the JDK recognizes that library before choosing the packaging approach and path.

## 2. Source Directory Structure for Multiple Modules

With a shared source root, a manageable layout is a subdirectory under the source root named after the module. Inside each module directory, `module-info.java` sits at the root alongside packages following the standard Java directory layout.

```text
project/
├── src/
│   ├── com.example.model/
│   │   ├── module-info.java
│   │   └── com/example/model/Greeting.java
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/Main.java
└── out/
```

For example, `src/com.example.app/module-info.java` declares `module com.example.app { ... }`. The module directory name must match the module name in the descriptor. Packages still reside in subdirectories such as `com/example/app`.

## 3. Compiling Multiple Modules from Source

Suppose module `com.example.model` provides the `Greeting` API, and module `com.example.app` calls that API.

**`src/com.example.model/module-info.java`**

```java
module com.example.model {
    exports com.example.model;
}
```

**`src/com.example.model/com/example/model/Greeting.java`**

```java
package com.example.model;

public final class Greeting {
    private Greeting() {}

    public static String message() {
        return "Hello from JPMS";
    }
}
```

**`src/com.example.app/module-info.java`**

```java
module com.example.app {
    requires com.example.model;
}
```

**`src/com.example.app/com/example/app/Main.java`**

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println(com.example.model.Greeting.message());
    }
}
```

### Compilation Command

Create the output directory before invoking the compiler:

```powershell
New-Item -ItemType Directory -Force out
javac --module-source-path src -d out -m com.example.model,com.example.app
```

On Linux or macOS, the equivalent command to create the directory is `mkdir -p out`; the `javac` command remains the same.

Meaning of each part:

- `--module-source-path src`: tells `javac` to search for source modules under the `src` source root.
- `-d out`: writes the `.class` files and `module-info.class` into the `out` output directory.
- `-m com.example.model,com.example.app`: compiles the two named modules. The list of module names is comma-separated.

After compilation, the output has a structure like this:

```text
out/
├── com.example.model/
│   ├── module-info.class
│   └── com/example/model/Greeting.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
```

Because both source modules reside under the same source root, `javac` can locate the dependency's descriptor and source code in the module source path. In this case, there is no need to add `--module-path` for `com.example.model` since it is being compiled from the source tree in the same command.

## 4. Using `--module-path` When Dependencies Are Already Packaged

In real-world projects, a library is often built beforehand and provided as a modular JAR. In that case, the module being compiled gets its source code from `--module-source-path`, while packaged dependencies are located via `--module-path`.

First, create a JAR from the compiled output of module `com.example.model`:

```powershell
New-Item -ItemType Directory -Force lib
jar --create --file lib/com.example.model.jar -C out/com.example.model .
```

In this command, `-C out/com.example.model .` places the contents of the exploded module at the root of the JAR, including `module-info.class`.

Suppose the application source code is placed separately in `app-src/com.example.app/`, containing `module-info.java` and `com/example/app/Main.java`. Compile the application module separately:

```powershell
New-Item -ItemType Directory -Force out-app
javac --module-path lib --module-source-path app-src -d out-app -m com.example.app
```

Here:

- `--module-path lib`: searches for module `com.example.model` in the modular JAR located in the `lib` directory.
- `--module-source-path app-src`: searches only for the source code of the application module.
- `-m com.example.app`: instructs the compiler to compile the application module.

On Linux or macOS, the two directory creation commands can be written as `mkdir -p lib` and `mkdir -p out-app`.

## 5. Using `--module-path` When Running the Application

`--module-source-path` is only for the compilation step. At runtime, the JVM needs compiled modules, so the runtime configuration uses `--module-path`.

With the example where all modules were compiled into `out`, run:

```bash
java --module-path out -m com.example.app/com.example.app.Main
```

Stdout:

```text
Hello from JPMS
```

The `-m module/class` syntax specifies the root module and the class containing the `main` method. In the example, the root module is `com.example.app`, and the entry class is `com.example.app.Main`.

If the application was compiled separately and the dependency resides in `lib`, the runtime must include both the application output and the library on the module path.

PowerShell on Windows:

```powershell
java --module-path "out-app;lib" -m com.example.app/com.example.app.Main
```

Linux or macOS:

```bash
java --module-path "out-app:lib" -m com.example.app/com.example.app.Main
```

The module path is a list of multiple entries. The separator between entries depends on the operating system: Windows uses a semicolon `;`, while Linux and macOS use a colon `:`. The comma in `-m module.one,module.two` is a module name separator, not a path separator.

## 6. Combining Multiple Directories or JARs on the Module Path

`--module-path` accepts one or more locations. An entry can be a directory containing exploded modules or modular JARs; multiple entries are joined into a list following the operating system's separator rules.

Example on Windows:

```powershell
javac --module-path "lib;vendor\modules" --module-source-path src -d out -m com.example.app
java --module-path "out;lib;vendor\modules" -m com.example.app/com.example.app.Main
```

Example on Linux or macOS:

```bash
javac --module-path "lib:vendor/modules" --module-source-path src -d out -m com.example.app
java --module-path "out:lib:vendor/modules" -m com.example.app/com.example.app.Main
```

If a path contains spaces, enclose the entire option value in quotes appropriate for your shell. In PowerShell, double quotes are usually the most readable; in POSIX shells, either single or double quotes can be used.

## 7. Diagnosing Common Errors

### `module not found` at compile time

The cause is usually that the required module is missing from the module source path or module path. Check:

1. Does the name in `requires` match the module name in the dependency's `module-info.java`?
2. If the dependency is a source module, is its module directory located under `--module-source-path`?
3. If the dependency is already compiled, is the directory containing the exploded module or modular JAR on `--module-path`?
4. Does the modular JAR actually contain `module-info.class` and the expected module name?

### `module ... not found in module source path`

The compiler cannot find the source module specified with `-m`. Check the source root and the `src/<module-name>/module-info.java` directory structure; the module name in the path must match the requested module name.

### `FindException` at runtime

The compiler may have found the dependency in the build environment, but the `java` command is missing the dependency on the runtime module path. Compare the compile-time and runtime module path configurations. Every dependency required to resolve the root module must be present in the runtime configuration.

### Package not visible or module does not read another module

This may be a module relationship error rather than a path error. Check `requires` in the calling module and `exports` of the package in the providing module. `--module-path` only helps locate modules; it does not automatically grant read access or export packages.

### Verifying the contents of a modular JAR

Use the following command to inspect the module name and descriptor declared by a JAR:

```bash
jar --describe-module --file lib/com.example.model.jar
```

To see which modules the JVM resolves at runtime, add `--show-module-resolution` to the `java` command. This is a useful way to verify the root module and the actual dependencies found.

## 8. Mistakes to Avoid

- Putting source code directories on `--module-path`: module source code needs to be located via `--module-source-path` when using multi-module compilation.
- Putting modular JARs on `--module-source-path`: compiled JARs need to be located via `--module-path`.
- Configuring the module path only at compile time: runtime has its own module path, which must contain the required dependencies when the application launches.
- Placing a JAR required for `requires` onto the class path and expecting it to resolve as a named module: the class path and module path serve different roles.
- Using the wrong OS path separator: Windows uses `;`, while Linux/macOS uses `:` for multiple path entries.
- Confusing `-m` module lists with path lists: `-m` separates module names with commas; the module path separates entries with the OS-specific path separator.
- Skipping output directory creation: create `out` or `out-app` before passing it as the `-d` target so the example commands can run independently.

## 9. Build and Runtime Configuration Checklist

- [ ] Each source module has `module-info.java` in the right module directory.
- [ ] The source root is passed to `--module-source-path` and the directory structure matches the module names.
- [ ] Compiled dependencies are placed in directories/JARs on `--module-path`.
- [ ] The modules to compile are explicitly specified with `-m`.
- [ ] The output directory exists before passing it to `-d`.
- [ ] The run command uses `--module-path` containing the application module and all required dependencies.
- [ ] The module path separator matches Windows or Linux/macOS.
- [ ] Both the build command and run command have been tested in the actual deployment environment.

## References

1. [The javac Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html), describing `--module-path`, `--module-source-path`, `-d`, and `-m`.
2. [The java Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), describing the module path and module launch syntax.
3. [The jar Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html), how to create and inspect modular JARs.
4. [Java Language Specification, Java SE 24 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.7), module descriptor structure and `requires` directives.