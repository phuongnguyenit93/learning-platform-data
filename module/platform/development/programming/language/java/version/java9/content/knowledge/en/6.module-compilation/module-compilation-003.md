# Organizing Module Directory Output in Java

When compiling a Java application using JPMS (Java Platform Module System), the output should be organized into **a separate directory for each module**. This structure preserves module boundaries after compilation: each module directory contains `module-info.class` at its root and `.class` files nested under their corresponding package paths.

With `javac`, two key options are:

- `--module-source-path`: specifies the root directory containing the source code of multiple modules.
- `-d`: specifies the root directory where compiled files are written.

For example, if the source code resides in `src/` and the output is written to `out/`, compiling two modules produces `out/com.acme.greeter/` and `out/com.acme.app/`. Each directory is an *exploded module*, which can be placed directly on the module path to run.

## 1. Distinguishing Source Directories and Output Directories

A multi-module project can be organized as follows:

```text
project/
├── src/
│   ├── com.acme.greeter/
│   │   ├── module-info.java
│   │   └── com/acme/greeter/api/Greeter.java
│   └── com.acme.app/
│       ├── module-info.java
│       └── com/acme/app/Main.java
├── out/
└── dist/
```

In this structure:

- `src/` is the module source path root. Each immediate subdirectory represents a module name.
- `src/com.acme.greeter/module-info.java` declares the `com.acme.greeter` module.
- `src/com.acme.app/module-info.java` declares the `com.acme.app` module.
- Directories below `module-info.java` follow package paths, such as `com/acme/greeter/api/`.
- `out/` holds compilation output; it is neither a source directory nor a representation of a single module.
- `dist/` can hold deployment artifacts such as modular JARs after packaging.

The module directory name should match the name declared in `module-info.java`. A module's name is determined by the compiled module descriptor, not merely by its directory name or JAR filename.

## 2. Output Structure Created by `javac -d`

Suppose there are two modules:

**Library module — `src/com.acme.greeter/module-info.java`:**

```java
module com.acme.greeter {
    exports com.acme.greeter.api;
}
```

**Library API — `src/com.acme.greeter/com/acme/greeter/api/Greeter.java`:**

```java
package com.acme.greeter.api;

public final class Greeter {
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

**Application module — `src/com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires com.acme.greeter;
}
```

**Application entry point — `src/com.acme.app/com/acme/app/Main.java`:**

```java
package com.acme.app;

import com.acme.greeter.api.Greeter;

public final class Main {
    public static void main(String[] args) {
        System.out.println(new Greeter().greet("JPMS"));
    }
}
```

From the project root directory, create an empty output directory and compile both modules:

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --module-source-path src -d out -m com.acme.greeter,com.acme.app
```

**Bash:**

```bash
mkdir -p out
javac --module-source-path src -d out -m com.acme.greeter,com.acme.app
```

Meaning of the options:

- `--module-source-path src` tells the compiler that `src` contains module source directories.
- `-d out` sets the root directory for compiled output.
- `-m com.acme.greeter,com.acme.app` requests compilation of the two named modules. The compiler handles the dependency relationships between them according to the module descriptors.

After compilation, the output structure looks like:

```text
out/
├── com.acme.greeter/
│   ├── module-info.class
│   └── com/acme/greeter/api/Greeter.class
└── com.acme.app/
    ├── module-info.class
    └── com/acme/app/Main.class
```

The key point is that `module-info.class` resides at **the root of each module directory**. Classes are placed under package directories inside the corresponding module. Do not place all `module-info.class` files directly inside `out/`, because multiple modules require separate module descriptors.

The `out/com.acme.greeter/` and `out/com.acme.app/` directories are two exploded modules. `.java` source files are not copied here; the output primarily consists of `.class` bytecode and `.class` module descriptors.

## 3. Running the Application from Module Directories

Because `out/` contains compiled module directories, it can be used directly as the module path:

```bash
java --module-path out -m com.acme.app/com.acme.app.Main
```

In the command above:

- `--module-path out` provides the location of resolvable modules.
- `-m com.acme.app/com.acme.app.Main` selects the root module `com.acme.app` and main class `com.acme.app.Main`.
- When resolving `com.acme.app`, the runtime reads the module descriptor and locates `com.acme.greeter` because the application declares `requires com.acme.greeter;`.

Execution output:

```text
Hello, JPMS!
```

On Windows PowerShell, the run command is similar:

```powershell
java --module-path out -m com.acme.app/com.acme.app.Main
```

You can use `--module` instead of the short form `-m`:

```bash
java --module-path out --module com.acme.app/com.acme.app.Main
```

