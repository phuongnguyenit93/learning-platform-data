# Distinguishing JAR, Runtime Image, Application Image, and Native Installer

When distributing a Java application, four types of artifacts are commonly mentioned: **JAR**, **runtime image**, **application image**, and **native installer**. They are related but solve different needs: a JAR contains the application, a runtime image contains the Java execution environment, an application image combines the application with a runtime and launcher, and a native installer packages the application image in a familiar installation format for the operating system.

Understanding the differences clearly helps you choose the right output for each scenario. If you only need to share a library or Java application for an environment that already has Java, a JAR is usually sufficient. If you want users to run the application without installing Java separately, a bundled runtime is required. If you want a dedicated launcher, an application image fits; if you need installation, shortcuts, and uninstallation integrated with the operating system, create a native installer with `jpackage`.

This lesson belongs to the **jpackage Basics** chapter of the **JAVA_VERSION_JAVA16** module. The concepts are based on the official `jpackage` tool from Java 16 and modern JDK packaging documentation. The focus is on distinguishing the artifacts and how they fit together, rather than relying on internal file structures that may vary across platforms.

## 1. Four Artifacts Solving Four Needs

| Artifact | What Does It Contain? | Bundled Java Runtime? | Primary Purpose |
| --- | --- | :---: | --- |
| JAR | Bytecode, metadata, resources, and possibly dependencies | No | Distributing a Java application or library |
| Runtime image | Java runtime and selected modules | It is the runtime | Providing a Java execution environment |
| Application image | Launcher, application payload, and runtime image | Yes, under typical packaging configuration | Distributing an application as a self-running directory |
| Native installer | Installation package containing the application image and installer metadata | Usually yes, via the application image | Installing, integrating, and uninstalling per OS conventions |

You can visualize the relationships as follows:

```mermaid
flowchart TD
    A["Application JAR or modules"] --> C["jpackage"]
    B["Runtime image from jlink"] --> C
    C --> D["Application image"]
    D --> E["Native installer"]
    F["jpackage invokes jlink automatically if no runtime image is passed"] --> B
```

This is a conceptual flow. When invoking `jpackage` directly to create an installer, the tool can create the runtime and application image in the same run; you are not required to create each step manually.

## 2. JAR: The Artifact Containing the Java Application

A JAR (Java ARchive) is an archive file used to package classes, resources, metadata, and sometimes application dependencies. By itself, a JAR is not a Java runtime and does not provide a JVM to execute bytecode.

A simple application JAR might have the structure:

```text
hello-app.jar
  META-INF/
    MANIFEST.MF
  com/
    example/
      Main.class
  config/
    application.properties
```

If the manifest declares `Main-Class`, the JAR can be run with:

```bash
java -jar hello-app.jar
```

That command requires a compatible Java runtime on the host machine. If the JAR does not have a `Main-Class`, or if the application needs external dependencies that have not been placed on the classpath/module path, it cannot be assumed to run simply with `java -jar`.

A JAR can be:

- **Library JAR:** provides classes and resources for another application to use.
- **Executable JAR:** has an application entry point, typically declared via `Main-Class` in the manifest.
- **Modular JAR:** includes `module-info.class` and is used as a module on the module path.
- **Fat/shaded JAR (JAR with bundled dependencies):** packages additional required libraries depending on the project's build setup.

The advantages of a JAR are compactness, easy storage, and high portability across compatible Java environments. Its limitation is that the recipient must prepare the runtime, dependencies, and appropriate launch command themselves.

## 3. Runtime Image: A Java Execution Environment with Selected Modules

A runtime image is a directory tree containing a Java runtime and the modules required to run an application. The `jlink` tool creates a runtime image from JDK modules:

```bash
jlink --add-modules java.base,java.logging --output build/runtime
```

A runtime image does not contain the application JAR. It only provides the execution environment; to run an application, you still must supply the application JAR or modules in the launch command.

Example on Windows:

```powershell
build\runtime\bin\java.exe -jar hello-app.jar
```

On Linux or macOS:

```bash
build/runtime/bin/java -jar hello-app.jar
```

A runtime image is usually smaller than a full JDK because it contains only the selected modules and required runtime components. A runtime image created by `jlink` does not by default include `javac`, `javadoc`, `jshell`, or the full suite of development tools. It should not be treated as a JDK replacement for a build environment.

### Is a Runtime Image Platform-Dependent?

Yes. A runtime image is created for a specific operating system and architecture. A runtime image built on Windows x64 is not a runtime image you can take and run as-is on macOS ARM64.

A runtime image can be reused across multiple applications if those applications are compatible with the same runtime and set of modules. This is a useful choice when a development team wants to manage a shared runtime, control included modules, or standardize on a specific Java version.

### How Does `jpackage` Create a Runtime?

If `--runtime-image` is not passed, `jpackage` invokes `jlink` to create a runtime for the application. For modular applications, the runtime is built from the main module and its transitive dependencies. For non-modular applications consisting of JARs, `jpackage` uses the default set of JDK modules for classpath applications, which may not be as small as a runtime optimized from an explicit module graph.

You can add modules using `--add-modules`. If you have already created a runtime yourself with `jlink`, pass it to `jpackage` via `--runtime-image`.

## 4. Application Image: Application Together with Launcher and Runtime

An application image is the application directory generated by `jpackage`. It combines:

- A launcher to start the application.
- The application payload, such as JARs, modules, configuration, and resources.
- A Java runtime image.
- Necessary launcher configuration and metadata.

Example creating an application image from an executable JAR:

```bash
jpackage --type app-image --name Notes --input build/input --main-jar notes.jar --main-class com.example.Main --dest build/dist
```

The `build/input` directory contains `notes.jar` and the application files to be packaged. The application image is created inside the destination directory under the application name.

After creation, run the launcher generated by `jpackage`. The launcher path varies by platform; for example, on Windows there is typically an `.exe` file, on Linux there is a launcher inside the `bin` directory, and macOS uses a `.app` application bundle.

An application image can be tested before creating an installer. You can also distribute the application image as a directory or an archive appropriate for the target operating system. Users run the launcher from the image without needing to install a separate Java runtime.

However, an application image is not a native installer:

- It does not perform an operating system installation process on its own.
- It does not automatically register shortcuts, menus, file associations, or an uninstallation workflow like an installer does.
- It remains tied to the platform and architecture it was packaged for.

Do not rely on the names or locations of all internal files inside an application image. JDK documentation considers parts of the image layout to be implementation details subject to change; launch via the generated launcher and use the public options of `jpackage`.

## 5. Native Installer: Operating System Installation Package

A native installer is an installation package in a format recognized by the corresponding operating system or package ecosystem. `jpackage` can create an installer from an application and runtime, or from an existing application image.

Common formats:

| Platform | Installer/Package Format |
| --- | --- |
| Windows | `msi`, `exe` |
| macOS | `pkg`, `dmg` (`dmg` can contain a `.app` application bundle) |
| Linux | `deb`, `rpm` |

Native installers generally provide a familiar installation and uninstallation experience. Depending on the platform and packaging options, you can configure the installation directory, shortcuts, menus, file associations, publisher metadata, and package signing.

Example creating an MSI from an application image on Windows:

```powershell
jpackage --type msi --name Notes --app-image build\dist\Notes --dest build\installers --app-version 1.0.0
```

Here, `--app-image` specifies an application image that has already been built and tested. `jpackage` packages that image into an MSI.

A native installer does not mean compiling Java code into native machine code. The application still runs on the bundled Java runtime; the installer simply provides a distribution and installation format suitable for the operating system.

## 6. Detailed Comparison Across the Application Lifecycle

