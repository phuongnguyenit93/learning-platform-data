# Creating a Separate Runtime with jlink and Passing --runtime-image to jpackage

## 1. When Should You Separate Runtime Creation from Packaging?

`jpackage` can invoke `jlink` automatically to create a runtime image while packaging an application. That approach works well for many standard applications. However, there are cases where you should create a separate runtime beforehand:

- You need precise control over which modules are included in the runtime.
- You want to inspect and test the runtime image independently before packaging.
- You need to use specific `jlink` options, such as `--bind-services`.
- Multiple applications need to use the same standardized runtime configuration.
- You want to decouple the JDK version that builds the runtime from the JDK version running the packaging tool.

The workflow has two clear stages:

1. Use `jlink` to create a runtime image from the required modules.
2. Pass the runtime image directory to `jpackage` via `--runtime-image` so the tool copies that runtime into the application image.

When `--runtime-image` is passed, `jpackage` does not invoke `jlink` to create a new runtime. It uses the provided runtime image. This is a key point for controlling deployment outputs.

## 2. Distinguishing Runtime Image and Application Image

The two image types have different contents and purposes:

| Component | Contents | Creation tool |
| --- | --- | --- |
| Runtime image | Java runtime and selected modules together with their dependencies | `jlink` |
| Application image | Application, launcher, resources, and bundled runtime | `jpackage` |
| Native installer | Platform-specific installer, created from an application image or packaging configuration | `jpackage` |

A runtime image can run the `java` command, but it is not yet a complete application package. An application image provides the launcher and deployment layout for users to start the application. An installer adds OS-specific installation, uninstallation, and integration.

## 3. Preparing a Modular Application

This example uses a notes application with the main module `com.example.notes`:

~~~text
src/
  com.example.notes/
    module-info.java
    com/
      example/
        notes/
          Main.java
~~~

Contents of `module-info.java`:

~~~java
module com.example.notes {
    requires java.logging;
}
~~~

Contents of `Main.java`:

~~~java
package com.example.notes;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName())
                .info("Notes application started");
    }
}
~~~

The module descriptor declares `requires java.logging`, so the logging module and its transitive dependencies are resolved when linking the runtime.

Compile the module:

~~~powershell
javac --module-source-path src -d mods -m com.example.notes
~~~

After this step, the `mods` directory contains the compiled module. For real projects, place the application's named module dependencies on the corresponding module path.

## 4. Creating a Runtime Image with jlink

On Windows, you can use the command:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.example.notes --strip-debug --no-header-files --no-man-pages --output build\runtime
~~~

Explanation:

- `--module-path` specifies where to find JDK modules and application modules.
- `--add-modules com.example.notes` selects the application module as the root module.
- `jlink` automatically resolves dependencies declared via `requires`.
- `--strip-debug` removes debug information not needed for a typical distributed runtime.
- `--no-header-files` and `--no-man-pages` omit native headers and man pages not needed for an application runtime.
- `--output build\runtime` specifies the output runtime image directory.

The output directory must be a new path or an empty directory as required by `jlink`. The module path uses a semicolon on Windows; on Linux and macOS, the separator is usually a colon.

If the application loads modules via configuration or reflection, add the necessary named modules to `--add-modules` after identifying the actual modules. If the application uses service providers, consider `--bind-services`:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods;plugins" --add-modules com.example.notes,com.example.notes.plugin.csv --bind-services --strip-debug --no-header-files --no-man-pages --output build\runtime
~~~

Use `--bind-services` only when the application relies on service binding. It instructs `jlink` to link matching provider modules along the service graph; it does not replace adding plugin modules loaded by class name from configuration.

## 5. Verifying the Runtime Image Before Packaging

Before using the runtime image, verify that the runtime was created properly:

~~~powershell
.\build\runtime\bin\java.exe --version
.\build\runtime\bin\java.exe --list-modules
~~~

For the modular example, run the main module directly using the `java` binary inside the runtime image:

~~~powershell
.\build\runtime\bin\java.exe -m com.example.notes/com.example.notes.Main
~~~

The application must run with the runtime image without relying on a full JDK on the build machine. If a module or dependency is missing, resolve it at the runtime creation step and re-run the checks.

`--list-modules` confirms that modules are present in the runtime image. It does not replace functional testing: dependencies loaded via reflection, external configuration, plugins, or JNI still need to be exercised in tests.

## 6. Passing the Runtime Image to jpackage

After the runtime image passes verification, create the application image:

~~~powershell
jpackage --type app-image --name NotesApp --module-path mods --module com.example.notes/com.example.notes.Main --runtime-image build\runtime --dest dist
~~~

Important options:

- `--type app-image` requests creating a directly runnable application directory.
- `--name NotesApp` sets the application and launcher name.
- `--module-path mods` helps `jpackage` find the application module.
- `--module com.example.notes/com.example.notes.Main` specifies the main module and main class.
- `--runtime-image build\runtime` specifies the runtime image created by `jlink`.
- `--dest dist` sets the destination directory for the application image.

`jpackage` copies the specified runtime image into the application image. It does not recreate the runtime and does not automatically add missing modules to the existing image. Therefore, any changes to root modules or service binding must be performed at the `jlink` step, followed by regenerating the runtime image.

