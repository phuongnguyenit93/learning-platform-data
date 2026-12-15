# Creating an Application Image with --type app-image to Test the Launcher

`jpackage` can create an **application image** using the `--type app-image` option. This is a directory or application bundle containing the launcher, application payload, and bundled Java runtime. You can run the launcher directly to test the application in an environment close to how users will run it, before building a native installer.

An application image works for both non-modular applications using the classpath and modular applications using the module path. When creating the image, `jpackage` builds a runtime using `jlink` unless you pass a pre-built `--runtime-image`. Thus, the launcher in the image can start the application using the bundled runtime without requiring users to install a separate JDK.

This lesson belongs to the **jpackage Basics** chapter of the **JAVA_VERSION_JAVA16** module. `jpackage` became an official packaging tool in Java 16 and `--type app-image` remains the standard way to test and distribute self-contained Java applications on modern JDKs. The focus is on testing the actual packaged launcher and runtime, not merely confirming that the image creation command exited cleanly.

## 1. What Is an Application Image?

An application image is the directory/bundle output that `jpackage` generates for an application. It typically consists of:

- The application's own launcher for users to run.
- The application's JARs or modules together with resources and dependencies.
- The Java runtime image created or supplied for the application.
- Required launcher configuration and metadata.

An application image is not a native installer. It does not install the application into the operating system, create an uninstallation workflow, or register shortcuts via the platform's packaging mechanism. You can run the image directly, archive/distribute the image appropriately for the OS, or use the image as input to build an installer later.

Workflow diagram:

```mermaid
flowchart TD
    A["Built JAR or module"] --> B["jpackage --type app-image"]
    C["Runtime image or jlink"] --> B
    B --> D["Application image"]
    D --> E["Run launcher"]
    E --> F["Verify runtime, dependencies, resources, and config"]
    F --> G{"Tests pass?"}
    G -->|Yes| H["Build native installer if needed"]
    G -->|No| I["Fix build or configuration and regenerate image"]
    I --> B
```

## 2. Preparing Inputs

Before creating the image, the application must be built. For non-modular applications, prepare a staging directory containing the main JAR, runtime dependencies, and required external resources:

```text
build/
  jpackage-input/
    inventory.jar
    jackson-core.jar
    jackson-databind.jar
    config/
      defaults.properties
```

For classpath applications, `--input` points to the staging directory, `--main-jar` selects the main JAR, and `--main-class` can specify the main class. For modular applications, prepare built modules on the module path and use `--module-path` along with `--module`.

Pre-checks:

- Main JAR or main module built successfully.
- Runtime dependencies are complete.
- Resources outside the JAR are placed in the payload and the application knows how to read them.
- No test dependencies, logs, temporary files, or secrets exist in staging.
- Native libraries, if any, match the target OS and architecture.

`jpackage` does not replace Maven, Gradle, or `javac`; it packages already-prepared artifacts.

## 3. Creating an Application Image for a Classpath Application

Suppose `build\jpackage-input` already contains `inventory.jar` and dependency JARs. In Windows PowerShell:

```powershell
jpackage --type app-image --name Inventory --input build\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --app-version 1.0.0 --dest build\packages
```

Meaning:

| Option | Meaning |
| --- | --- |
| `--type app-image` | Request creation of an application image |
| `--name Inventory` | Application and launcher name |
| `--input` | Directory containing main JAR, dependencies, and resources |
| `--main-jar inventory.jar` | Main JAR, relative path from input |
| `--main-class` | Main class of the application |
| `--app-version 1.0.0` | Application version metadata |
| `--dest build\packages` | Directory receiving the image |

If the main JAR's manifest already has a valid `Main-Class`, `--main-class` can be omitted. For modular applications, replace the `--input`/`--main-jar`/`--main-class` group with `--module-path` and `--module`.

## 4. Creating an Application Image for a Modular Application

Suppose modules have been built into `build\mods` and the main module is `com.example.inventory`:

```powershell
jpackage --type app-image --name Inventory --module-path build\mods --module com.example.inventory/com.example.inventory.Main --app-version 1.0.0 --dest build\packages
```

`jpackage` uses the main module and dependency graph to generate the runtime image. If a custom runtime pre-built with `jlink` is needed, pass its path via `--runtime-image`. The runtime image must be compatible with the operating system and architecture of the application image.