| Criterion | JAR | Runtime Image | Application Image | Native Installer |
| --- | --- | --- | --- | --- |
| Contains application bytecode | Yes | No | Yes, in payload | Yes, via the application image |
| Contains Java runtime | No | Yes | Yes under typical configuration | Usually yes via the application image |
| Has dedicated launcher | Not by default | Has runtime's `java` command | Has application launcher | Installs launcher from the application image |
| Requires separate Java installed on user's machine | Yes, if distributing only the JAR | No separate JDK needed to run the runtime image, but still needs the application | No separate runtime needed | No separate runtime needed if runtime is bundled |
| Has OS install/uninstall workflow | No | No | No | Yes, per package format |
| Portable across OSes | High at the bytecode level, if runtime is compatible | No | No | No |
| Use when | Releasing a library or app for an existing Java environment | Managing a custom runtime or sharing a runtime | Releasing an app as a self-running directory | Distributing an app via an installer |

Note: a runtime image can run multiple applications by passing the corresponding JAR/module to the `java` command inside the image. It does not inherently contain those applications.

## 7. From JAR to Application Image

For non-modular applications, you can package the JAR directly:

```bash
jpackage --type app-image --name Notes --input build/input --main-jar notes.jar --main-class com.example.Main --dest build/dist
```

In this workflow:

1. `notes.jar` is the application payload.
2. `jpackage` reads the files in `--input`.
3. If `--runtime-image` is not passed, `jpackage` uses `jlink` to create the runtime.
4. The tool generates the launcher and application image.

If the JAR is modular, use `--module-path` and `--module` instead of `--main-jar`:

```bash
jpackage --type app-image --name Notes --module-path build/mods --module com.example.notes/com.example.Main --dest build/dist
```

Do not pass `--main-jar` and `--module` together; these two options represent two different ways of specifying the application entry point.

## 8. From Custom Runtime Image to Application Image

If you want to select runtime modules yourself, create the runtime with `jlink` first:

```powershell
jlink --module-path "$env:JAVA_HOME\jmods;build\mods" --add-modules com.example.notes --output build\runtime
```

Then pass the runtime into `jpackage`:

```powershell
jpackage --type app-image --name Notes --module-path build\mods --module com.example.notes/com.example.Main --runtime-image build\runtime --dest build\dist
```

`--runtime-image` must point to a runtime image already built for the target platform. When a custom runtime is supplied, `jpackage` uses that runtime instead of calling `jlink` to create a new one.

## 9. Creating an Installer Directly vs. via an Application Image

Both workflows are valid:

| Workflow | How It Works | When Appropriate |
| --- | --- | --- |
| Create installer directly | Invoke `jpackage` with JAR/modules and `--type msi`, `--type deb`, etc. | Want fast packaging without modifying an intermediate image |
| Create image then create installer | Run `--type app-image`, test or customize the image, then run with `--app-image` | Want to verify launcher/runtime or add resources before building the installer |

Example creating an installer directly from a JAR on Windows:

```powershell
jpackage --type msi --name Notes --input build\input --main-jar notes.jar --main-class com.example.Main --dest build\installers
```

Example creating an installer from an application image:

```powershell
jpackage --type msi --name Notes --app-image build\dist\Notes --dest build\installers
```

In both cases, the MSI output is an installable package. The difference is that in the second workflow, you can test the application image first and have the opportunity to adjust the image in supported ways.

When using `--app-image`, do not pass `--input`, `--main-jar`, `--module`, or `--runtime-image` again in the same package creation command. Those options belong to the workflow for creating an application image from application and runtime inputs.

## 10. Notes on Runtime Images from JDK 25 Onward

The runtime image generated by `jpackage` is not a full JDK. Oracle documentation notes that this runtime image does not contain debug symbols, typical JDK development commands, man pages, or `src.zip`.

An important change: starting in JDK 25, runtime images created by `jpackage` no longer automatically include service bindings as in earlier releases. If an application relies on providers discovered via `ServiceLoader` and service binding, consider adding `--bind-services` for `jlink`.

Example:

```powershell
jpackage --type app-image --name ServiceApp --input build\input --main-jar service-app.jar --main-class com.example.Main --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" --dest build\dist
```

When setting `--jlink-options` yourself, you must list all default options you want to keep along with `--bind-services`. Only enable service binding when the application requires it; after packaging, test provider loading on the actual runtime.

