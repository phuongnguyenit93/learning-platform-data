# Creating, Describing, Listing, and Extracting JMODs with the jmod Tool

**jmod** is a command-line tool included with the JDK for creating and inspecting JMOD archives. A JMOD packages the contents of a Java module into distinct sections: classes, configuration files, native libraries, native commands, headers, legal notices, and man pages.

Four main operations covered in this lesson:

- **create:** creates a `.jmod` file from module contents and accompanying resource directories.
- **describe:** reads the module descriptor and displays module information.
- **list:** lists the names of entries present in the archive.
- **extract:** extracts entries into a directory for inspection or processing.

JMOD is especially useful when preparing modules for **jlink** to create custom runtime images. It is not a replacement format for modular JARs used directly on the runtime module path.

## 1. What is JMOD and When Is It Used?

A modular JAR primarily packages Java classes and resources. A JMOD can include additional components needed when linking a runtime image, such as:

| Area in JMOD | Contents | Corresponding Creation Option |
|---|---|---|
| classes/ | module-info.class, Java classes, and resources | --class-path |
| bin/ | Native commands accompanying the module | --cmds |
| conf/ | Configuration files | --config |
| include/ | Header files, typically for native integration | --header-files |
| legal/ | Licenses and legal notices | --legal-notices |
| lib/ | Native libraries | --libs |
| man/ | Man pages | --man-pages |

These directories are sections inside the archive, not Java packages.

JMOD is suitable when:

- Packaging a module to feed into a linking workflow with jlink.
- A module needs to be accompanied by native libraries, commands, or configuration.
- You need to inspect the exact module descriptor and packaged files.
- You need to extract an archive to inspect its contents or feed a build workflow.

**Distinguishing JMOD and modular JAR:**

- A modular JAR can be placed on the runtime module path to run a Java application.
- JMOD is a format serving JDK tools, especially jlink. The `java --module-path` command does not load `.jmod` files directly.
- If you need to distribute a library for direct use by another application, a modular JAR is usually the right format. If you need to provide modules for creating a runtime image, JMOD can be an appropriate choice.

Do not rename a JAR file's extension to `.jmod` to simulate a JMOD. Use the proper `jmod create` tool.

## 2. Checking Version and Syntax of jmod

`jmod` resides in the JDK's `bin` directory. You need a JDK that includes this tool, not just a JRE installation.

Check the version:

~~~bash
jmod --version
~~~

View the modes and options supported by your JDK:

~~~bash
jmod --help
~~~

Modes relevant to this lesson:

~~~text
jmod create [OPTIONS] <jmod-file>
jmod describe <jmod-file>
jmod list <jmod-file>
jmod extract [--dir <directory>] <jmod-file>
~~~

You can view additional help:

~~~bash
jmod --help-extra
~~~

Some options may differ across JDK releases. When building on CI or another machine, check `jmod --help` for the exact JDK being run.

## 3. Creating a JMOD with jmod create

### Preparing the Module

`jmod create` takes class contents from a directory or application JAR via `--class-path`. For a named module, the input must include the compiled module descriptor `module-info.class`.

Example source structure:

~~~text
src/
└── com.acme.greeting/
    ├── module-info.java
    └── com/
        └── acme/
            └── greeting/
                └── Main.java
~~~

**Module descriptor — src/com.acme.greeting/module-info.java:**

~~~java
module com.acme.greeting {
    exports com.acme.greeting;
}
~~~

**Application runner class — src/com.acme.greeting/com/acme/greeting/Main.java:**

~~~java
package com.acme.greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from JMOD");
    }
}
~~~

Compile the module:

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force out, jmods | Out-Null
javac --module-source-path src -d out -m com.acme.greeting
~~~

**Bash:**

~~~bash
mkdir -p out jmods
javac --module-source-path src -d out -m com.acme.greeting
~~~

After compilation, the `out/com.acme.greeting` directory contains `module-info.class` and the module's classes. This is the input for the `--class-path` option.

### Basic Creation Syntax

~~~bash
jmod create --class-path <module-output-directory> <module-name>.jmod
~~~

Example:

~~~bash
jmod create --class-path out/com.acme.greeting jmods/com.acme.greeting.jmod
~~~

The command creates the `jmods/com.acme.greeting.jmod` archive from the compiled contents. The output path is the location of the JMOD file; its parent directory must exist before running the command.

### Commonly Used Options

| Option | Effect |
|---|---|
| --class-path <path> | Places module classes and resources into the `classes/` section; accepts an application JAR or directory containing classes |
| --cmds <path> | Places native commands into `bin/` |
| --config <path> | Places configuration files into `conf/` |
| --header-files <path> | Places header files into `include/` |
| --legal-notices <path> | Places licenses/legal notices into `legal/` |
| --libs <path> | Places native libraries into `lib/` |
| --man-pages <path> | Places man pages into `man/` |
| --module-version <version> | Records the module version |
| --main-class <class-name> | Records the module's main class |
| --target-platform <platform> | Records target platform information |
| --compress zip-0 to zip-9 | Selects compression level; default is zip-6 |
| --date <date-time> | Sets timestamps for entries in ISO-8601 format |

