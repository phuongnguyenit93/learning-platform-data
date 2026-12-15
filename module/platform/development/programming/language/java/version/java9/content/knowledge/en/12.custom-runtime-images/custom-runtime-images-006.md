# Creating a Launcher for a Modular Application

A modular Java application is launched using a module name and a main class. The Java launcher resolves the module along with its dependencies on the module path, then invokes the program's entry point. With JPMS, you can run compiled modules directly, package them into modular JARs, create a runtime image with `jlink`, or package them into a distributable application with `jpackage`.

This lesson guides you through preparing module descriptors, compiling, running, and distributing a modular application using current JDK tools. The examples use Java 17 or later.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between classpath and module path when launching an application.
- Identify module name, main class, and how to declare an entry point.
- Run compiled modules using the `--module` option.
- Package a modular JAR with a main class and run the JAR on the module path.
- Create a runtime image and custom launcher using `jlink`.
- Package an app image or installer using `jpackage`.
- Pass JVM options and application arguments in their proper positions.
- Inspect the module graph and troubleshoot common launch errors.

## 1. Modular Application Launcher

### 1.1. Role of the Java Launcher

The Java launcher starts the JVM and transfers control to the application entry point. When launching a named module, the launcher needs to know the root module, module path, main class, JVM options, and application arguments.

Common syntax:

~~~text
java [JVM options] --module-path <path> --module <module>[/<main-class>] [application arguments]
~~~

Example:

~~~bash
java --module-path mods --module launcher.app/com.acme.launcher.Main one two
~~~

Here, `--module-path` specifies where modules are located; `--module` selects the module to run; `launcher.app` is the module name; `com.acme.launcher.Main` is the main class; `one` and `two` are application arguments.

You can use the short forms `-p` for `--module-path` and `-m` for `--module`.

### 1.2. Application Entry Point

In Java 17, the standard entry point is `public static void main(String[] args)`:

~~~java
package com.acme.launcher;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Application started");
    }
}
~~~

If a module contains multiple classes with a `main` method, the launch command must select the right class or module metadata must define a default main class.

The main class does not need to reside in an exported package solely for the Java launcher to invoke it. `exports` controls package accessibility from other modules; the launcher can invoke a main class belonging to a non-exported package in the selected module.

### 1.3. Module Descriptor

An application can separate its API and launcher:

~~~text
src/
├── greeting.api/
│   ├── module-info.java
│   └── com/acme/greeting/api/Greeter.java
└── launcher.app/
    ├── module-info.java
    └── com/acme/launcher/Main.java
~~~

The API module exports the package containing the contract:

~~~java
module greeting.api {
    exports com.acme.greeting.api;
}
~~~

The launcher module declares the dependency:

~~~java
module launcher.app {
    requires greeting.api;
}
~~~

When running `launcher.app`, JPMS resolves `greeting.api` according to the module graph. The package containing `Main` does not need to be exported if no other module needs to access that package.

## 2. Module Path and Classpath

### 2.1. Module Path

The module path is where the Java launcher searches for named modules. Common elements include:

- Directories containing compiled exploded modules.
- Modular JARs containing `module-info.class`.
- Directories containing modular JARs.

Example module path with exploded modules:

~~~text
mods/
├── greeting.api/
│   ├── module-info.class
│   └── com/acme/greeting/api/Greeter.class
└── launcher.app/
    ├── module-info.class
    └── com/acme/launcher/Main.class
~~~

Or a module path containing JARs:

~~~text
mods/
├── greeting.api.jar
└── launcher.app.jar
~~~

On Windows, multiple module path entries are separated by a semicolon. On Linux and macOS, use a colon. Enclose the value in quotes if a path contains spaces.

### 2.2. Classpath

The classpath is still supported for applications running in the unnamed module:

~~~bash
java -cp "lib/*;classes" com.acme.launcher.Main
~~~

This mode of running does not require the application to be defined as a named module and does not enforce full JPMS module boundaries.

