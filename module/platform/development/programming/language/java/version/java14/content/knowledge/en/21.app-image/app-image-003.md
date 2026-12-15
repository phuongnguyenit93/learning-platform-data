# Selecting the Module and Entry-Point Class of a Modular Application When Creating an App Image

> **Java 14 → App image.** In Java 14, the **`jpackage`** tool was introduced in *incubating* state (JEP 343); by **Java 16 (JEP 392)**, `jpackage` became an official tool. Therefore, this lesson uses the **current `jpackage` syntax**, and does not teach the `jdk.incubator.jpackage` module or legacy workflows. The topic focuses on specifying the **entry-point module** and the **`main` class** when creating an **application image** with `--type app-image`, using Java/JDK 17+ commands and JDK 25 documentation.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **Java module**, **module path**, **main module**, **main class**, **application image**, and **runtime image**.
2. Write the correct `jpackage --type app-image --module-path <path> --module <module>/<main-class>` command for a modular Java application.
3. Know when you can **omit the `/main-class` part** and when you must **explicitly specify the startup class**.
4. Understand why **`--main-class` alone is not how you declare the main class of a modular application** with `jpackage`.
5. Create a Java 17 project with **two modules using `requires`/`exports`**, compile, package modular JARs, test run, and build an app image.
6. Inspect module names and entry points using `jar --describe-module` and `java --module-path ... --module ...` before packaging.
7. Launch the application from the app image on Linux, Windows, and macOS; know why you **do not cross-build native images/installers** for another OS.
8. Diagnose common errors: wrong module path, wrong module name, confusing package names, missing `main`, missing dependencies, or mixing modular/non-modular modes.
9. Apply practical QA procedures and avoid relying on obsolete incubating features.

## 2. What is an app image, and how does it differ from a "runtime image"?

In `jpackage`, an **application image (app image)** is an application directory tree laid out to run on the **target operating system**, consisting of a launcher and a suitable Java runtime. It is created by:

~~~bash
jpackage --type app-image ...
~~~

This is a **command fragment**; the `...` represents remaining parameters that must be supplied, not a complete executable command.

Easily confused concepts:

| Concept | Meaning | Selected by |
| --- | --- | --- |
| **Named module** | A named module declared in `module-info.java`, e.g., `org.acme.app` | Project structure, `module-info.java` |
| **Main module** | Module containing the application's starting point | `--module org.acme.app` |
| **Main class** | Class containing the startup method, e.g., `org.acme.app.Main` | The `/org.acme.app.Main` part of `--module`, or the main class recorded in the modular JAR |
| **Module path** | Location containing modular JARs/modules so tools can find and resolve dependencies | `--module-path mlib` |
| **Runtime image** | Java runtime created by `jlink` to run the required set of modules | Usually created automatically by `jpackage` via `jlink`, or passed with `--runtime-image` |
| **Application image** | Bundle containing the launcher, application, and runtime | `--type app-image` |
| **Native installer** | OS-specific installer package such as `exe`, `msi`, `deb`, `rpm`, `pkg`, `dmg` | A `--type` value other than `app-image` |

**An app image is not an installer.** Creating `--type app-image` lets you test running the bundle before building an installer package. This command does not automatically produce a `.msi` or `.dmg` file.

**Do not confuse `--type app-image` with `--app-image`.** `--type app-image` requests **creating** a new app image; `--app-image <path>` is an input of an **already existing app image** when building a distribution package in a subsequent `jpackage` run. This lesson mainly uses the creation form.

## 3. Exact syntax for choosing the module and startup class

According to current `jpackage` documentation, the most important parts are:

~~~text
--module-path <module-path>
--module <module-name>[/<fully-qualified-main-class>]
~~~

Where:

- `--module-path`, short form `-p`: path to a directory containing modules or to a modular JAR. This is **where to search**, **not the main module name**.
- `--module`, short form `-m`: takes the **main module name** and optionally the **fully qualified startup class name** after the `/` character.
- A module name such as `org.acme.app` is taken from `module-info.java`, **not from the JAR filename** and not from the project directory name.
- A main class such as `org.acme.app.Main` is a **fully qualified class name** (including its package), **not** just `Main` when the class belongs to a package.

Complete sample command:

~~~bash
jpackage --type app-image --name ModularDemo --dest out --module-path mlib --module org.acme.app/org.acme.app.Main
~~~

This command tells `jpackage`:

