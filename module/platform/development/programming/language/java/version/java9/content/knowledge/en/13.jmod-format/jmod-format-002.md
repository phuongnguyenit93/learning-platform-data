# Classes, Configuration, Native Libraries, and Commands in JMOD

## Objectives

JMOD is an archive format for Java Platform Module System (JPMS) modules. In addition to module bytecode and resources, JMOD can package configuration, native headers, native libraries, native commands, legal notices, and manual pages. Thanks to these sections, the `jlink` tool can create a runtime image containing both the Java and native components that a module requires.

This lesson explains the JMOD structure, the role of each section, how to create and inspect a JMOD file, and how to link that module into a runtime image.

After this lesson, you will be able to:

- Distinguish JMOD from modular JARs and runtime images.
- Identify the `classes`, `conf`, `include`, `legal`, `lib`, `bin`, and `man` sections.
- Package a compiled module along with configuration, native libraries, and native commands.
- Use `jmod create`, `list`, `describe`, `extract`, and understand the purpose of `hash`.
- Use `jlink` to create a runtime image from a JMOD.
- Verify proper input paths, target platforms, and common packaging errors.

The Java examples are compiled with `javac --release 17` and tested with JDK 24.0.2.

## 1. What is JMOD?

JMOD is a module packaging format. It stores the module descriptor along with class files and can store additional components required when linking or distributing a runtime.

A JMOD is typically created from a compiled module. The `jmod` tool provides operations to create, extract, list, describe, and record module hashes.

JMOD is particularly useful when a module needs to carry components beyond bytecode, such as:

- Configuration files that operators can edit.
- C/C++ headers for compiling native code integrated with Java.
- OS- and architecture-specific native libraries.
- Native commands accompanying the module.
- Legal notices and manual pages.

JMOD is primarily used as an input for linking with `jlink`. It is not a direct replacement for a modular JAR when running an application.

## 2. Distinguishing JMOD, Modular JAR, and Runtime Image

| Artifact | What Does It Contain? | Primary Role |
|---|---|---|
| Modular JAR | `module-info.class`, class files, and resources | Distributing a module for compiling or running an application |
| JMOD | Module classes along with additional sections such as config, headers, native libraries, commands, legal, and man pages | Packaging a module for processing and runtime linking |
| Runtime image | A Java runtime linked with the required modules | Running the application in the deployment environment |

JMOD is designed for compile/link time, especially the runtime image creation process. The Java launcher does not use a JMOD file like a regular modular JAR on the runtime module path. If you need to run an application from the module path, use a modular JAR or use a runtime image created by `jlink`.

Nor should you treat a JMOD as a renamed JAR file. JMOD has its own format and sections; use the `jmod` command to inspect it, rather than manipulating it as if it were a regular JAR.

## 3. Section Structure in JMOD

The main sections are named according to their purpose:

| Section in JMOD | Data | Creation Option |
|---|---|---|
| `classes/` | `module-info.class`, class files, and module resources | `--class-path` |
| `conf/` | Configuration files editable after installation | `--config` |
| `include/` | Native headers, typically C/C++ or JNI headers | `--header-files` |
| `legal/` | Licenses, copyright, and legal notices | `--legal-notices` |
| `lib/` | Native libraries such as DLL, SO, or dylib | `--libs` |
| `bin/` | Native commands accompanying the module | `--cmds` |
| `man/` | Manual pages for commands or module components | `--man-pages` |

Additional sections are optional. A pure Java module may only have `classes/`; a module with native integration or OS-level tools can use the remaining sections.

Example output of `jmod list`:

~~~text
classes/module-info.class
classes/com/example/jmoddemo/Main.class
conf/demo.properties
include/demo.h
legal/LICENSE.txt
man/demo-helper.1
bin/demo-helper.exe
lib/demo-native.dll
~~~

### 3.1. classes — Module Descriptor, Bytecode, and Resources

This is the most important section. It contains:

