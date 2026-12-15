# Creating a Runtime Image with `--module-path`, `--add-modules`, and `--output`

Since Java 9, the `jlink` tool can link the required modules into a **custom runtime image**. This image contains the JVM along with the exact set of selected platform modules and application modules, allowing a modular application to be deployed without distributing the entire JDK.

Three main options in this workflow:

- `--module-path`: tells `jlink` where to find input modules, including application modules and JDK modules.
- `--add-modules`: specifies the root modules to include in the image. `jlink` resolves their mandatory dependencies.
- `--output`: specifies the target directory for creating the runtime image.

`jlink` is a JDK tool, not a command for running an application. Once the image is created, the application can run using the `java` executable located directly inside that image.

## 1. What Is a Runtime Image?

A runtime image is a runtime distribution linked from modules. It typically contains:

- A runtime launcher such as `bin/java`.
- The JVM and required runtime libraries.
- Platform modules such as `java.base`, along with the selected application modules.
- Internal metadata and resources so the runtime can load the modules.

A runtime image created by `jlink` can run a modular application without installing the full JDK on the deployment machine. The image is not a full JDK: development tools such as `javac`, `javadoc`, and `jlink` are not included unless added through a separate mechanism.

A runtime image is tied to the platform and architecture supported by the input JDK. Build the image using a JDK that matches the target operating system and CPU architecture.

## 2. Preparing Application Modules

`jlink` requires modules with explicit descriptors. Applications on the classpath or automatic module JARs cannot be linked directly into a runtime image; package the application as a named module containing `module-info.class`.

As an example, create a `com.example.greeter` module that uses `java.logging` for logging.

### Directory Structure

```text
project/
└── src/
    └── com.example.greeter/
        ├── module-info.java
        └── com/example/greeter/Main.java
```

`src/com.example.greeter/module-info.java`:

```java
module com.example.greeter {
    requires java.logging;
    exports com.example.greeter;
}
```

`src/com.example.greeter/com/example/greeter/Main.java`:

```java
package com.example.greeter;

import java.util.logging.Logger;

public class Main {
    private static final Logger LOGGER = Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        String recipient = args.length == 0 ? "Java 9" : args[0];
        LOGGER.info("Preparing greeting");
        System.out.println("Hello, " + recipient + "!");
    }
}
```

`requires java.logging` declares a direct dependency. `java.base` is implicitly required by JPMS, so you do not need to write `requires java.base;`.

## 3. Compiling and Packaging the Modular JAR

Run from the project root `project/`. Create the output directories:

```bash
mkdir -p mods app-mods
```

Compile the module:

```bash
javac --module-source-path src -d mods -m com.example.greeter
```

After compilation, the exploded module resides in `mods/com.example.greeter`. Package it into a modular JAR and record the main class:

```bash
jar --create \
    --file app-mods/com.example.greeter.jar \
    --main-class com.example.greeter.Main \
    -C mods/com.example.greeter .
```

This JAR has `module-info.class` at the root of the archive, making it an explicit named module. You can inspect its descriptor before linking:

```bash
jar --describe-module --file app-mods/com.example.greeter.jar
```

Typical output:

```text
com.example.greeter
exports com.example.greeter
requires java.base mandated
requires java.logging
main-class com.example.greeter.Main
```

## 4. `--module-path` — Specifying Where to Find Modules

Syntax:

```bash
jlink --module-path <module-path> ...
```

The module path is a list of directories or locations containing modules. In the example, two sources are needed:

- The JDK's `jmods` directory, containing platform modules such as `java.base` and `java.logging`.
- The `app-mods` directory, containing the modular JAR `com.example.greeter.jar`.

On Linux/macOS, the separator between module path entries is a colon `:`:

```bash
jlink --module-path "$JAVA_HOME/jmods:app-mods" ...
```

On Windows, the separator is a semicolon `;`:

```powershell
$modulePath = "$env:JAVA_HOME\jmods;app-mods"
jlink --module-path $modulePath ...
```