For applications designed with `module-info.java`, place the modules on the module path and launch with `-m`/`--module` so the JVM uses module descriptors along with declared dependencies.

### 2.3. Do Not Confuse `-jar` with Module Launch

A modular JAR may contain `module-info.class`, but `java -jar` runs in executable JAR mode based on the manifest `Main-Class` and the classpath. Dependencies in `requires` are not resolved as module dependencies on the module path.

If an application depends on `greeting.api` yet is launched with `java -jar`, it can encounter `NoClassDefFoundError` when `greeting.api` is only on the module path. For modular applications, use `--module-path` and `-m`.

## 3. Compiling and Running Exploded Modules

### 3.1. Compiling Multiple Modules

From the project directory with the `src` structure, use `javac`:

~~~bash
javac --release 17 --module-source-path src -d out -m greeting.api,launcher.app
~~~

- `--release 17` compiles for Java 17 compatible API and bytecode.
- `--module-source-path src` specifies the directory containing the modules' source files.
- `-d out` is the directory receiving compiled output.
- `-m` lists the modules to compile.

After compilation, `out` contains one directory per module. You can use this directory directly as a module path.

### 3.2. Launching a Module

Specify the module and main class explicitly:

~~~bash
java --module-path out --module launcher.app/com.acme.launcher.Main one two
~~~

If the module already has main class metadata, you can specify just the module name:

~~~bash
java --module-path out --module launcher.app one two
~~~

For exploded modules compiled directly with `javac`, `ModuleMainClass` is usually not set yet. In that case, specify the main class explicitly after the slash.

### 3.3. Application Arguments

All arguments after the module target are passed to the `main` method via `String[] args`:

~~~java
public static void main(String[] args) {
    for (int i = 0; i < args.length; i++) {
        System.out.println("args[" + i + "]=" + args[i]);
    }
}
~~~

The command:

~~~bash
java --module-path out -m launcher.app/com.acme.launcher.Main --profile production 8080
~~~

passes three elements into `args`: `--profile`, `production`, and `8080`. The launcher does not interpret them as JVM options once the application entry point has been identified.

## 4. Default Main Class in a Modular JAR

### 4.1. Specifying the Main Class on the Command Line

The most explicit way is to write both the module name and main class:

~~~bash
java --module-path mods -m launcher.app/com.acme.launcher.Main
~~~

This approach requires no main class metadata inside the module. It is useful when a module has multiple entry points or when selecting a specific run mode.

### 4.2. Recording the Main Class in a Modular JAR

The `jar` tool supports the `--main-class` option. When creating a modular JAR, this option writes the main class into the module metadata:

~~~bash
jar --create --file mods/launcher.app.jar --main-class com.acme.launcher.Main -C out/launcher.app .
~~~

Inspect the metadata:

~~~bash
jar --describe-module --file mods/launcher.app.jar
~~~

The output includes the line `main-class com.acme.launcher.Main` if the metadata was recorded properly.

### 4.3. Running Without Specifying the Main Class Name

When a modular JAR has main class metadata, you can run:

~~~bash
java --module-path mods -m launcher.app
~~~

The launcher uses the main class declared in the module. If the module lacks metadata and the command does not specify a class, the launcher cannot determine the entry point.

## 5. Packaging and Running Modular JARs

### 5.1. Packaging the API and Launcher Modules

After compiling into `out`, create the modular JARs:

~~~bash
jar --create --file mods/greeting.api.jar -C out/greeting.api .
jar --create --file mods/launcher.app.jar --main-class com.acme.launcher.Main -C out/launcher.app .
~~~

The module path now contains `greeting.api.jar` and `launcher.app.jar`.

### 5.2. Running Modular JARs

Use the module path and module name:

~~~bash
java --module-path mods -m launcher.app
~~~

Or specify the main class explicitly:

~~~bash
java --module-path mods -m launcher.app/com.acme.launcher.Main
~~~

The launcher reads the module descriptor and classes directly from the modular JAR; there is no need to extract the JAR.

### 5.3. Comparing Launch Modes