1. Create an **app image**, not an installer.
2. Name the application/launcher `ModularDemo`.
3. Write the output to the `out` directory.
4. Search for modules in the `mlib` directory.
5. Use `org.acme.app` as the **main module**.
6. Invoke `org.acme.app.Main` as the **main class** when the launcher runs.

This command can be used on Linux/macOS and Windows in the respective terminal if the input directory has been created and the JDK includes `jpackage`.

### Comparison with the `java` command

Before running `jpackage`, you should verify the exact same entry point with:

~~~bash
java --module-path mlib --module org.acme.app/org.acme.app.Main
~~~

The `--module-path`/`--module` pair selects the main module and main class the exact same way. If the `java` command does not even run yet, fix the module graph/entry point **before** attempting to package.

## 4. Do not misuse `--main-class` from non-modular mode

The two `jpackage` modes select the entry point differently:

| Application | Correct syntax | What to avoid |
| --- | --- | --- |
| **Modular** (named module on module path) | `--module-path mlib --module org.acme.app/org.acme.app.Main` | Do not use `--main-class org.acme.app.Main` instead of `/Main`. |
| **Modular, JAR already has recorded main class** | `--module-path mlib --module org.acme.app` | Omit `/Main` only when the module actually declares its entry point. |
| **Non-modular** (classpath JAR) | `--input input --main-jar app.jar --main-class org.acme.app.Main` | Do not mix `--main-jar` with `--module`. |

`jpackage` documentation specifies that **`--main-class` is only valid when `--main-jar` is present**. `--main-jar` and `--module` are **mutually exclusive options**.

Here is an **intentionally invalid snippet for a modular application**:

~~~bash
jpackage --type app-image --name ModularDemo --module-path mlib --module org.acme.app --main-class org.acme.app.Main
~~~

Replace it with:

~~~bash
jpackage --type app-image --name ModularDemo --module-path mlib --module org.acme.app/org.acme.app.Main
~~~

Or embed the main class in the **modular JAR**, and then specify `--module org.acme.app` as shown later.

**Important note:** `--module-path` for a named-module application differs from `--input` for classpath JAR packaging. For a **purely modular** example, put the modular JARs in `mlib` and supply `--module-path mlib`; there is no need to add `--input` just to specify the entry point.

## 5. Requirements for a class to serve as an entry point

In the Java 17 examples in this lesson, the main class uses the classic, stable form:

~~~java
package org.acme.app;

public class Main {
    public static void main(String[] args) {
        System.out.println("Application started");
    }
}
~~~

This is a **valid `Main.java` file when placed in the appropriate package**, though to run as a named module it still requires `module-info.java` and compilation/module path steps.

Things to check:

- The fully qualified class name is **`org.acme.app.Main`**, not just `Main`.
- `main` is declared as `public static void main(String[] args)`, which is a valid entry point for Java 17.
- The main class must **belong to the main module** pointed to by `--module`.
- For a simple example, the package containing `Main` **does not need `exports`** just for the Java launcher to invoke `main`. Exporting is an inter-module API mechanism, not a prerequisite for selecting an entry point.
- If the main module needs to use APIs from another module, `module-info.java` must have the corresponding `requires`; the library module must `exports` the API package to be accessed.
- Use the module name from `module-info.java` or JAR metadata, **do not guess from the JAR filename**: a file might be named `desktop-1.0.jar` while its module is `org.acme.app`.

Do not use newer preview entry point forms or higher-version features to explain a `--release 17` build process. The `public static void main(String[] args)` method is clear enough and runs reliably.

## 6. End-to-end example: two modules, one main class

This example uses **two named modules** to clearly illustrate how a **main module** differs from a **library module**. Compilation, modular JARs, `java --module`, and `jpackage --type app-image` commands were verified on OpenJDK 21 with `--release 17`.

### 6.1. Source directory structure

Create files with the structure:

~~~text
project/
└── src/
    ├── org.acme.message/
    │   ├── module-info.java
    │   └── org/
    │       └── acme/
    │           └── message/
    │               └── Texts.java
    └── org.acme.app/
        ├── module-info.java
        └── org/
            └── acme/
                └── app/
                    └── Main.java
~~~

Note that the block above is a **directory tree**, not code to compile. There are two `module-info.java` files because there are two modules. Each module directory carries the exact declared module name for use with `--module-source-path src`.

### 6.2. Library module: `org.acme.message`