- `module-info.class`: the compiled descriptor specifying the module name, `requires`, `exports`, `opens`, `uses`, `provides`, and related module attributes.
- Compiled classes.
- Resources needed by the module at runtime.

When creating a JMOD from the `javac` output directory, the directory passed to `--class-path` must be the directory directly containing that module's `module-info.class`.

For example, with the command:

~~~bash
javac --release 17 -d out --module-source-path src -m com.example.jmoddemo
~~~

The compiler creates the structure:

~~~text
out/
└── com.example.jmoddemo/
    ├── module-info.class
    └── com/example/jmoddemo/Main.class
~~~

Therefore, the correct path for `--class-path` is `out/com.example.jmoddemo`, not the parent directory `out`. If you mistakenly pass the parent directory, `jmod create` may report that `module-info.class` was not found.

### 3.2. conf — Editable Configuration

The `conf/` section contains configuration files that operators can edit after the runtime image is installed.

Example:

~~~text
conf/demo.properties
~~~

Sample contents:

~~~properties
mode=production
cache-size=256
~~~

When creating a JMOD, pass the configuration directory using `--config`. When linking the module with `jlink`, configuration files can be placed into the `conf` directory of the runtime image.

Do not place Java bytecode in `conf`. Class files and module resources belong in `classes/`; editable configuration belongs in `conf/`.

### 3.3. include — Native Headers

The `include/` section contains header files needed for native development or native code integration.

Example:

~~~text
include/demo.h
include/demo_jni.h
~~~

Headers can declare data structures, macros, or function prototypes so native code can interact with the module. With JNI, headers generated from Java native declarations can be placed in this section if the distributed module needs to provide them.

The corresponding option is `--header-files`.

A header file is not a compiled library. It provides declarations for a native compiler to use; compiled native binaries belong in `lib/` or `bin/` depending on their type.

### 3.4. legal — Legal Notices

The `legal/` section contains copyright notices, licenses, and legal information that must accompany the module.

Example:

~~~text
legal/LICENSE.txt
legal/THIRD-PARTY-NOTICES.txt
~~~

Packaging legal notices enables the runtime image to distribute legal information alongside the linked components. The option to create this section is `--legal-notices`.

Only include notices that actually apply to the module and the components distributed with it.

### 3.5. lib — Native Libraries

The `lib/` section contains native libraries required by the module, for example:

- Windows: `.dll`.
- Linux: `.so`.
- macOS: `.dylib`.

Example:

~~~text
lib/demo-native.dll
~~~

The creation option is `--libs`.

Native libraries must be compiled for an OS, CPU architecture, and ABI compatible with the target runtime image. Copying a DLL file into a JMOD does not turn it into a valid library; JMOD merely packages the file, while compatibility and loadability depend on the actual binary and its native dependencies.

If the module uses JNI or FFM to call native code, verify the library name, search path, architecture, and native dependencies when running in the deployment environment.

### 3.6. bin — Native Commands

The `bin/` section contains native commands accompanying the module. For example, on Windows these are `.exe` executables; on Linux/macOS they can be platform-appropriate executables.

Example:

~~~text
bin/demo-helper.exe
~~~

The creation option is `--cmds`.

These are native programs accompanying the module, not Java classes with a `main` method. If you need to provide a Java application entry point, package the Java class in `classes/` and optionally declare a main class for the module.

### 3.7. man — Manual Pages

The `man/` section contains manual pages for native commands or tools provided by the module.

Example:

~~~text
man/demo-helper.1
~~~

The creation option is `--man-pages`. Manual pages can be included in the runtime image so operators can look up the module's commands and options.

## 4. Key jmod Options

The tool has five operation modes:

| Command | Purpose |
|---|---|
| `jmod create` | Create a new JMOD file |
| `jmod list` | List entries in a JMOD |
| `jmod describe` | Display module information |
| `jmod extract` | Extract sections to a directory |
| `jmod hash` | Record module hashes to bind related modules |