| Launch Command | Mechanism |
| --- | --- |
| `java --module-path mods -m launcher.app` | Launches named module and resolves `requires` on the module path |
| `java --module-path mods -m launcher.app/com.acme.launcher.Main` | Launches named module and selects main class explicitly |
| `java -jar launcher.app.jar` | Launches executable JAR via manifest `Main-Class` and classpath |

The `-jar` option does not replace module dependency resolution. If running a JAR via the classpath, dependencies must be supplied via the classpath separately; `module-info` does not do this automatically.

## 6. Creating a Runtime Image with jlink

### 6.1. Role of jlink

`jlink` combines application modules with required platform modules from the JDK to create a custom runtime image. The image can include a custom launcher via the `--launcher` option.

Benefits:

- Distribute the application together with an appropriate runtime.
- Do not require the target machine to install a separate full JDK.
- Include only the required modules in the runtime image.
- Create a concise launcher command instead of a long `java` command.

`jlink` creates a runtime image; it does not directly generate MSI, DMG, or DEB installers.

### 6.2. Selecting Root Modules

`jlink` starts from the modules specified with `--add-modules` and resolves required `requires` dependencies.

If `launcher.app` requires `greeting.api`, adding `launcher.app` as a root brings `greeting.api` into the image when the module is on the module path and the graph is valid.

If the application uses service providers and needs providers linked inside the image, consider `--bind-services`. Enable it only when service binding fits the application configuration.

### 6.3. Creating an Image on Windows

From the project directory where `mods` contains the modular JARs, use PowerShell:

~~~powershell
$modulePath = "$env:JAVA_HOME\jmods;mods"
jlink --module-path $modulePath --add-modules launcher.app --launcher catalog=launcher.app/com.acme.launcher.Main --output image
~~~

The launcher is generated inside `image/bin`. On Windows, you can run:

~~~powershell
.\image\bin\catalog.bat one two
~~~

### 6.4. Creating an Image on Linux or macOS

On operating systems that use a colon to separate module path entries:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" --add-modules launcher.app --launcher catalog=launcher.app/com.acme.launcher.Main --output image
~~~

Run the launcher:

~~~bash
./image/bin/catalog one two
~~~

The launcher uses the runtime bundled with the image. If you need a runtime image for a specific Java version, use `jlink` and platform modules from that exact target JDK.

### 6.5. Image Optimization Options

Some `jlink` options:

- `--strip-debug` removes debug information.
- `--no-header-files` removes header files.
- `--no-man-pages` removes man pages.
- `--compress=2` enables a supported compression level.
- `--list-plugins` displays `jlink` plugins available in the JDK.

Enable options only after verifying distribution needs and diagnostic requirements. Do not strip data needed for troubleshooting workflows.

## 7. Packaging with jpackage

### 7.1. Role of jpackage

`jpackage` creates distribution packages for Java applications. The tool can produce an application image or an installer suited to the platform. For modular applications, supply the module path and module/main class.

An app image typically contains the launcher, application, and required runtime. Users can run the launcher without manually writing a `java` command.

### 7.2. Creating an App Image from Modular Modules

When `mods` contains `greeting.api.jar` and `launcher.app.jar`:

~~~bash
jpackage --type app-image --name Catalog --dest packages --module-path mods --module launcher.app/com.acme.launcher.Main
~~~

The `packages` directory contains the application image with the corresponding launcher. On Windows, the launcher is typically an EXE file inside the app image directory.

### 7.3. Creating Installers

Depending on the platform and build environment, `jpackage` supports package types such as:

| Platform | Commonly Used Package Types |
| --- | --- |
| Windows | `exe`, `msi` |
| macOS | `dmg`, `pkg` |
| Linux | `deb`, `rpm` |

Example on Windows:

~~~powershell
jpackage --type msi --name Catalog --dest packages --module-path mods --module launcher.app/com.acme.launcher.Main
~~~

Installers can only be built when the packaging tools and build environment satisfy the platform's requirements. Run `jpackage` on the target operating system and verify platform options before release.