## 11. Building on the Target Platform

JAR bytecode is highly portable across compatible Java environments. Runtime images, application images, and native installers are tied to the target operating system and architecture.

`jpackage` does not support cross-platform creation of native installers. To release for multiple operating systems, run packaging on each platform:

| Target Release Platform | Package Build Platform |
| --- | --- |
| Windows | Windows |
| macOS | macOS |
| Linux | Linux |

For example, you cannot create a Windows MSI by running `jpackage` on Linux. A cross-platform release pipeline should have separate build jobs for Windows, macOS, and Linux, using the corresponding JDK and system tools.

## 12. Choosing an Artifact by Need

| Need | Suitable Artifact | Reason |
| --- | --- | --- |
| Releasing a Java library for other projects | JAR | Easy to add to dependencies or module path |
| Sending an application to machines with compatible Java installed | Executable JAR | Recipients can run it with `java -jar` |
| Needing a custom runtime for a dedicated environment | Runtime image | Proactive control over modules and runtime version |
| Distributing an app as a self-running directory without requiring users to install Java | Application image | Contains launcher, application, and runtime |
| Wanting OS-integrated installation, shortcuts, and uninstallation | Native installer | Integrates with the platform's packaging mechanism |
| Needing to test runtime/launcher before packaging | Application image | Can be run and tested before building the installer |

Not every application needs all four artifacts released separately. An end-user desktop application typically only needs a native installer or an application image. A Java library usually only needs a JAR. A runtime image is typically an intermediate component or an artifact managed separately when specific operational requirements apply.

## 13. Common Misconceptions

**Assuming a JAR already includes a Java runtime**

A JAR contains the application and resources. The host machine still needs a compatible Java runtime, unless the JAR is placed inside an application image with its own runtime.

**Assuming a runtime image already contains the application**

A runtime image provides the Java execution environment. To run the application, you must pass the JAR or module to the `java` command inside that runtime.

**Assuming an application image is an installer**

An application image is a self-running application directory. A native installer is the installation package in the operating system's format.

**Assuming a native installer turns Java into a native program without a JVM**

An installer packages the application together with a runtime and provides an installation experience. The application still runs on the bundled Java runtime.

**Assuming every artifact works on every operating system**

JARs are portable at the bytecode level. Runtime images, application images, and native installers must be created for the target platform.

**Assuming a runtime image is a full JDK**

A runtime image is created to run applications, not as a development environment. Tools like `javac` and `javadoc` are not present in a typical runtime image generated by `jpackage`.

## 14. Self-Check Exercise

A development team has an application `inventory.jar` and wants to distribute it to Windows users who do not have Java installed. They also want an MSI for installation and uninstallation.

Answer the following:

1. Does `inventory.jar` already contain a Java runtime?
2. If you only have a runtime image, can you run the application without providing the JAR/module?
3. Which artifact contains the launcher, application payload, and runtime?
4. Which artifact provides the Windows installation workflow?
5. Which option lets you create an MSI from a tested application image?
6. If they want to release the same application for macOS, can they reuse the Windows application image directly?

**Answers:**

1. No. A JAR contains application code and resources, not a runtime.
2. No. A runtime image only provides the execution environment; the application is still required.
3. Application image.
4. Native installer, such as MSI.
5. Use `jpackage --type msi --app-image <application-image>`.
6. No. A separate application image and package must be built on macOS.

## Key Takeaways

**A JAR contains the application; a runtime image contains the Java environment; an application image combines the application, launcher, and runtime; a native installer packages the application image in the operating system's installation format.** `jpackage` can create an application image or installer directly, and uses `jlink` to build a runtime if you do not supply `--runtime-image`. Choose the artifact based on how users will run or install the application, test on the target platform, and manage updates to the bundled runtime.

## References

- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 25 — Image and Runtime Modifications](https://docs.oracle.com/en/java/javase/25/jpackage/image-and-runtime-modifications.html)
- [Oracle Java SE API — jlink Tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