File **`src/org.acme.message/module-info.java`**:

~~~java
module org.acme.message {
    exports org.acme.message;
}
~~~

File **`src/org.acme.message/org/acme/message/Texts.java`**:

~~~java
package org.acme.message;

public final class Texts {
    private Texts() {
    }

    public static String greeting() {
        return "Hello from modules";
    }
}
~~~

Why `exports org.acme.message`? Because the application module needs to call `Texts.greeting()` from **another module**. Without exporting this package, code in the application module cannot publicly access the `Texts` class under module access rules.

### 6.3. Application module: `org.acme.app`

File **`src/org.acme.app/module-info.java`**:

~~~java
module org.acme.app {
    requires org.acme.message;
}
~~~

File **`src/org.acme.app/org/acme/app/Main.java`**:

~~~java
package org.acme.app;

import org.acme.message.Texts;

public class Main {
    public static void main(String[] args) {
        System.out.println(Texts.greeting());
        System.out.println("args=" + args.length);
    }
}
~~~

There is **one main module**, `org.acme.app`, yet **two modules participate at runtime**: `org.acme.app` and `org.acme.message`. That is normal: `--module` selects the **startup module**, not that the runtime contains only a single module.

`module org.acme.app { requires org.acme.message; }` creates a dependency relationship between the modules; the `jlink` tool will have to resolve the dependency module too when packaging.

### 6.4. Compile both modules

From the `project` directory, run:

~~~bash
javac --release 17 --module-source-path src -d mods -m org.acme.message,org.acme.app
~~~

Explanation:

- `--release 17`: target Java 17 API/language level.
- `--module-source-path src`: sources are organized by module-named directories under `src`.
- `-d mods`: output classes/module descriptors into the `mods` directory.
- `-m org.acme.message,org.acme.app`: tell the compiler to compile both modules.
- The comma separates **module names** in the javac argument; it is not a filesystem path separator.

After compilation, the typical output is:

~~~text
mods/
├── org.acme.message/
│   ├── module-info.class
│   └── org/acme/message/Texts.class
└── org.acme.app/
    ├── module-info.class
    └── org/acme/app/Main.class
~~~

These are **compiled modules in directory form (exploded modules)**. To package for distribution, this lesson creates **modular JARs** and places them in the `mlib` directory.

### 6.5. Create modular JARs

Create the `mlib` directory first (using a file manager or OS-appropriate command). Then:

~~~bash
jar --create --file mlib/org.acme.message.jar -C mods/org.acme.message .
jar --create --file mlib/org.acme.app.jar -C mods/org.acme.app .
~~~

Both JARs contain `module-info.class`, so they remain **explicit named modules**. The two trailing `.` in the commands denote the contents of the directory to archive after the tool changes to the directory specified by `-C`.

**Why not record the main class at this step?** To illustrate the case where `jpackage` must be specified **explicitly** with `--module org.acme.app/org.acme.app.Main`. We will see the variant that records the main class inside the JAR in section 8.

**The `jar` command does not automatically create the `mlib` directory if the parent directory does not exist.** This is an explicit preparation step to avoid confusing it with a module name error.

### 6.6. Test run before packaging

~~~bash
java --module-path mlib --module org.acme.app/org.acme.app.Main
~~~

**Exact stdout:**

~~~text
Hello from modules
args=0
~~~

You can test passing two arguments:

~~~bash
java --module-path mlib --module org.acme.app/org.acme.app.Main first second
~~~

**Exact stdout:**

~~~text
Hello from modules
args=2
~~~

The `args.length` value comes from the Java launcher passing arguments after `--module`, so this is a meaningful way to test the entry point without using `jpackage`-specific options.

If `java --module-path ... --module ...` already reports a missing module, missing dependency, or main class not found, **do not jump straight to jpackage**: fix the module/JAR structure first.

### 6.7. Create the application image with `jpackage`

Once the JARs are in `mlib`:

~~~bash
jpackage --type app-image --name ModularDemo --dest out --module-path mlib --module org.acme.app/org.acme.app.Main
~~~

The key flags for the task:

- `--module-path mlib`: module path containing **both the app module and dependency module**.
- `--module org.acme.app/org.acme.app.Main`: select **one main module and one main class**.
- `--type app-image`: create an app image, not an installer.
- `--name ModularDemo`: app/launcher name.
- `--dest out`: output directory.