### 7.4. Distribution Metadata

`jpackage` provides options to configure the application name, version, vendor, icon, destination directory, and shortcuts. Add only metadata appropriate for the actual release workflow.

If you have already created a custom runtime image with `jlink`, you can design a packaging workflow that uses that runtime image. Ensure the runtime image and application modules are compatible.

## 8. JVM Options and Runtime Configuration

### 8.1. Distinguishing JVM Options and Application Arguments

General syntax:

~~~text
java [JVM options] --module-path <path> --module <module>[/<main-class>] [application arguments]
~~~

JVM options come before the module target. Application arguments come after the module target.

Example:

~~~bash
java -Xms128m -Xmx512m -Dapp.env=production --module-path mods -m launcher.app/com.acme.launcher.Main --port 8080
~~~

- `-Xms128m` and `-Xmx512m` configure the heap.
- `-Dapp.env=production` sets a system property.
- `--module-path` and `-m` select the module.
- `--port 8080` are application arguments.

In Java:

~~~java
String environment = System.getProperty("app.env");
System.out.println("environment=" + environment);
System.out.println("first argument=" + args[0]);
~~~

### 8.2. Diagnosing Module Resolution

When the application fails to launch, use:

~~~bash
java --show-module-resolution --module-path mods -m launcher.app/com.acme.launcher.Main
~~~

Other useful inspection commands:

~~~bash
java --validate-modules --module-path mods
java --list-modules
java --describe-module launcher.app
jar --describe-module --file mods/launcher.app.jar
~~~

- `--show-module-resolution` displays the module resolution process.
- `--validate-modules` validates the module graph on the supplied module path.
- `--list-modules` lists observable runtime modules.
- `--describe-module` displays details for a specific module.
- `jar --describe-module` inspects the descriptor inside a JAR.

### 8.3. Additional Access Options

Options `--add-reads`, `--add-exports`, and `--add-opens` can alter readability, exports, or reflection access for a single run. They are useful for diagnostics or intentional integration with libraries requiring special access.

Do not add these options to hide module design flaws. Fix `module-info.java` or the API design when the application needs legitimate long-term access.

## 9. Launcher Scripts

### 9.1. Windows Script

When distributing modules in a `mods` directory, you can create `run-app.bat`:

~~~bat
@echo off
set "APP_HOME=%~dp0"
java --module-path "%APP_HOME%mods" -m launcher.app/com.acme.launcher.Main %*
~~~

The script uses its own directory to locate the module path. If distributing a custom runtime image, invoke `java.exe` from the runtime bundled in the image.

### 9.2. Linux or macOS Script

You can create `run-app.sh`:

~~~bash
#!/usr/bin/env sh
APP_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec java --module-path "$APP_DIR/mods" -m launcher.app/com.acme.launcher.Main "$@"
~~~

Grant execute permissions:

~~~bash
chmod +x run-app.sh
~~~

Scripts help users run the application with a short command. For broad product distribution, `jlink` or `jpackage` is usually better suited because it packages the runtime and launcher in a standard structure.

## 10. Complete Example: Compiling, Running, JAR, and Runtime Image

This example has two modules: `greeting.api` exports the `Greeter` interface; `launcher.app` requires `greeting.api` and contains the main class.

### 10.1. Source Code

File `src/greeting.api/module-info.java`:

~~~java
module greeting.api {
    exports com.acme.greeting.api;
}
~~~

File `src/greeting.api/com/acme/greeting/api/Greeter.java`:

~~~java
package com.acme.greeting.api;

public interface Greeter {
    String greet(String name);
}
~~~

File `src/launcher.app/module-info.java`:

~~~java
module launcher.app {
    requires greeting.api;
}
~~~

File `src/launcher.app/com/acme/launcher/Main.java`:

~~~java
package com.acme.launcher;

import com.acme.greeting.api.Greeter;

