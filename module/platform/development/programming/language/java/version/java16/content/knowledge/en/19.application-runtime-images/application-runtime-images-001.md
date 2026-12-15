# Relationship Between jpackage and jlink When Creating a Bundled Runtime

## 1. Two Tools Solving Two Parts of the Deployment Process

When distributing a Java application to user machines, two tasks are commonly needed: creating a Java runtime that contains only the required modules, and packaging the application together with that runtime into a standalone runnable directory or an OS-specific installer.

`jlink` and `jpackage` work together to address these two tasks:

- **`jlink`** creates a custom *runtime image* from JDK modules and application modules. The runtime image contains the Java runtime along with the selected modules and required dependencies.
- **`jpackage`** packages the application into an application image or a native installer. The package can include a runtime image so users can run the application without installing a separate JDK themselves.

`jlink` focuses on the runtime contents. `jpackage` focuses on the application distribution structure and format. The two tools do not replace each other; `jpackage` can use a runtime created by `jlink`.

`jlink` was introduced in the JDK in Java 9. `jpackage` was standardized as an official tool in JDK 16 (JEP 392), following earlier incubator stages. Both remain current deployment tools in modern JDKs.

## 2. Packaging Flow: jpackage Can Invoke jlink

When the `--runtime-image` option is not passed, `jpackage` creates a runtime image itself by invoking `jlink`. Therefore, for a modular application, a single `jpackage` command can perform both runtime creation and packaging:

~~~text
Application modules + required JDK modules
                 |
                 v
        jpackage invokes jlink
                 |
                 v
       Custom runtime image
                 |
                 v
  jpackage adds launcher, application,
  resources, and packaging metadata
                 |
                 v
     Application image / installer
~~~

If a runtime image has already been created and tested separately, its path can be passed using `--runtime-image`. In that case, `jpackage` uses the existing runtime image instead of creating a new runtime:

~~~text
Application modules + JDK modules
          |
          v
         jlink
          |
          v
  Pre-built runtime image
          |
          +-------------------+
                              |
Application + resources ------+--> jpackage
                              |
                              v
                 Application image / installer
~~~

The decision point is:

| How `jpackage` is run | Who creates the runtime image? | When it fits |
| --- | --- | --- |
| Without `--runtime-image` | `jpackage` invokes `jlink` | The application has a clear module configuration and a single packaging command is desired |
| With `--runtime-image <path>` | You create it beforehand, usually with `jlink` | You need to control, inspect, or reuse a pre-prepared runtime image |

## 3. What Does a jlink-Created Runtime Image Contain?

`jlink` takes modules from the module path, starting from the root modules specified via `--add-modules`, and resolves the required module dependencies. The result is a runtime image directory capable of running Java on the corresponding platform.

For example, a modular application has the module descriptor:

~~~java
module com.example.inventory {
    requires java.sql;
}
~~~

Assuming the application module has been compiled into the `mods` directory, a runtime image can be created:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.inventory --strip-debug --no-header-files --no-man-pages --output build\runtime
~~~

In this example:

- `$env:JAVA_HOME\jmods` provides the system modules of the JDK in use.
- `mods` contains the application module and the application modules it depends on.
- `--add-modules com.example.inventory` selects the application module as the root module.
- `requires java.sql` causes the `java.sql` module and its required dependencies to be included in the runtime.
- The `--strip-debug`, `--no-header-files`, and `--no-man-pages` options remove debug data, native headers, and man pages not needed for a typical runtime.
- `--output` specifies the runtime image directory.

On Linux and macOS, the separator between entries in the module path is usually a colon (`:`); on Windows, it is a semicolon (`;`). Use the correct separator for the operating system on which you are building.

A runtime image typically has a `bin` directory containing the Java launcher command and a `lib` directory containing runtime components. It is not a full JDK for development: tools such as the `javac` compiler are not included unless you explicitly include the corresponding tool modules.

You can view the modules in the runtime after creation:

~~~powershell
.\build\runtime\bin\java.exe --list-modules
~~~

This command helps confirm that the runtime contains the expected modules. It does not replace testing the actual application.

## 4. jpackage Packages the Application Together with the Runtime

After obtaining a runtime image, `jpackage` creates an application image or a native installer. For the modular application in the example above:

~~~powershell
jpackage --type app-image --name InventoryApp --module-path mods --module com.example.inventory/com.example.inventory.Main --runtime-image build\runtime --dest dist
~~~

Key options:

- `--type app-image` requests creating a directly runnable application directory.
- `--name` sets the application and launcher name.
- `--module-path` helps `jpackage` find the application module to package.
- `--module` specifies the main module and main class.
- `--runtime-image` specifies the runtime image pre-built with `jlink`.
- `--dest` selects the destination directory for the output.

An application image typically contains the launcher, application components, resources, and the bundled runtime directory. Users run the launcher created inside the application image; they do not need to invoke `java -jar` using a separately installed JDK.

If you do not need to build a separate runtime, you can omit `--runtime-image`. `jpackage` will invoke `jlink` to create the runtime during packaging:

~~~powershell
jpackage --type app-image --name InventoryApp --module-path mods --module com.example.inventory/com.example.inventory.Main --dest dist
~~~

If the application needs an additional dynamically loaded module whose `requires` relationship is not expressed in the module graph, you can specify the extra module using `--add-modules` when letting `jpackage` create the runtime. With a pre-built runtime, add that module to the `jlink` command before packaging.

## 5. Distinguishing Application Images from Native Installers

`jpackage` can create an application image directory or an installer in the operating system's native format:

| Output type | Platform examples | Purpose |
| --- | --- | --- |
| `app-image` | Windows, Linux, macOS | Application directory with launcher and bundled runtime |
| `msi` or `exe` | Windows | Windows installer |
| `deb` or `rpm` | Linux | Installer package for the corresponding package managers |
| `dmg` or `pkg` | macOS | macOS disk image or installer package |

Installer types depend on the operating system and packaging tools available on the build machine. Not every output type is supported on every platform.

For example, after testing the application image, you can create a Windows installer:

~~~powershell
jpackage --type msi --name InventoryApp --module-path mods --module com.example.inventory/com.example.inventory.Main --runtime-image build\runtime --dest dist
~~~

On a Windows build machine, `jpackage` produces output in a supported Windows format. To release for macOS or Linux, you must build and test the corresponding package in the target platform's environment.

An application image is not synonymous with an installer. An application image is the packaged application directory; a native installer adds an installation workflow following operating system conventions.

## 6. When Should You Let jpackage Invoke jlink Automatically?

Letting `jpackage` create the runtime automatically is a concise choice when:

- The application is modularized and its module descriptors declare all static dependencies completely.
- A shared runtime image across multiple applications is not needed.
- Additional modules can be declared directly via `jpackage` options.
- The build pipeline wants fewer steps and does not need to inspect the runtime at an independent stage.

The advantage is a shorter configuration and fewer manual steps. `jpackage` orchestrates runtime creation and packaging in the same workflow.

However, you must still verify the actual set of modules. Dependencies loaded via reflection, module names configured in external files, `ServiceLoader`, JNI, or plugin mechanisms may not be fully represented in standard `requires` relationships.

## 7. When Should You Create the Runtime with jlink First?

Creating a separate runtime with `jlink` is useful when:

- You need to inspect and precisely control the set of modules included in the runtime.
- Multiple applications share the same standardized and tested runtime image.
- You want to test the runtime independently before creating an installer.
- The release pipeline needs to store the runtime image as a reusable build artifact.
- You need to apply specific `jlink` options, such as `--bind-services`, or configure module roots explicitly.

After creating the runtime, inspect the modules:

~~~powershell
.\build\runtime\bin\java.exe --list-modules
~~~

Then test-run the application with this runtime before passing its path to `jpackage`. If the application is missing a module, adjust the module roots or service binding configuration when regenerating the runtime.

Creating a separate runtime gives better control, but it also creates an additional build artifact whose version must be managed. Whenever the application or its dependencies change, the corresponding runtime must be re-evaluated.

## 8. Selecting Required Modules and Avoiding Missing-Dependency Runtimes

`jlink` builds a runtime from the module graph. `requires` clauses in module descriptors help identify static dependencies, but not every dependency can be inferred from source code.

Several cases require attention:

- **Reflection:** class or module names loaded from configuration might not appear in static references.
- **Service loading:** applications using `ServiceLoader` may need service-provider modules; consider `--bind-services` when creating the runtime.
- **JNI and native libraries:** native files must be distributed for the right platform and architecture; `jlink` does not automatically convert a native library for one OS into a library usable on another OS.
- **Plugins or dynamically loaded modules:** you must clearly identify which modules must be present in the runtime or deployed through a separate plugin mechanism.

`jdeps` can help analyze static dependencies of the application and libraries. Analysis results cannot replace testing dynamic loading paths, reflection, services, and native libraries.

Do not add large numbers of modules just to vaguely avoid errors. Reproduce the feature to be run, identify the missing module, and add the appropriate root module. Conversely, do not exclude a module solely because a simple test run happens not to exercise it.

For applications using service providers, `jlink`'s `--bind-services` option instructs the tool to link matching service-provider modules into the runtime image. Enable it only when the application needs that mechanism, and still test service discovery at runtime.

## 9. jlink Module Path Limitations

`jlink` works with modules that can be linked into a runtime image, such as JDK modules and application modules with explicit names. A JAR placed only on the classpath or an automatic module cannot be treated as a root module for linking with `jlink`.

For non-modularized dependencies, consider reorganizing them into explicit modules or designing an appropriate packaging approach. `jpackage` supports multiple ways to package Java applications, but that does not mean `jlink` can link every classpath JAR into a module.

Distinguish between the two module paths:

- `jlink`'s `--module-path` locates modules used to build the runtime, typically including the JDK's `jmods` directory and application modules.
- `jpackage`'s `--module-path` helps locate the application modules to package.

The two options share the same name but serve two different steps. When using a pre-built runtime, `jpackage`'s module path still needs to point to the application modules; `--runtime-image` points to the runtime created in the previous step.

## 10. Runtime Images and Application Packages Are Tied to the Target Platform

A runtime image created by `jlink` contains native components of the build platform. Therefore, do not create a runtime on Windows and expect to use that same runtime for Linux or macOS. The CPU architecture must also match the target environment.

A cross-platform release pipeline typically has separate builds for each platform:

1. Build application modules and dependencies for the target platform/JDK version.
2. Use `jlink` to create the runtime image in an appropriate environment, or let `jpackage` create the runtime during the packaging step.
3. Use `jpackage` to create an application image or native installer for that platform.
4. Test on a clean machine with no JDK installed, on the exact supported operating system and architecture.

Use `jlink` and `jpackage` from the same JDK release for a single build pipeline to avoid discrepancies in modules or runtime format. The bundled runtime version must satisfy the bytecode version, APIs, and dependencies used by the application.

## 11. Verification Steps After Packaging

After creating an application image or installer, verify:

- The launcher starts on a test machine that does not have a separate JDK installed.
- The bundled runtime includes all modules needed for key business flows.
- Resources, default configuration files, and dependencies are found from the deployment location.
- Reflection, service loading, plugin, and JNI features work.
- File permissions, writable data directories, and environment variables match the operating system.
- Installation, launching, upgrading, and uninstallation work properly if distributed via an installer.

Do not store user data or frequently changing data inside the runtime image directory. Use the application data directory following operating system conventions so that application updates do not cause data loss.

## 12. How to Choose the Right Workflow

| Need | Recommended workflow |
| --- | --- |
| Want a single command to package a modular application | `jpackage` without passing `--runtime-image` |
| Want to inspect the module set before packaging | `jlink` creates the runtime, then `jpackage --runtime-image` |
| Multiple applications share the same standardized runtime | Build and manage the runtime with `jlink`, then reuse it during packaging |
| Want to create a directly runnable directory | `jpackage --type app-image` |
| Want to create a native installer | `jpackage --type` for the target platform |
| Application has service providers or dynamically loaded modules | Identify additional modules, configure `jlink`, then test the actual runtime |

**Remember:** `jlink` creates a custom runtime image from modules; `jpackage` packages the application and can invoke `jlink` automatically if no runtime image is provided. Use the automated workflow when the configuration is simple; create a separate runtime when control and reuse are needed. Whichever approach you choose, verify dynamically loaded modules, services, native libraries, and test the package on the exact target platform before releasing.