Example creating an archive with metadata on a single command line:

~~~bash
jmod create --class-path out/com.acme.greeting --module-version 1.0.0 --main-class com.acme.greeting.Main --compress zip-6 --date 2026-01-01T00:00:00Z jmods/com.acme.greeting.jmod
~~~

PowerShell can also run the single-line command above as is. If you want to break it across multiple lines in PowerShell, use a backtick at the end of each line; Bash uses a backslash:

**PowerShell:**

~~~powershell
jmod create `
  --class-path out/com.acme.greeting `
  --module-version 1.0.0 `
  --main-class com.acme.greeting.Main `
  --compress zip-6 `
  --date 2026-01-01T00:00:00Z `
  jmods/com.acme.greeting.jmod
~~~

**Bash:**

~~~bash
jmod create \
  --class-path out/com.acme.greeting \
  --module-version 1.0.0 \
  --main-class com.acme.greeting.Main \
  --compress zip-6 \
  --date 2026-01-01T00:00:00Z \
  jmods/com.acme.greeting.jmod
~~~

`--date` helps control entry timestamps, which is useful in build workflows requiring more consistent outputs. For reproducible builds, you still need to keep input contents, the JDK, and archive creation options consistent.

If the module includes native libraries or native commands, select the proper contents for the target platform. Do not package a Windows binary and expect it to run on Linux. `--target-platform` records platform metadata; it does not compile or convert native binaries for another platform.

## 4. Describing a Module with jmod describe

After creating a JMOD, run:

~~~bash
jmod describe jmods/com.acme.greeting.jmod
~~~

For the example with module version and main class set, the output looks like:

~~~text
com.acme.greeting@1.0.0
exports com.acme.greeting
requires java.base mandated
main-class com.acme.greeting.Main
~~~

Meaning:

- `com.acme.greeting@1.0.0`: module name and version.
- `exports com.acme.greeting`: package exported according to the module descriptor.
- `requires java.base mandated`: the module depends on `java.base`; this is the default dependency for standard Java modules.
- `main-class ...`: the main class recorded in the JMOD metadata.

If the archive was created with `--target-platform`, the description can also display the corresponding platform.

`jmod describe` is useful when you need to confirm the module name, version, exports, requires, main class, or target platform. This command describes the module descriptor and metadata; it does not list all filenames in the archive.

If `jmod describe` reports a module descriptor error, check the input to `jmod create`: whether the classes directory contains the right `module-info.class`, whether the descriptor is valid, and whether it is the intended module to package.

## 5. Listing Archive Contents with jmod list

Use:

~~~bash
jmod list jmods/com.acme.greeting.jmod
~~~

For the minimal example, output:

~~~text
classes/module-info.class
classes/com/acme/greeting/Main.class
~~~

Entry names are prefixed by section:

- `classes/` contains the module descriptor, classes, and resources.
- `bin/`, `conf/`, `include/`, `legal/`, `lib/`, and `man/` contain the respective components if they were added when creating the JMOD.

For example, if you create a JMOD with `--libs native/` and `--config config/`, `jmod list` will show entries under `lib/` and `conf/`.

`jmod list` only prints entry names. It does not display the contents inside individual files and does not write files to disk. To inspect contents, use `jmod extract`.

## 6. Extracting an Archive with jmod extract

Syntax:

~~~bash
jmod extract --dir <output-directory> <jmod-file>
~~~

Example:

~~~bash
jmod extract --dir extracted jmods/com.acme.greeting.jmod
~~~

After running, the `extracted` directory has the structure:

~~~text
extracted/
└── classes/
    ├── module-info.class
    └── com/
        └── acme/
            └── greeting/
                └── Main.class
~~~

If the archive has native libraries, config, or legal notices, the corresponding sections are also created in the target directory:

~~~text
extracted/
├── bin/
├── classes/
├── conf/
├── include/
├── legal/
├── lib/
└── man/
~~~

Only sections that have entries appear.

After extraction, you can inspect files, compare them against inputs, or feed the extracted files into another processing step. `jmod extract` unpacks the archive contents; it does not install the module, does not automatically add the module to a runtime image, and does not alter the module descriptor.

You should specify `--dir` explicitly to know exactly where files are written. If the destination directory already has contents, check beforehand to avoid mixing old and new files.

## 7. Complete Example: create → describe → list → extract → jlink

Execute in order from a project directory with the `src/com.acme.greeting` structure from section 3.

**Step 1 — compile the module:**

~~~bash
javac --module-source-path src -d out -m com.acme.greeting
~~~