public final class Main {
    public static void main(String[] args) {
        Greeter greeter = name -> "Hello, " + name + "!";

        System.out.println("launcher=modular-app");
        System.out.println("module=" + Main.class.getModule().getName());
        System.out.println("greeting=" + greeter.greet("Ada"));
        System.out.println("args=" + String.join(",", args));
    }
}
~~~

### 10.2. Compiling and Running Exploded Modules

From the directory containing `src`:

~~~bash
javac --release 17 --module-source-path src -d out -m greeting.api,launcher.app
java --module-path out -m launcher.app/com.acme.launcher.Main one two
~~~

Stdout:

~~~text
launcher=modular-app
module=launcher.app
greeting=Hello, Ada!
args=one,two
~~~

### 10.3. Creating Modular JARs and Running

Create the JARs:

~~~bash
jar --create --file mods/greeting.api.jar -C out/greeting.api .
jar --create --file mods/launcher.app.jar --main-class com.acme.launcher.Main -C out/launcher.app .
jar --describe-module --file mods/launcher.app.jar
~~~

Launch the module using the main class stored in metadata:

~~~bash
java --module-path mods -m launcher.app one two
~~~

Stdout matches the exploded modules example:

~~~text
launcher=modular-app
module=launcher.app
greeting=Hello, Ada!
args=one,two
~~~

### 10.4. Creating a Runtime Image

On Windows PowerShell:

~~~powershell
$modulePath = "$env:JAVA_HOME\jmods;mods"
jlink --module-path $modulePath --add-modules launcher.app --launcher catalog=launcher.app/com.acme.launcher.Main --output image
.\image\bin\catalog.bat one two
~~~

Stdout:

~~~text
launcher=modular-app
module=launcher.app
greeting=Hello, Ada!
args=one,two
~~~

The runtime image now contains the runtime and the `catalog` launcher. When distributing the image, users run the launcher inside `image/bin`.

## 11. Common Errors When Launching Modular Applications

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Module not found | Wrong module path or missing module JAR/module directory | Check `--module-path`, module name, and JAR contents |
| `FindException` or `ResolutionException` | Missing dependency or conflicting module graph | Check `requires` and module path with `--show-module-resolution` |
| Main method not found | Wrong main class selected or class lacks proper entry point | Check class name and `public static void main(String[] args)` |
| Cannot determine main class | Module lacks `ModuleMainClass` and command does not specify class | Use `-m module/main.class` or package with `jar --main-class` |
| `NoClassDefFoundError` when using `-jar` | Modular dependency is only on the module path, yet app runs via classpath | Launch using `--module-path` and `-m` |
| `InvalidModuleDescriptorException` | `module-info.class` or descriptor in JAR is invalid | Recompile module and check with `jar --describe-module` |
| `jlink` cannot find module | Missing JDK `jmods` or application modules on module path | Add the proper JDK `jmods` and application module path |
| `jpackage` cannot build installer | Package type or platform tools missing on build machine | Run on the target platform and check package type requirements |

When encountering an error, identify whether the failure occurs at finding modules, resolving dependencies, selecting the main class, or initializing the runtime. Each step has its own inspection method; changing the classpath or adding module permissions does not fix every kind of error.

## 12. Launcher Release Checklist

- [ ] Each module has a valid name and `module-info.java`.
- [ ] The launcher module declares all required `requires`.
- [ ] The main class and `main` method signature are verified.
- [ ] The module path and module name are specified correctly.
- [ ] Application arguments are passed after the module target.
- [ ] The modular JAR has `ModuleMainClass` if omitting the main class name from the command.
- [ ] `-jar` is not used as a substitute for `--module-path` in a modular application.
- [ ] The module graph was verified with `--show-module-resolution` or `--validate-modules`.
- [ ] The runtime image was created from the target JDK using `jlink`.
- [ ] The runtime image launcher runs on the target environment.
- [ ] If using `jpackage`, the package type was verified on the target operating system.
- [ ] Required JVM options and system properties are clearly configured.
- [ ] `add-reads`/`add-exports`/`add-opens` options are used only when there is a specific reason.
- [ ] Tested from the proper working directory and with paths containing spaces.