The module path must point to a location where the runtime can find modules. In this example, pointing to `out/` is right because its immediate subdirectories are exploded modules. Pointing to `out/com.acme.app/com/acme/app/` is wrong: that is a package/class directory, not a module root.

## 4. Packaging a Module Directory into a Modular JAR

A compiled module directory can be run directly, or packaged into a modular JAR for distribution. For example, packaging only the library module:

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force dist | Out-Null
jar --create --file dist/com.acme.greeter.jar -C out/com.acme.greeter .
```

**Bash:**

```bash
mkdir -p dist
jar --create --file dist/com.acme.greeter.jar -C out/com.acme.greeter .
```

The `-C out/com.acme.greeter .` option changes the `jar` command's working directory to the root of the compiled module and adds its contents to the JAR. Thus, `module-info.class` is placed at the root of the JAR alongside the package structure, allowing the JAR to retain its module descriptor.

You can inspect the descriptor inside the JAR:

```bash
jar --describe-module --file dist/com.acme.greeter.jar
```

With the example above, the main output looks like:

```text
com.acme.greeter
exports com.acme.greeter.api
requires java.base mandated
```

After packaging the library, you can place both the JAR and the application module directory on the same module path. The example below uses a JAR for the library and an exploded module for the application:

**PowerShell:**

```powershell
java --module-path "dist/com.acme.greeter.jar;out/com.acme.app" -m com.acme.app/com.acme.app.Main
```

**Bash:**

```bash
java --module-path "dist/com.acme.greeter.jar:out/com.acme.app" -m com.acme.app/com.acme.app.Main
```

The result is still:

```text
Hello, JPMS!
```

Note that the separator between multiple module path entries depends on the operating system: Windows uses a semicolon `;`, while Linux/macOS uses a colon `:`.

## 5. Exploded Modules, Modular JARs, and Classpath

These three common forms serve different purposes:

| Form | Structure | Usage |
|---|---|---|
| Exploded module | Module directory containing `module-info.class` and package classes | Place the module directory or the parent directory containing modules on the module path. |
| Modular JAR | JAR with `module-info.class` at the root | Place the JAR file on the module path. |
| Classpath | Directories/JARs loaded into the unnamed module | Used for code running on the classpath, without enforcing full named module boundaries as in this JPMS example. |

A directory containing multiple exploded modules is a convenient output organization during development and testing. Modular JARs are typically better suited when packaging individual modules for distribution or deployment.

Do not confuse `out/` with a classpath just because it is a directory. Its meaning depends on how the runtime uses it: when passed to `--module-path`, the runtime locates modules according to structure and module descriptors; when passed to `--class-path`, the contents are processed via the classpath mechanism.

## 6. Common Mistakes When Organizing Output Directories

**Setting the wrong module source path**

If you use `--module-source-path src/com.acme.app` when the project has multiple modules side by side, the compiler can no longer see the entire source layout as intended. Set the module source path to the shared root directory, such as `src`.

**Missing `module-info.java` at the root of the module source directory**

For an explicit named module, the descriptor file resides directly in `src/<module-name>/module-info.java`. Do not place this file inside a package directory.

**Mismatched module directory name or declared name**

The source directory name should match the name inside `module-info.java`. When running, use the exact declared module name, such as `com.acme.app`.

**Pointing the module path to a package directory**

The module path must point to the root of an exploded module or a location containing modules. A package path like `out/com.acme.app/com/acme/app` is not a module root.

**Stale leftover output**

Compiling into a directory that already contains old output can leave behind classes that no longer correspond to the current source code. In your build workflow, use a clean output directory or your build tool's clean task before recompiling. Do not use a directory containing source data or documentation as the `-d` target directory.

**Confusing `-d` with `--module-path`**

`-d` is where `javac` writes output files. `--module-path` is where the compiler or runtime looks for dependency modules. These two paths can point to different locations and solve two different tasks.

## 7. Output Structure Verification Checklist

Before running a modular application, confirm:

1. Each module has its own source directory under the module source path root.
2. `module-info.java` resides directly in the root directory of the source module.
3. The compile command uses `--module-source-path` pointing to the shared root directory.
4. The `javac` command uses `-d` pointing to a separate, clean output directory.
5. After compilation, each module directory in the output contains `module-info.class` at its root.
6. Class files reside under the proper package paths.
7. The run command uses `--module-path` pointing to exploded modules or modular JARs.
8. The module name and main class name in `-m` match the actual module descriptor and package.

Keeping source directories, output directories, and distribution directories separate keeps the JPMS structure clear at both compile time and runtime. With multiple modules, maintaining one output directory per module keeps module descriptors and package classes together, reducing confusion when resolving dependencies or packaging the application.