If `--module-path` is not passed, `jlink` defaults to using the `jmods` directory of the running JDK when that directory exists. When application modules need to be added, their location must be included in the module path.

The module path is not the classpath. `jlink` requires module descriptors to resolve dependencies and link the image; ordinary JARs on the classpath and automatic modules cannot substitute for explicit modules.

## 5. `--add-modules` — Selecting Root Modules

Syntax:

```bash
jlink --add-modules module.name[,another.module...] ...
```

Values are **module names**, not JAR filenames or package names. The listed modules become the root modules of the image.

Example:

```bash
--add-modules com.example.greeter
```

Because `com.example.greeter` requires `java.logging`, and every named module requires `java.base`, `jlink` resolves the mandatory dependencies automatically. You do not need to list the entire dependency closure in `--add-modules`.

Multiple root modules can be specified as a comma-separated list:

```bash
--add-modules com.example.greeter,java.sql
```

Only add `java.sql` if the application actually needs that module. Adding unnecessary roots makes the runtime image larger.

`ALL-MODULE-PATH` is a special option that adds all observable modules on the module path. It is convenient in certain plugin or packaging workflows, but usually produces a larger image than selecting specific root modules:

```bash
--add-modules ALL-MODULE-PATH
```

### Static Dependencies and Service Providers

Dependencies declared with `requires` are resolved according to the module graph. If the application uses `ServiceLoader` and needs providers observable on the module path to be linked, you can add `--bind-services`:

```bash
jlink --module-path "$JAVA_HOME/jmods:app-mods" \
    --add-modules com.example.greeter \
    --bind-services \
    --output runtime
```

`--bind-services` instructs the tool to link provider modules for the services used by the root modules, along with the providers' dependencies. Use this only when the application architecture requires service binding; if a provider is a mandatory dependency and explicitly known, it can be placed directly in `--add-modules`.

## 6. `--output` — Creating the Runtime Image

Syntax:

```bash
jlink --output <directory>
```

The path is the target directory for the runtime image. Choose a new directory that does not already exist to avoid accidentally overwriting an old image or deployment data.

Full command on Linux/macOS:

```bash
jlink --module-path "$JAVA_HOME/jmods:app-mods" \
    --add-modules com.example.greeter \
    --output runtime
```

Equivalent command on Windows PowerShell:

```powershell
$modulePath = "$env:JAVA_HOME\jmods;app-mods"
jlink --module-path $modulePath `
    --add-modules com.example.greeter `
    --output runtime
```

When successful, `runtime/` contains a distributable runtime image. The `jlink` tool does not modify the input JDK or application JARs; it creates the image at the target directory.

## 7. Running the Application Using the Runtime Image

You no longer need `java` from the development JDK. Invoke the launcher inside the image:

On Linux/macOS:

```bash
runtime/bin/java --module com.example.greeter/com.example.greeter.Main Ada
```

On Windows:

```powershell
.\runtime\bin\java.exe --module com.example.greeter/com.example.greeter.Main Ada
```

Output on standard output:

```text
Hello, Ada!
```

The application also logs `INFO: Preparing greeting` to standard error; the timestamp and log line format depend on the environment.

### Checking Which Modules Are Inside the Image

Use the newly created runtime itself:

```bash
runtime/bin/java --list-modules
runtime/bin/java --describe-module com.example.greeter
```

For this example, the module list includes:

```text
com.example.greeter
java.base@24.0.2
java.logging@24.0.2
```

The version shown reflects the JDK used to create the image. The output shows that the image contains the application module along with the two platform modules required by its dependency closure.

## 8. Creating a Custom Launcher for the Application

`jlink` provides the `--launcher` option to create a convenient launch command inside the image:

```bash
jlink --module-path "$JAVA_HOME/jmods:app-mods" \
    --add-modules com.example.greeter \
    --launcher greeter=com.example.greeter/com.example.greeter.Main \
    --output runtime
```