During app image creation, `jpackage` usually uses **`jlink`** to build a suitable runtime when you **do not** provide `--runtime-image`. The runtime includes the main module and resolved dependencies, rather than manually copying the entire JDK directory.

Upon success, the tool produces an app image structured for the **OS on which it was built**.

### 6.8. Test running the app image launcher

With the example setting `--name ModularDemo --dest out`, typical launchers are:

**Linux:**

~~~bash
./out/ModularDemo/bin/ModularDemo
~~~

**Windows PowerShell** (if the image is created on Windows):

~~~powershell
.\out\ModularDemo\ModularDemo.exe
~~~

**macOS** (if the image is created on macOS):

~~~bash
./out/ModularDemo.app/Contents/MacOS/ModularDemo
~~~

**Expected stdout of the same program when running the launcher in a console environment that displays stdout:**

~~~text
Hello from modules
args=0
~~~

On Windows, the default launcher may not attach to a console like a console application. When you want to test a program printing to a terminal, **add `--win-console` to the `jpackage` command run on Windows**. That option is **Windows-only**; do not add it to Linux/macOS commands.

Actual paths may vary slightly by platform/version/image customization conventions; **inspect the output directory** if the launcher is not in the expected spot. Most importantly, run the **launcher inside the app image**, rather than merely repeating `java --module` using the pre-installed JDK.

### 6.9. Verification table for the example

| Step | Expected result |
| --- | --- |
| `javac --release 17 ...` | No compile errors; two module directories appear under `mods`. |
| `jar --create ...` | Two modular JARs containing `module-info.class` in `mlib`. |
| `java --module-path mlib --module org.acme.app/org.acme.app.Main` | `Hello from modules` and `args=0`. |
| `jpackage --type app-image ...` | Image `ModularDemo` for the build OS is created. |
| Launcher in the app image | Same application logic/output if console displays stdout. |
| `java ... first second` | `args=2`, confirming the main class receives arguments. |

This is a **self-contained project with no third-party dependencies**, making it suitable as a foundational example for modules and entry points. For real applications using JavaFX or other libraries, the module path and runtime dependencies will need corresponding configuration.

## 7. Checking the module name and module descriptor before selecting

You should not guess the main module from the JAR filename. The `jar` tool can inspect the descriptor of a modular JAR:

~~~bash
jar --describe-module --file mlib/org.acme.app.jar
~~~

Example of the **meaningful content** you will see (order and line placement may vary):

~~~text
org.acme.app
requires java.base mandated
requires org.acme.message
~~~

What matters is confirming **`org.acme.app`** is the true module name and that it has a `requires org.acme.message` relationship. Lines may include the JAR path or additional metadata; do not treat the block above as mandatory verbatim stdout across every JDK.

Similarly:

~~~bash
jar --describe-module --file mlib/org.acme.message.jar
~~~

The library module will show `exports org.acme.message`, which does not mean it is the **startup module**. The path to the library JAR still belongs on the **module path**, while `--module` must select `org.acme.app`.

### The module path can have multiple locations

If a project splits modules across multiple directories:

- Linux/macOS uses **`:`** in a multi-path `--module-path`.
- Windows uses **`;`**.
- Or pass **`--module-path` multiple times** per `jpackage` documentation.

Example of a simple path list in a Linux/macOS command:

~~~bash
jpackage --type app-image --name ModularDemo --module-path mlib:thirdparty --module org.acme.app/org.acme.app.Main
~~~

This snippet works only on systems using `:` as the path separator and assumes the `thirdparty` directory exists. On Windows, replace with `mlib;thirdparty`, remembering to **enclose it in quotes in PowerShell** so `;` is not interpreted as a command separator.

**Simpler for this lesson:** put all modular JARs into `mlib` as in the end-to-end example, so you do not have to handle path separator differences.

## 8. When can `/main-class` be omitted?

Current `jpackage` documentation allows:

~~~bash
jpackage --type app-image --name ModularDemo --module-path mlib --module org.acme.app
~~~

**Use this only when the main module already stores main class information** in the modular JAR's descriptor (or the module has a main class validly defined via the corresponding mechanism). If the main class **has not been specified**, write `/org.acme.app.Main` explicitly.

### How to record the main class into a modern modular JAR

After compiling classes and `module-info.class`, you can recreate the application JAR using `jar --main-class`:

