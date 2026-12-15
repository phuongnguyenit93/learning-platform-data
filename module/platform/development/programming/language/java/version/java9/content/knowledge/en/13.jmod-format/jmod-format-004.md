# JMOD as Input for the jlink Tool

JMOD is the Java platform's module packaging format, introduced in Java 9 alongside the module system. The **jlink** tool can read JMOD files on the module path, resolve dependencies between modules, and create a compact runtime image for an application. This approach is still used in current JDKs: a JDK's **jmods** directory contains the JMODs of the platform modules.

This lesson focuses on how to inspect JMODs, place JMODs on `jlink`'s module path, and package your own module as a JMOD for linking.

## 1. What Does a JMOD Hold?

A JMOD packages the contents of a module. Beyond Java bytecode, this format can contain additional components that a standard modular JAR has no dedicated structure to store, such as native libraries, native commands, configuration files, headers, and legal documents.

The JDK's JMODs are typically located at **JAVA_HOME/jmods**. For example:

- **java.base.jmod** contains Java's mandatory foundational module.
- **java.logging.jmod** contains the logging API.
- Other JDK modules are similarly packaged in this directory.

A JMOD may contain the following data areas. Not every file has all of these areas.

| Area | Contents |
|---|---|
| **classes** | `module-info.class`, Java classes, and module resources |
| **bin** | Native commands or programs accompanying the module |
| **lib** | Native libraries |
| **conf** | Configuration files |
| **include** | Headers used for native integration |
| **legal** | License information and legal notices |
| **man** | Command manual pages |

You can use **jmod list** to view packaged items and **jmod describe** to view module details such as name, version, requires, exports, provides, main class, or target platform.

## 2. How Does JMOD Participate in the jlink Process?

The runtime image linking process proceeds through these steps:

1. **jlink** searches for modules in the directories specified by **--module-path**.
2. **--add-modules** specifies the root modules required by the application.
3. `jlink` reads module descriptors, follows **requires** relationships, and adds necessary dependent modules.
4. If you also need to include modules that provide service implementations in the image, you can use **--bind-services**.
5. `jlink` creates the runtime image directory containing the linked modules and required runtime components.

JMOD is a link-time input. The application runs using the generated runtime image; the **java** command does not load JMOD files directly as modules on the runtime module path.

`jlink`'s module path can contain JMOD directories, modular JARs, or exploded module directories. Modules being linked must be explicit modules with a descriptor; automatic modules are not suitable inputs for `jlink`.

## 3. Distinguishing JMOD, Modular JAR, and Runtime Image

| Component | Role |
|---|---|
| Modular JAR | Packages a Java module in JAR format; can be used on the runtime module path and as input for `jlink` |
| JMOD | Packages a module along with additional data areas such as native libraries, configuration, and headers; used at link time |
| jlink | Reads modules on the module path, resolves dependencies, and creates a runtime image |
| Runtime image | Execution environment already containing the selected modules; can be run via the `java` executable inside the image |

If a module consists only of Java classes and ordinary resources, a modular JAR usually meets the need. JMOD is useful when you need to package native components or data areas that serve the runtime image creation process.

## 4. Inspecting Available JMODs in the JDK

First, confirm **JAVA_HOME** points to a JDK that has a **jmods** directory. The **jmod** and **jlink** tools should be invoked from the same JDK to avoid mixing toolchains and input modules.

PowerShell on Windows:

~~~powershell
$env:JAVA_HOME
Get-ChildItem "$env:JAVA_HOME\jmods\*.jmod" | Select-Object -First 5 -ExpandProperty Name

jmod describe "$env:JAVA_HOME\jmods\java.logging.jmod"
jmod list "$env:JAVA_HOME\jmods\java.logging.jmod" | Select-Object -First 10
~~~

Bash on Linux or macOS:

~~~bash
printf '%s\n' "$JAVA_HOME"
ls "$JAVA_HOME/jmods" | head -n 5

jmod describe "$JAVA_HOME/jmods/java.logging.jmod"
jmod list "$JAVA_HOME/jmods/java.logging.jmod" | head -n 10
~~~

**jmod describe** helps confirm the module name and module relationships. **jmod list** shows the actual files inside the archive. If you need to inspect contents after unpacking, you can use **jmod extract --dir <target-directory> <jmod-file>**.

## 5. Using JDK JMODs as Input for jlink

The following example creates a runtime image containing only **java.base** and **java.logging**. The output directory must not exist yet or must be empty.

PowerShell:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods" --add-modules java.base,java.logging --output .\runtime-logging

.\runtime-logging\bin\java.exe --list-modules
~~~

Bash:

~~~bash
jlink --module-path "$JAVA_HOME/jmods" --add-modules java.base,java.logging --output ./runtime-logging

./runtime-logging/bin/java --list-modules
~~~

The module list in the runtime image will look like this; the version depends on the JDK in use:

~~~text
java.base@<jdk-version>
java.logging@<jdk-version>
~~~