Some commonly used creation options:

| Option | Meaning |
|---|---|
| `--class-path` | JAR or directory containing module classes |
| `--config` | Configuration directory |
| `--header-files` | Native headers directory |
| `--legal-notices` | Legal notices directory |
| `--libs` | Native libraries directory |
| `--cmds` | Native commands directory |
| `--man-pages` | Manual pages directory |
| `--module-version` | Record the module version |
| `--main-class` | Declare the main class |
| `--target-platform` | Record the target platform for the module |
| `--compress` | Select archive compression level |
| `--date` | Set entry timestamps |
| `--exclude` | Exclude files matching a pattern |

Compression levels range from `zip-0` to `zip-9`; `zip-0` applies no compression, `zip-9` compresses the most, and the default is `zip-6`. For reproducible builds, `--date` helps fix entry timestamps instead of letting the build time alter the archive.

`--target-platform` is useful when a JMOD contains native binaries. Specify the exact platform the binaries target, such as `windows-amd64` or `linux-amd64`, following the build environment's target platform convention. Do not use the same JMOD containing native binaries for one platform to build a runtime image for another platform.

## 5. Creating a JMOD from a Java Module

Example creating a small module named `com.example.jmoddemo`.

### 5.1. Source Structure

~~~text
jmod-demo/
├── src/
│   └── com.example.jmoddemo/
│       ├── module-info.java
│       └── com/example/jmoddemo/Main.java
├── jmod-input/
│   ├── config/
│   ├── include/
│   ├── legal/
│   ├── libs/
│   ├── cmds/
│   └── man/
├── out/
└── jmods/
~~~

File `src/com.example.jmoddemo/module-info.java`:

~~~java
module com.example.jmoddemo {
    exports com.example.jmoddemo;
}
~~~

File `src/com.example.jmoddemo/com/example/jmoddemo/Main.java`:

~~~java
package com.example.jmoddemo;

public final class Main {
    public static void main(String[] args) {
        System.out.println("JMOD demo");
    }
}
~~~

### 5.2. Compiling the Module

Run from the `jmod-demo` directory:

~~~bash
javac --release 17 -d out --module-source-path src -m com.example.jmoddemo
~~~

After compilation, verify that `out/com.example.jmoddemo/module-info.class` exists.

### 5.3. Preparing Additional Sections

Example input directory tree:

~~~text
jmod-input/
├── config/
│   └── demo.properties
├── include/
│   └── demo.h
├── legal/
│   └── LICENSE.txt
├── libs/
│   └── demo-native.dll
├── cmds/
│   └── demo-helper.exe
└── man/
    └── demo-helper.1
~~~

The files `demo-native.dll` and `demo-helper.exe` in this example are illustrative names. For actual distribution, replace them with a native library and native command compiled properly for the target platform. JMOD does not compile C/C++ and does not automatically generate native executables.

### 5.4. Creating the JMOD

Full packaging command:

~~~bat
jmod create ^
  --class-path out/com.example.jmoddemo ^
  --config jmod-input/config ^
  --header-files jmod-input/include ^
  --legal-notices jmod-input/legal ^
  --libs jmod-input/libs ^
  --cmds jmod-input/cmds ^
  --man-pages jmod-input/man ^
  --module-version 1.2.3 ^
  --main-class com.example.jmoddemo.Main ^
  --compress zip-6 ^
  jmods/com.example.jmoddemo.jmod
~~~

In PowerShell, you can write this as a single line or use the backtick character for line continuation. The `^` character in the example is Windows Command Prompt line continuation.

If the JMOD contains native binaries, you can add `--target-platform` with the appropriate value, for example:

~~~bat
--target-platform windows-amd64
~~~

If the module does not have native libraries or native commands, omit the corresponding section options. A JMOD containing only module classes is still valid.

## 6. Inspecting a JMOD After Creation

### 6.1. Listing Entries with jmod list

~~~bash
jmod list jmods/com.example.jmoddemo.jmod
~~~