## 7. Packaging Non-Modular Applications

Classpath applications can also use a separate runtime image. The difference is that `jlink` creates a runtime containing only the required JDK modules; the application JAR and third-party libraries are still packaged separately by `jpackage`.

Suppose the directory structure is:

~~~text
input/
  app.jar
  lib/
    database-driver.jar
    report-library.jar
~~~

Use `jdeps` to generate the initial JDK module list:

~~~powershell
$modules = (jdeps --print-module-deps --recursive --class-path "input\lib\*" input\app.jar).Trim()
~~~

Review the value of `$modules` before using it. If the analysis command reports missing dependencies or fails to return a valid list, fix the classpath and resolve dependencies first.

Create the runtime:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods" --add-modules $modules --strip-debug --no-header-files --no-man-pages --output build\runtime
~~~

Package the application together with the runtime:

~~~powershell
jpackage --type app-image --name LegacyTool --input input --main-jar app.jar --main-class com.example.tool.Main --runtime-image build\runtime --dest dist
~~~

`--input` specifies the directory containing JARs and resources. `--main-jar` is the relative path to the main JAR inside the input directory. The JARs in `input\lib` are placed into the payload; the launcher and classpath configuration must ensure the application can find them.

For classpath applications, the runtime image does not contain `app.jar` or third-party JARs just because they appear on the classpath. They reside in the application image created by `jpackage`.

## 8. Testing the Application Image

After `jpackage` completes, run the launcher created inside the application image on the build operating system itself. Verify the following:

- The launcher starts up and uses the bundled runtime.
- Required JDK modules are present.
- The main module, classpath JARs, and application resources are found.
- Reflection, plugin, and service provider configurations work.
- Data files are written to an appropriate data directory, not into the runtime directory.
- The application works on a test machine with no separate JDK installed.

Do not simply run the application using `java` on a development machine and conclude the package is correct. The launcher in the application image may have different paths, classpath, or Java options than a manual command invocation.

## 9. Creating a Native Installer from a Tested Application Image

Once the application image runs properly, you can create an installer from that image. For example, on Windows:

~~~powershell
jpackage --type msi --name NotesApp --app-image dist\NotesApp --dest installers
~~~

When packaging from an existing application image, use `--app-image`. You do not need to pass `--runtime-image` again because the runtime is already inside the application image.

Installer formats depend on the operating system:

| Build platform | Some supported formats |
| --- | --- |
| Windows | `msi`, `exe` |
| Linux | `deb`, `rpm` |
| macOS | `pkg`, `dmg` |

`jpackage` does not support creating a native installer for a different operating system from the current build machine. Create the runtime image and application image on each target platform/architecture, and test the corresponding installer.

## 10. JDK Versions of jlink and jpackage

A runtime image is created from the modules of the JDK supplied to `jlink`. Therefore, the runtime version is determined by the JDK used to build the image, not by the application's source or target level.

`jpackage` can accept a pre-built runtime image even if that runtime was created with a different JDK than the one running the packaging tool. This is useful when you need to keep the runtime on a chosen version while using a newer packaging tool.

However, choose a runtime still supported by its vendor and compatible with the application's dependencies. Java 16 is a non-LTS release and has reached end of support; do not choose a Java 16 runtime for a new production system simply because the application was compiled or developed starting with Java 16.

Use the `jlink` tool matching the target runtime, then test the application image with that exact runtime. Using a newer `jpackage` to package a pre-built runtime image does not replace compatibility testing.

## 11. Common Issues

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `jlink` reports module not found | Wrong module name or module path missing dependency | Check module descriptors, module path, and root modules |
| Runtime works on build machine but fails on clean machine | Build machine has a full JDK or dependencies outside the image | Run tests using the runtime image in a clean environment |
| `ClassNotFoundException` during reflection | Module or JAR chosen from configuration was not packaged | Add named module in `jlink` step or JAR to application payload |
| `ServiceLoader` does not find provider | Provider was not linked into runtime image | Check `uses`/`provides` and consider `--bind-services` |
| Application image cannot find resources | Resource path depends on the build machine's working directory | Package resources and use paths relative to application location |
| Installer does not run on another OS | Runtime image and installer are tied to the build platform | Build and test separately for each OS/architecture |

## 12. Recommended Deployment Workflow

1. Determine whether the application is modular or classpath-based, along with the main module and dependencies.
2. Use `jdeps` and inspect configuration to compile the list of required modules.
3. Create the runtime image with `jlink`; add dynamic modules and service binding as needed.
4. Verify the runtime with `--version`, `--list-modules`, and a test run of the application.
5. Pass the runtime image to `jpackage --runtime-image` to create the application image.
6. Test the launcher in a clean environment across critical business flows.
7. Create the native installer from the tested application image on the target platform.

**Remember:** Creating a separate runtime gives control over modules, linking options, and the distributed Java version. `jlink` creates the runtime image; `jpackage --runtime-image` copies that image into the application image without invoking `jlink` again. Inspect the runtime independently, then test both the launcher and the installer on the right platform before releasing.

## Official References

- [The jpackage Command — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html)
- [Image and Runtime Modifications — JDK 25](https://docs.oracle.com/en/java/javase/25/jpackage/image-and-runtime-modifications.html)
- [The jlink Command — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