Both classpath and modular packaging methods can produce an application image; the difference lies in how the application is supplied and how the entry point is specified.

## 5. Finding the Generated Launcher

The launcher name and location depend on the operating system:

| Platform | Typical Launcher |
| --- | --- |
| Windows | `<dest>\<name>\<name>.exe` |
| Linux | `<dest>/<name>/bin/<name>` |
| macOS | Application bundle `<dest>/<name>.app` |

Example on Windows:

```powershell
Get-ChildItem -LiteralPath "build\packages\Inventory" -Recurse -File
```

Run the launcher:

```powershell
& "build\packages\Inventory\Inventory.exe"
```

Example on Linux:

```bash
./build/packages/Inventory/bin/Inventory
```

Example on macOS, opening the application bundle:

```bash
open build/packages/Inventory.app
```

If you need to inspect the launcher executable on macOS from a terminal, you can invoke the application bundle via the bundle launcher mechanism. Do not hardcode paths to internal files inside the bundle in business scripts; use the bundle and launcher created by `jpackage`.

The paths above represent the typical application image layout. When changing the application name, OS, or JDK, inspect the actual output in the `--dest` directory before writing automation scripts.

## 6. Running the Launcher from a Terminal to Observe Errors

For CLI applications or applications with console output, running the launcher from a terminal lets you observe stdout, stderr, and the exit code. In PowerShell:

```powershell
& "build\packages\Inventory\Inventory.exe" --profile test
$LASTEXITCODE
```

On Linux:

```bash
./build/packages/Inventory/bin/Inventory --profile test
printf 'exit code: %s\n' "$?"
```

For GUI applications, windows may not show startup errors on the terminal. Use application logging, log files in an appropriate data location, and application error reporting to verify behavior. `jpackage`'s `--verbose` option displays detailed logs during **image creation**, not runtime logging for the application afterward.

## 7. Testing the Bundled Runtime

A primary benefit of an application image is that the runtime is packaged with the application. To confirm the application does not depend on externally installed Java:

1. Verify that the generated image includes a bundled runtime image per the packaging configuration.
2. Copy the image to a clean test machine or VM with the same OS/architecture.
3. Test on a machine without a separate JDK/JRE installed.
4. Launch via the launcher inside the image, not by running `java -jar` from a terminal.
5. Verify startup behavior and features using JDK dependencies.

Do not simply remove Java from `PATH` on the development machine and conclude that standalone execution is verified. A development machine may still have runtimes at other paths or pre-installed native components. A clean VM/machine is a far more reliable test.

The runtime image is a runtime for running the application, not a full JDK. Users do not need `javac` to run the application image; the development team still needs a JDK to build and package.

## 8. Testing Arguments and JVM Options

The launcher can accept arguments when users start it. `--arguments` sets default arguments passed to the application; users can also pass arguments at launch time. `--java-options` configures the JVM, such as heap settings or system properties.

Example creating an image with JVM options and default arguments:

```powershell
jpackage --type app-image --name Inventory --input build\jpackage-input --main-jar inventory.jar --main-class com.example.inventory.Main --java-options "-Xms128m" --java-options "-Xmx512m" --arguments "--profile production" --dest build\packages
```

Test at least these cases:

- Launching without arguments.
- Launching with different command-line arguments.
- System property values are read properly by the application.
- Heap and JVM options match the expected environment.
- Clear error messages when arguments are invalid.

Do not place passwords, tokens, or private keys in `--arguments` or `--java-options` because launcher configuration and packages can be inspected by others.

## 9. Testing Resources, Configuration, and Working Directory

Applications are often launched from a shortcut, menu, or by double-clicking the launcher. In those cases, the working directory may differ from the installation directory.

Test these scenarios:

1. Running the launcher when the working directory is a different folder.
2. Reading resources packaged inside the JAR.
3. Reading configuration files outside the JAR using an explicitly defined path.
4. Writing logs, caches, and user data to an OS-appropriate data directory.
5. Launching the image from a path containing spaces or Unicode characters.

Do not write mutable data to the installation directory if the application does not have write permissions there. Separate editable configuration files and user data from the immutable application payload.