The syntax is `--launcher <command>=<module>[/<main-class>]`. After creating the image:

- Linux/macOS: run `runtime/bin/greeter Ada`.
- Windows: run `runtime\bin\greeter.bat Ada`.

The launcher invokes the configured module and main class, keeping deployment scripts from having to repeat the `--module` argument.

## 9. Customizing Image Size

`jlink` has plugins to adjust the content and size of the runtime image. Some common options:

| Option | Effect |
| --- | --- |
| `--strip-debug` | Strips debug information from the image |
| `--no-header-files` | Excludes header files from the image |
| `--no-man-pages` | Excludes man pages from the image |
| `--compress zip-6` | Compresses resources using the specified compression level |
| `--bind-services` | Links provider modules for used services |

Example of a further optimized image:

```bash
jlink --module-path "$JAVA_HOME/jmods:app-mods" \
    --add-modules com.example.greeter \
    --strip-debug \
    --no-header-files \
    --no-man-pages \
    --compress zip-6 \
    --output runtime
```

Available plugins may vary across JDK versions. Check the actual list before using them:

```bash
jlink --list-plugins
```

Do not strip resources, locales, or runtime components just to save disk space if the application or libraries depend on them.

## 10. Common Errors

| Error or Symptom | Cause | Resolution |
| --- | --- | --- |
| `Module ... not found` | Wrong module name or directory containing the module is missing from the module path | Check `--module-path`, the name in `module-info.java`, and JAR contents |
| `Module ... not found` for `java.base` | Missing JDK `jmods` or using the wrong input JDK | Add `$JAVA_HOME/jmods` to the module path and use `jlink` from the matching JDK |
| `automatic module ... not supported` | Input is an automatic module or a JAR without an explicit descriptor | Convert the library to an explicit named module before linking |
| `Module ... does not read ...` or dependency fails to resolve | Descriptor is missing `requires` or the dependent module is absent from the module path | Add the proper dependency in the descriptor and place the module on the module path |
| Image is missing a dynamically loaded module | That module is not in the dependency closure and was not selected as a root | Add the module name to `--add-modules`; for service providers, consider `--bind-services` |
| Output directory already exists | The image destination is not a suitable fresh directory | Choose a new output path; delete an old image only when confirmed to be a replaceable artifact |
| Image runs on build machine but fails on target machine | Image is incompatible with OS/CPU or lacks execute permissions | Build the image for the target platform and check launcher execute permissions |
| Application is missing resources after linking | Build did not package resources or a plugin excluded necessary resources | Check modular JAR contents and plugin configuration |

## 11. Recommended Deployment Workflow

1. Identify the named modules the application directly needs and declare `requires` properly in `module-info.java`.
2. Compile and package the application into a modular JAR containing `module-info.class`.
3. Verify the JAR's descriptor using `jar --describe-module`.
4. Place the JDK `jmods` and the application's modular JARs on `--module-path`.
5. Select the minimal root modules with `--add-modules`; let JPMS resolve mandatory dependencies.
6. Add `--bind-services` if provider modules discovered via service binding are needed.
7. Use `--output` to create the image in a new directory.
8. Run `bin/java` inside the image, inspect `--list-modules`, and run tests in an environment matching the target machine.
9. Package the runtime image directory along with the application's deployment configuration.

## Key Takeaways

- `--module-path` specifies where to find JDK modules and application modules.
- `--add-modules` selects root modules; `requires` dependencies are resolved automatically.
- `--output` specifies where to create the runtime image; use a fresh destination path.
- `jlink` requires explicit named modules; classpath JARs and automatic modules are not suitable modular inputs.
- Use `--bind-services` when `ServiceLoader` provider modules need to be included in the image.
- Run the application using `java` inside the image; the image contains only the runtime and linked module set, not the full JDK.

## References

- [The `jlink` Command — JDK 24 Tool Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html)
- [The `jar` Command — JDK 24 Tool Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html)
- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)