`jlink` automatically adds the required dependent modules. Thus, there is no need to manually list every module required by a root module. When an application uses `ServiceLoader` and needs providers found on the module path, consider adding **--bind-services** so `jlink` includes those providers and their dependencies in the image.

Notes on paths:

- **--module-path** points to a directory containing modules, such as the **jmods** directory; do not point it to a single JMOD file.
- When joining multiple directories on Windows, use a semicolon (**;**). On Linux and macOS, use a colon (**:**).
- A runtime image is created for the platform of the JDK and corresponding input modules. Do not use a JMOD containing native binaries for another operating system or architecture to create an image for the current platform.

## 6. Creating a JMOD from an Application Module

You can package a module built by your application using **jmod create**. The input classes directory must contain **module-info.class** along with the compiled classes.

Example source structure:

~~~text
src/
  module-info.java
  com/
    example/
      greetings/
        Main.java
~~~

File **module-info.java**:

~~~java
module com.example.greetings {
    exports com.example.greetings;
}
~~~

File **Main.java**:

~~~java
package com.example.greetings;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from a linked JMOD module");
    }
}
~~~

The following commands demonstrate this in PowerShell, run from the project directory:

~~~powershell
New-Item -ItemType Directory -Force .\build\mods\com.example.greetings, .\build\jmods | Out-Null

javac -d .\build\mods\com.example.greetings .\src\module-info.java .\src\com\example\greetings\Main.java

jmod create --class-path .\build\mods\com.example.greetings --main-class com.example.greetings.Main --module-version 1.0 .\build\jmods\com.example.greetings.jmod

jmod describe .\build\jmods\com.example.greetings.jmod

jlink --module-path "$env:JAVA_HOME\jmods;.\build\jmods" --add-modules com.example.greetings --output .\runtime-greetings

.\runtime-greetings\bin\java.exe -m com.example.greetings
~~~

On Bash, the corresponding commands:

~~~bash
mkdir -p build/mods/com.example.greetings build/jmods

javac -d build/mods/com.example.greetings src/module-info.java src/com/example/greetings/Main.java

jmod create --class-path build/mods/com.example.greetings --main-class com.example.greetings.Main --module-version 1.0 build/jmods/com.example.greetings.jmod

jmod describe build/jmods/com.example.greetings.jmod

jlink --module-path "$JAVA_HOME/jmods:build/jmods" --add-modules com.example.greetings --output runtime-greetings

./runtime-greetings/bin/java -m com.example.greetings
~~~

Program output:

~~~text
Hello from a linked JMOD module
~~~

The module name is taken from **module-info.java**. The **--module-version** option records the module version in the JMOD; **--main-class** declares the launch class so the runtime image can run the module via **java -m**. If the module is not an application with an entry point, you can omit **--main-class**.

## 7. Packaging Additional Native Components and Configuration

When a module needs to carry components beyond Java classes, **jmod create** provides corresponding options:

- **--libs**: native libraries directory.
- **--cmds**: native commands directory.
- **--config**: configuration directory.
- **--header-files**: headers directory.
- **--legal-notices**: legal notices directory.
- **--man-pages**: manual pages directory.
- **--target-platform**: records the target platform for the JMOD.

Only pass options that have actual contents. If the JMOD contains native libraries or commands, build them for the exact target operating system and architecture. You can use **jmod describe** to verify the recorded target platform information.

## 8. Common Errors When Passing JMODs to jlink

| Symptom | Common Cause and How to Check |
|---|---|
| `jlink` reports module not found | Module path does not point to the directory containing the JMOD, module name in **--add-modules** is wrong, or module was not packaged. Use **jmod describe** and re-check the path. |
| `jlink` cannot link an automatic module | `jlink` requires explicit modules with descriptors. Add an appropriate module descriptor and repackage the module. |
| Runtime image cannot run native library | JMOD or native library was built for a different platform. Check target platform, OS, and architecture. |
| Cannot create image in output directory | The **--output** directory already contains data. Choose a new path or an empty directory. |
| Missing service implementation | Provider is not in the set of linked modules. Check **uses/provides** declarations and consider **--bind-services**. |

When diagnosing issues, check in order: module path, module name, descriptor, `requires` relationships, target platform, and output directory. **jmod list** and **jmod describe** are two helpful commands for verifying inputs before re-running `jlink`.

## 9. Usage Principles

- Use **jmod** and **jlink** from the same JDK; keep track of the JDK version used to build the runtime image.
- Pass the exact directories containing JMODs or modular JARs to the module path.
- Declare only the root modules the application needs with **--add-modules**; let `jlink` resolve dependencies automatically.
- Check module descriptors and service providers if the application uses `ServiceLoader`.
- Keep native libraries and JMODs aligned with the target platform.
- Use **jmod describe/list** to verify inputs and **java --list-modules** to verify the runtime image after creation.

Once you understand JMOD's role on the module path, you can use the JMODs provided in the JDK or package your own application modules and feed them into `jlink` to create a runtime image with the exact set of modules needed.