~~~bash
jar --create --file mlib/org.acme.app.jar --main-class org.acme.app.Main -C mods/org.acme.app .
~~~

`jar --main-class` when creating a **modular JAR** stores the entry-point information so module tools know the startup class. At that point, inspect:

~~~bash
jar --describe-module --file mlib/org.acme.app.jar
~~~

In the module description, you will see meaningful information such as:

~~~text
main-class org.acme.app.Main
~~~

This is an **excerpt of the key line**, not the full output of `jar --describe-module`.

Run without the `/main-class` part:

~~~bash
java --module-path mlib --module org.acme.app
~~~

**Exact stdout:**

~~~text
Hello from modules
args=0
~~~

Similarly, you can use:

~~~bash
jpackage --type app-image --name ModularDemoWithEntry --dest out2 --module-path mlib --module org.acme.app
~~~

Both of the following approaches are valid when the module has an entry point:

- `--module org.acme.app/org.acme.app.Main`: **explicitly specify** the main class in the `jpackage` command.
- `--module org.acme.app`: let the tool pick up the **main class recorded in the module**.

**You do not need to specify the main class in both places** for the lesson to work. However, specifying `/org.acme.app.Main` explicitly often helps reviewers clearly see the entry point and makes troubleshooting easier when a project has multiple classes with a `main` method.

### What if one module has multiple `main` classes?

Suppose the same module has `org.acme.app.Main` and `org.acme.app.AdminTool`, both containing `public static void main(String[] args)`. `jpackage` does not guess the "right class" from the number of classes:

~~~bash
jpackage --type app-image --name AdminTool --module-path mlib --module org.acme.app/org.acme.app.AdminTool
~~~

This command tells the launcher to use `AdminTool`, **not `Main`**. Even if a main class is already saved in the modular JAR, specifying `/AdminTool` explicitly selects that class for the launcher. Make sure the class exists, belongs to the right module, and has a valid startup method.

## 9. Wrong selection: what errors occur and where to fix them?

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `Module org.acme.app not found` | `--module-path` does not contain that module, points to the wrong directory, or the JAR is not built | Check `mlib` and `jar --describe-module --file ...`; try `java --module-path mlib --module ...`. |
| `Could not find or load main class` | Part after `/` has wrong package/class or the class was not packaged | Check JAR contents and the actual `package` name. |
| Main class not specified | Used `--module org.acme.app` but the modular JAR did not declare a main class | Add `/org.acme.app.Main` or build the JAR with `jar --main-class`. |
| `Module org.acme.message not found` | Main module `requires` the dependency, but module path is missing the library module | Put the dependency modular JAR on the module path. |
| Cannot access `Texts` from the app module | Missing `requires` or `exports`, not a `jpackage` bug | Fix `module-info.java` and recompile. |
| Using `--main-class` with `--module` | Two different entry-point selection mechanisms | For modular apps, use `--module module/mainClass`. |
| Using both `--main-jar` and `--module` together | Mutually exclusive packaging modes | Choose clearly between modular and non-modular. |
| Module path contains `.java` sources | `jpackage` requires compiled modules/valid JARs | Compile and create modular JARs first. |
| Module name and JAR filename differ | Guessed the module from the filename | Read `module-info.java` or run `jar --describe-module`. |
| Main's package is not `exports`ed | Usually **not the reason the launcher fails to find main** | Exports are for inter-module APIs; check the actual main class and descriptor. |
| Runtime missing module used via reflection/services | Module is not in `jlink`'s dependency graph | Check module/service dependencies, add `--add-modules` when justified. |
| Launcher file runs on Linux but does not open on Windows | App image structure/format is **OS-dependent** | Build/test the app image separately on Windows. |
| On Windows, running launcher shows no stdout | Default launcher is GUI, without an attached console | Build the image on Windows with `--win-console` if a console app is needed. |
| `jpackage` does not exist | Using a custom JRE instead of a suitable JDK | Use a JDK with `jpackage`, check `jpackage --version`. |

An effective debugging rule: **verify the module graph and `java --module` command first**, then inspect `jpackage` and the app image launcher. Avoid tweaking multiple flags at random simultaneously.

## 10. `jpackage`, `jlink`, and the packaged set of modules

For a modular application, when `--runtime-image` is **not** specified, `jpackage` typically invokes `jlink` to create a runtime tailored to the module graph. The main module specified by `--module` will be one of the modules linked into the runtime; modules referenced via `requires` will be resolved along the module graph.