**Step 2 — create the JMOD directory and create the archive:**

~~~bash
jmod create --class-path out/com.acme.greeting --module-version 1.0.0 --main-class com.acme.greeting.Main jmods/com.acme.greeting.jmod
~~~

**Step 3 — view module information:**

~~~bash
jmod describe jmods/com.acme.greeting.jmod
~~~

**Step 4 — view the entry list:**

~~~bash
jmod list jmods/com.acme.greeting.jmod
~~~

**Step 5 — extract to inspect:**

~~~bash
jmod extract --dir extracted jmods/com.acme.greeting.jmod
~~~

**Step 6 — link the JMOD into a runtime image:**

~~~bash
jlink --module-path jmods --add-modules com.acme.greeting --output image
~~~

**Step 7 — run the application from the created image:**

PowerShell:

~~~powershell
& ./image/bin/java.exe -m com.acme.greeting/com.acme.greeting.Main
~~~

Bash:

~~~bash
./image/bin/java -m com.acme.greeting/com.acme.greeting.Main
~~~

Output:

~~~text
Hello from JMOD
~~~

This example has been verified on OpenJDK 24: compilation succeeds, the JMOD is created, module info can be read, entries can be listed and extracted, then `jlink` creates the runtime image and the application runs successfully from the image.

## 8. Why Not Run a JMOD Directly with java?

Do not run it like this:

~~~bash
java --module-path jmods --add-modules com.acme.greeting -m com.acme.greeting/com.acme.greeting.Main
~~~

The `jmods` directory contains `.jmod` files, not modular JARs or exploded modules meant for the runtime module path. On OpenJDK 24, this attempt reports:

~~~text
Error occurred during initialization of boot layer
java.lang.module.FindException: Module com.acme.greeting not found
~~~

Correct usage:

- Use `jmod` to create, describe, list, and extract archives.
- Use `jlink` to link JMODs along with dependent modules into a runtime image.
- Run the application using the Java launcher inside the runtime image.
- If you need to run a module directly with `java --module-path`, use a modular JAR or an exploded module directory.

This point is particularly important when designing a build pipeline: being able to create a JMOD does not mean the application can be launched directly from the JMOD directory.

## 9. Common Errors and How to Fix Them

**jmod command not found**

Verify that you are using a JDK and that the JDK's `bin` directory is in `PATH`. You can invoke it by full path to `jmod.exe` on Windows or `jmod` on Unix-like systems.

**Creating JMOD reports module descriptor error**

Ensure the module is compiled and the `--class-path` directory contains a valid `module-info.class`. Do not pass the `src/` source directory instead of the compiled output directory.

**Wrong directory passed to --class-path**

The value must point to the directory directly containing `module-info.class` and the package tree, or an appropriate application JAR. If it points to the parent `out/` directory, the tool may fail to find the descriptor at the expected location.

**Confusing --class-path with runtime classpath**

Here `--class-path` is the input for packaging the `classes/` section of the JMOD. It does not make the JMOD a file that can be run directly with `java -cp` or `java --module-path`.

**jmod describe does not show the file you are looking for**

This command describes the module descriptor. Use `jmod list` to see entry names, then `jmod extract` to retrieve contents.

**Extracted archive is missing resources**

Check whether resources were copied into the module's output directory before running `jmod create`. `javac` compiles Java sources but does not automatically copy arbitrary resource files in the source tree.

**JMOD has native libraries but does not work on another machine**

Check the architecture and operating system of the native binaries. `--target-platform` records platform information; it does not convert binaries. You must prepare a JMOD matching the target platform of the destination runtime image.

**Cannot reproduce an archive with identical timestamps**

You can use `--date` to set a fixed entry time. At the same time, keep the JDK, input files, and compression/metadata options consistent in the pipeline.

## 10. Checklist for Using jmod

1. Confirm the JDK in use has the `jmod` command; check `jmod --version` and `jmod --help`.
2. Compile the module first and confirm `module-info.class` is at the root of the output directory.
3. Use `jmod create --class-path` to package classes/resources; add `bin`, `conf`, `include`, `legal`, `lib`, and `man` sections when the module actually needs them.
4. Use `--module-version`, `--main-class`, `--target-platform`, `--compress`, and `--date` when appropriate.
5. Run `jmod describe` to confirm the module descriptor and metadata.
6. Run `jmod list` to confirm the required entries were packaged.
7. Use `jmod extract --dir` to inspect actual contents when needed.
8. Feed the JMOD into `jlink` to create a runtime image; do not place JMOD files directly on the `java` command's runtime module path.
9. Run the application from the runtime image and verify the actual output.

`jmod create`, `describe`, `list`, and `extract` address four distinct tasks in the module packaging workflow. Checking both the module descriptor and the entry list before feeding the archive into `jlink` helps catch missing classes, resources, metadata, or native components early.