## 10. Testing Dependencies and Native Libraries

After starting the launcher, test features that use:

- Third-party libraries and runtime dependencies.
- JDBC drivers or dynamically loaded providers.
- `ServiceLoader` and service providers.
- JNI or native libraries such as `.dll`, `.so`, `.dylib`.
- Configuration files, certificates, and external resources outside the JAR.

For applications using `ServiceLoader`, note the change from JDK 25 onward: runtime images created by `jpackage` no longer automatically include service bindings as in earlier releases. If the application needs providers discovered via service binding, consider `--bind-services` through `--jlink-options` and retest on the image.

Native libraries must match the OS, CPU architecture, and ABI. A Windows application image cannot replace a Linux or macOS image; build separate images on each target platform.

## 11. Testing Image Portability

An application image can usually be copied as a directory or bundle on a compatible platform. To catch errors caused by hardcoded absolute paths:

- Copy the image to a different directory.
- Place the image in a path containing spaces.
- Run from a different working directory.
- Check whether the application finds its resources and runtime properly.
- Check that configuration files and user data still reside in the expected locations.

Do not arbitrarily edit internal files of the application image. If you need to change the launcher, JVM options, or resources, prefer public `jpackage` options and regenerate the image for reproducible results.

## 12. Creating an Installer from a Tested Application Image

Once the application image works properly, you can create a native installer from the image using `--app-image`. Example creating an MSI on Windows:

```powershell
jpackage --type msi --name Inventory --app-image build\packages\Inventory --app-version 1.0.0 --dest build\installers
```

`--app-image` accepts a previously built application image. When using this option, do not pass `--input`, `--main-jar`, `--module`, or `--runtime-image` again in the same installer creation command.

Native installers must be built on the target OS. For example, build MSI on Windows, PKG/DMG on macOS, and DEB/RPM on Linux. After creating the installer, still install it on a test machine to verify installation, the installed launcher, and uninstallation.

## 13. Common Errors When Testing the Launcher

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Launcher fails to start | Wrong main class/module, missing dependency, or runtime error | Run launcher from terminal, inspect logs, and check inputs |
| Runs on build machine but fails on clean machine | App relies on Java or external libraries installed on the build machine | Test image on a clean VM and check dependencies |
| Resource not found | Code relies on working directory or unstable relative paths | Package resource inside JAR or resolve external path explicitly |
| Cannot write logs/data | App writes to a non-writable installation directory | Move mutable data to the user data directory |
| Missing service provider | Runtime lacks service bindings | Check module `uses`/`provides` and consider `--bind-services` |
| Native library load failure | Binary built for wrong OS/CPU or missing system library | Build separate image per target and check native dependencies |
| Fails when launched from shortcut | Working directory or launcher arguments differ from terminal execution | Test using the exact user launch method |
| Installer finishes but installed app fails | Only tested the image, not the installed package | Install on a clean machine and run the launcher from the install path |

## 14. Application Image Testing Checklist

- [ ] `jpackage --type app-image` completes and writes output to the right `--dest`.
- [ ] Launcher has the expected name and runs on the target OS.
- [ ] Application starts using the bundled runtime.
- [ ] Tested on a clean VM/machine without a separate JDK/JRE installed.
- [ ] Dependencies, resources, and configuration load properly.
- [ ] Application arguments and JVM options behave as expected.
- [ ] Logging, caches, and user data write to locations with proper permissions.
- [ ] Native libraries and service providers work properly.
- [ ] Image runs when moved to another directory.
- [ ] If creating an installer, the installed package is tested on a clean machine.

## Key Takeaways

**`--type app-image` creates an application image with a launcher, application payload, and bundled runtime so you can test before releasing.** Build the image for the target OS/architecture, locate the actual launcher, run it using the image's runtime, and test on a clean machine without separate Java installed. Verify dependencies, resources, working directory behavior, arguments, JVM options, native libraries, and data write permissions. Once the image passes verification, create an installer from it with `--app-image` and retest the installed package.

## References

- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Oracle Java SE 26 — Support Application Requirements](https://docs.oracle.com/en/java/javase/26/jpackage/support-application-features.html)
- [Oracle Java SE 26 — Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/26/jpackage/image-and-runtime-modifications.html)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