The lesson's example has:

~~~text
org.acme.app
    └── requires org.acme.message
            └── requires java.base (implicit)
~~~

Therefore the **main module** is `org.acme.app`, yet it needs both `org.acme.message` and `java.base` to run.

### When you need to add modules not inferred directly

`jpackage` supports `--add-modules module1,module2` to pass an additional module list to the runtime creation step:

~~~bash
jpackage --type app-image --name ModularDemo --dest out --module-path mlib --module org.acme.app/org.acme.app.Main --add-modules java.logging
~~~

This is a syntax example; for the `ModularDemo` example above, adding `java.logging` is **not needed**. Only add modules when the application's actual dependencies require them (such as services, reflection, or dynamic module loading) and verify with tests.

**Do not treat `--add-modules` as a fix for a wrong main class.** It determines extra modules in the runtime, and does not change `org.acme.app.Main` into another class.

### Building a runtime manually with `jlink`

In cases requiring a separately controlled runtime, you can run `jlink` first and then provide `--runtime-image` to `jpackage`. That mechanism is **distinct** from selecting the main class and is unnecessary for the basic end-to-end example. Start by letting `jpackage` generate the runtime, and only optimize when a specific requirement calls for it.

**OS note:** application images and native installers are packaged for the **OS on which the tool runs**. Do not treat a Linux image as a Windows application; build on each target OS with the matching JDK/toolchain.

## 11. An app image is not an installer file

When using `--type app-image`, the result is meant for **testing the bundled launcher and runtime**, not yet a native installer package. This is useful because:

- You can test the application using the **bundle's launcher**, without relying on a JDK installed on a developer's machine.
- You can inspect resources, dependencies, JVM options, and application layout after packaging.
- You can verify runtime behavior on each OS before building an installer.
- When image customization is needed, Oracle documentation allows modifying the image and then running `jpackage` again with `--app-image` to produce an installer.

Remember, however:

- Linux creates Linux-specific launcher/ELF structures; Windows creates `.exe`; macOS creates `.app`.
- `jpackage` **does not support cross-platform packaging** from one OS to another.
- The runtime inside the app image is generated by the JDK used for building; `--release 17` only constrains APIs/bytecode at compile time and **does not turn the bundled runtime into Java 17**.
- For actual distribution, test on the target OS/architecture, audit licenses and dependencies, and perform signing/notarization/installer steps per current policy. Those are distribution steps after selecting the right main module/class.

## 12. QA checklist for projects

| Check | Command or evidence | Purpose |
| --- | --- | --- |
| JDK and `jpackage` tool available? | `java --version`, `javac --version`, `jpackage --version` | Avoid using a JRE lacking build tools. |
| Right source module? | `module-info.java` declares `org.acme.app` | Do not guess from JAR filenames. |
| Main class has valid method? | `public static void main(String[] args)` | Entry point compatible with Java 17. |
| Valid module graph? | `requires org.acme.message` and `exports org.acme.message` | App can use library APIs. |
| Compilation succeeds? | `javac --release 17 --module-source-path src ...` | Produces valid module descriptors and class files. |
| Modular JAR contains module descriptor? | `jar --describe-module --file ...` | Distinguishes named modules from plain JARs. |
| Modular Java command runs? | `java --module-path mlib --module org.acme.app/org.acme.app.Main` | Verifies module path + entry point before packaging. |
| Correct main module/class chosen? | `--module org.acme.app/org.acme.app.Main` | Avoids picking the library module or wrong package. |
| Correct output type created? | `--type app-image` | Avoids unexpectedly creating the default installer. |
| Image launcher runs? | Run the launcher in `out` on target OS | Verifies the generated bundle itself. |
| Missing runtime dependency? | Exercise main features, watch module/service loading | Do not only test `main` printing Hello. |
| Windows console? | `--win-console` when terminal output is needed | Avoid thinking the launcher failed because stdout is hidden. |
| Cross-OS? | Build/test separately on Windows/Linux/macOS | App image is native per OS. |
| Release safety? | Verify version/runtime, provenance, necessary binary signing | Do not distribute unverified images. |

**Important:** `jpackage` exiting with code 0 only proves that image creation succeeded at the tool level. Good QA must still **run the launcher from the image** and verify application logic.

## 13. Practice exercises and answers

### Exercise 1 — Choose the right module/class

A project has:

~~~java
module org.acme.app {
    requires org.acme.message;
}
~~~

and class `package org.acme.app; public class Main` containing a `main` method. Write the flag to select the entry point.

**Answer:** `--module org.acme.app/org.acme.app.Main`.

### Exercise 2 — What is wrong here?

~~~bash
jpackage --type app-image --module-path mlib --module org.acme.app --main-class org.acme.app.Main
~~~

**Answer:** `--main-class` must not be used in place of the class part of `--module` in modular mode. Write `--module org.acme.app/org.acme.app.Main`.

### Exercise 3 — Why is the main module not the library module?

`org.acme.message` contains the `Texts` class returning a string, but **has no `main`**. `org.acme.app` contains `Main` and `requires org.acme.message`. Why not select `--module org.acme.message`?

**Answer:** the library module does not declare the intended entry point; the application module is the one containing `Main.main(String[])`. `--module` selects the **startup module**, while `--module-path` lets both the app and dependencies resolve.

### Exercise 4 — Omitting `/main-class`

If the application JAR is recreated using:

~~~bash
jar --create --file mlib/org.acme.app.jar --main-class org.acme.app.Main -C mods/org.acme.app .
~~~

write the run command and packaging command without `/main-class`.

**Answer:**

~~~bash
java --module-path mlib --module org.acme.app
jpackage --type app-image --name ModularDemoWithEntry --module-path mlib --module org.acme.app
~~~

### Exercise 5 — Two classes with `main`

A module contains `org.acme.app.Main` and `org.acme.app.AdminTool`. To create a launcher for the admin tool, choose:

~~~text
--module org.acme.app/org.acme.app.AdminTool
~~~

Do not use the short name `AdminTool` when the class belongs to package `org.acme.app`.

### Exercise 6 — Windows shows no stdout

You create an image successfully on Windows and run `ModularDemo.exe`, but the terminal shows no output. Possible reason and fix?

**Answer:** the default launcher may not be a console launcher. Use `--win-console` **when building the image on Windows** if the app needs console output. Also check the exit code/logs rather than only watching the terminal window.

### Exercise 7 — Missing dependency module

`java --module-path mlib --module org.acme.app/org.acme.app.Main` reports that `org.acme.message` cannot be found.

**Answer:** ensure `mlib/org.acme.message.jar` is built from the compiled module and resides on the module path, then inspect `module-info.java` via `jar --describe-module`. Do not try to fix this by changing the main module to the library module.

### Exercise 8 — Runtime built with JDK 25, bytecode target 17

`javac --release 17` produces Java 17-compatible classes, yet when `jpackage` runs with JDK 25 the runtime in the app image is typically built from JDK 25. **Do not** interpret `--release 17` as forcing the app image to contain JDK 17. To control the runtime version, choose the **build JDK** or supply a runtime image following an approved process.

## 14. Current technical sources

1. [Oracle Java SE 25 — `jpackage` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): syntax for `--module module-name[/main-class]`, `--module-path`, `--type app-image`, and the rule that `--main-class` is only used with `--main-jar`.
2. [Oracle Java SE 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): selecting main module/class in modular apps, default package format, creating runtimes with `jlink`.
3. [Oracle Java SE 25 — Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/25/jpackage/image-and-runtime-modifications.html): creating an app image, testing/customizing, and then packaging an installer.
4. [Oracle Java SE 25 — `java` launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `java --module-path ... --module module[/mainclass]`.
5. [Oracle Java SE 25 — `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--module`/`-m`, `--release`, compiling named modules.
6. [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): `jpackage` becoming an official tool in Java 16, after two incubations in Java 14/15.
7. [Oracle JDK 16 Release Notes](https://www.oracle.com/java/technologies/javase/16-relnote-issues.html): replacing the `jdk.incubator.jpackage` module with the production `jdk.jpackage` tool, avoiding outdated documentation.
8. [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html): app image layout on Linux/macOS/Windows and the requirement to build on each target OS.

**Remember:** for modular applications, **`--module-path` specifies where to find the modules**, while **`--module moduleName[/fully.qualified.Main]` selects the startup module and `main` class**. If the modular JAR already records the main class, `/mainClass` can be omitted; if not, specify it explicitly. Use `--type app-image` to create a bundle with launcher/runtime, verify with `java --module` first, and run the launcher inside the app image afterward. This is the official `jpackage` usage applicable today, without using the old incubating mechanism.