The output may include:

~~~text
classes/module-info.class
classes/com/example/jmoddemo/Main.class
conf/demo.properties
include/demo.h
legal/LICENSE.txt
man/demo-helper.1
bin/demo-helper.exe
lib/demo-native.dll
~~~

Use this command to confirm that files landed in the right sections. If a file is missing, check the input path of the corresponding option and the directory structure.

### 6.2. Viewing the Module Descriptor with jmod describe

~~~bash
jmod describe jmods/com.example.jmoddemo.jmod
~~~

For the sample module, output on JDK 24.0.2:

~~~text
com.example.jmoddemo@1.2.3
exports com.example.jmoddemo
requires java.base mandated
main-class com.example.jmoddemo.Main
~~~

This command describes the module name, version, exports, requires, and main class. It helps verify that the descriptor was packaged properly.

### 6.3. Extracting with jmod extract

~~~bash
jmod extract --dir extracted jmods/com.example.jmoddemo.jmod
~~~

The sections are extracted into the `extracted` directory:

~~~text
extracted/
├── classes/
├── conf/
├── include/
├── legal/
├── lib/
├── bin/
└── man/
~~~

You can inspect individual files after extraction. This is how to verify archive contents without using standard JAR tools.

## 7. Linking a JMOD into a Runtime Image with jlink

JMOD plays its primary role in the linking step. `jlink` reads modules from JMODs and JDK modules, resolves dependencies, and then creates a runtime image containing the required modules.

Command:

~~~bash
jlink --module-path jmods --add-modules com.example.jmoddemo --output runtime-image
~~~

Run the application using the newly created runtime image.

On Linux/macOS:

~~~bash
runtime-image/bin/java --module com.example.jmoddemo/com.example.jmoddemo.Main
~~~

On Windows:

~~~powershell
.\runtime-image\bin\java.exe --module com.example.jmoddemo/com.example.jmoddemo.Main
~~~

Stdout:

~~~text
JMOD demo
~~~

When a JMOD contains valid native libraries or native commands, `jlink` can include those files in the runtime image. In packaging tests, native files were verified in the `lib/` and `bin/` sections, extracted successfully, and appeared in the image after linking. Invoking or running native binaries requires real binaries matching the platform and their corresponding native dependencies.

You can use `--strip-debug`, `--no-header-files`, `--no-man-pages`, or other `jlink` plugins when you want to adjust the size and contents of the runtime image. Only strip headers, man pages, or debug data when the runtime image does not need those components.

## 8. Why Not Run a JMOD Directly with java?

JMOD is a packaging/linking input, not a standard runtime module path artifact. For example, do not run:

~~~bash
java --module-path jmods --module com.example.jmoddemo
~~~

as a substitute for the linking step. Instead:

- Use a modular JAR if you want to run a module directly from the module path.
- Use a JMOD with `jlink` if you want to create a dedicated runtime image.
- Use the launcher inside the runtime image to run the application after linking.

This also explains why JMOD can contain headers, legal notices, man pages, and native commands: those sections serve packaging and creating the deployment environment, not just the class loader.

## 9. jmod hash and Module Hashes

The `jmod hash` operation computes and records module hashes to bind a module to other modules that have a dependency relationship with it. It is not a command to generate a general SHA-256 checksum to check whether a JMOD file has been modified.

One form of the command:

~~~bash
jmod hash --module-path module-path --hash-modules "com.example.*" module.jmod
~~~

`--hash-modules` accepts a regular expression to select the modules whose hashes should be recorded. The hashes are written into the JMOD or related modular JARs according to JPMS tied module rules.

This is a feature for module distribution workflows that require hash binding. For ordinary applications that just need to create a JMOD and link with jlink, there is no need to add a hashing step unless required by the module descriptor and release workflow.

## 10. Notes on Native Libraries and Target Platform

Native binaries impose more constraints than Java classes:

- Files must match the operating system: DLL, SO, or dylib.
- CPU architecture must be compatible, e.g., x64 or ARM64.
- Required ABI and native runtime must be present in the target environment.
- Dependent native libraries must also be distributed or available on the operating system.
- Filenames and library lookup mechanisms must match how the application loads native libraries.
- If the JMOD records a target platform, the metadata must accurately reflect the packaged binaries.

Do not put a placeholder file or a wrong-platform binary into a JMOD and consider native integration complete. You can verify that the file is packaged and linked, but separate integration tests are required to prove that the native library loads and the native command executes on the target operating system.

Native headers in `include/` also need to be compatible with the binary version and API provided by the module. When changing the ABI, update the headers, native libraries, and accompanying documentation in sync.

## 11. Common Errors and How to Fix Them

### jmod create reports module-info.class not found

The cause is usually `--class-path` pointing to a parent directory containing multiple modules instead of the compiled module directory.

Fix: point directly to the directory containing `module-info.class`, e.g., `out/com.example.jmoddemo`.

### jmod list is missing a section

Check the options used and the input directories. For example, native libraries must be passed via `--libs`; native commands via `--cmds`; headers via `--header-files`.

### jmod describe does not show module version or main class

Check whether `--module-version` and `--main-class` were passed during creation. The main class must also exist in the classes section and have a valid entry point.

### jlink cannot find the module

Check the module name in `module-info.class`, the JMOD filename, the module path, and the module's dependencies. Use `jmod describe` to confirm the module name and `jmod list` to inspect contents.

### Using a JMOD like a modular JAR

The Java launcher does not use JMOD the way it uses modular JARs. Use `jlink` to create a runtime image or distribute a modular JAR if you need to run directly from the module path.

### Native library fails to load after linking

Check the target platform, architecture, ABI, native dependencies, filename, and native loader search path. The mere presence of the file in the JMOD or runtime image does not prove it can be loaded.

### Native command fails to run

Check the executable bit on Unix, binary format, target platform, and required dependencies. JMOD only packages files; it does not convert a script or malformed file into a native executable.

### Using jar to inspect a JMOD

Use `jmod list`, `jmod describe`, and `jmod extract` for JMOD files. Use `jar` for JAR archives.

## 12. Pre-Release Checklist for JMOD

- [ ] Module is compiled and contains `module-info.class`.
- [ ] `--class-path` points to the exact module directory, not the parent directory.
- [ ] Necessary class files and resources are in `classes/`.
- [ ] Operator-editable configuration is in `conf/`.
- [ ] Native headers to be distributed are in `include/`.
- [ ] Legal notices and licenses are in `legal/`.
- [ ] Native libraries are in `lib/` and match the target platform.
- [ ] Native commands are in `bin/` and in the proper format.
- [ ] Manual pages are in `man/` if the module provides commands requiring documentation.
- [ ] Module version and main class are properly declared when needed.
- [ ] `jmod list` shows all expected sections and files.
- [ ] `jmod describe` displays the accurate module descriptor.
- [ ] `jmod extract` confirms the contents can be extracted.
- [ ] `jlink` links the module and the runtime image runs successfully.
- [ ] Native libraries and commands have been tested on the target OS/architecture.

## Summary

JMOD packages a Java module in the `classes/` section and can additionally carry configuration `conf/`, native headers `include/`, legal notices `legal/`, native libraries `lib/`, native commands `bin/`, and manual pages `man/`. Use `jmod create` to create the archive, `list` to check entries, `describe` to view the module descriptor, and `extract` to unpack contents. JMOD mainly serves compile/link time; `jlink` reads JMODs to build runtime images. Native binaries must match the target platform and be tested separately; packaging success alone does not prove a binary works.

## Official References

- [The jmod Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jmod.html)
- [The jlink Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html)
- [JEP 261 — Module System](https://openjdk.org/jeps/261)
- [Java Platform Module System — JMOD files](https://openjdk.org/jeps/261#Packaging:-JMOD-files)