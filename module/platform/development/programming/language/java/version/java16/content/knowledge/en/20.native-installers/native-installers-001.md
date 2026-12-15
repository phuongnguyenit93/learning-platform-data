# Choosing exe, msi, deb, rpm, dmg, or pkg Format by Platform

Java 16 finalizes the `jpackage` tool, allowing Java applications to be packaged into installers or application images in the operating system's native format. Instead of requiring users to find the JAR themselves, install Java, and run commands, an installer can create a launcher, place the application in the appropriate installation location, and distribute the bundled Java runtime.

The `exe`, `msi`, `deb`, `rpm`, `dmg`, and `pkg` formats serve different operating systems and distribution methods. There is no single format suitable for every platform. You need to choose based on the target operating system, user installation habits, the organization's software management tools, code signing requirements, and how the application is updated.

In the Java 16 module, packaging the JDK and application is an important part of delivering software to users. This lesson focuses on native installer formats that are still used today and how to choose formats using `jpackage`, which was stabilized in Java 16. The examples do not rely on experimental mechanisms or obsolete distribution workflows.

## 1. Format Map by Operating System

| Target Operating System | `jpackage` Format | Primary Role |
|---|---|---|
| Windows | `exe` | Executable installer, usually suitable for direct download and installation. |
| Windows | `msi` | Windows Installer package, suitable for organizational software deployment and management workflows. |
| Debian-based Linux | `deb` | Installation package for Debian, Ubuntu, and compatible distributions. |
| RPM-based Linux | `rpm` | Installation package for Fedora, Red Hat Enterprise Linux, SUSE, and compatible distributions. |
| macOS | `dmg` | Disk image for application distribution, typically allowing users to open the disk image and drag the application into the Applications folder. |
| macOS | `pkg` | macOS Installer package, suitable when a guided installation flow and centralized management are required. |

`jpackage` also has the `app-image` type. This is a packaged application directory, not a native installer. It is useful for testing the application before creating an installer or for distributing through a custom internal workflow.

## 2. Choosing Between EXE and MSI on Windows

### EXE: Executable Installer for End Users

An `.exe` file is an installer program that users can run directly. This is often a convenient choice when releasing an application on a product download page or providing it for users to install themselves on Windows machines.

Choose EXE when:

- Users download the application and run the installer themselves.
- You want a familiar guided installation interface.
- The organization's distribution channel already supports deploying EXE-based installers and has appropriate installation parameter guidelines.

EXE is an executable format. Windows application control policies or organizational security software may require verifying the publisher and digital signature before allowing it to run.

### MSI: Windows Installer Package for Management and Deployment

`.msi` is a Windows Installer package. It is suitable for environments that need to manage installation, uninstallation, and software deployment through device management tools or enterprise software distribution systems.

Choose MSI when:

- IT needs to deploy the application across many Windows machines.
- Management workflows require a Windows Installer package.
- Installation and uninstallation need to integrate with existing software management tools.

MSI does not automatically guarantee that all upgrade policies or user data configurations are correct. You must test how a new version replaces an old version, as well as how shortcuts, data directories, and installation permissions are handled in a real environment.

### Example of Creating EXE or MSI

The following two commands use the same application input; only the output format differs:

```bash
jpackage --type exe \
  --name InventoryApp \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
```

```bash
jpackage --type msi \
  --name InventoryApp \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --dest dist
```

In the example, `--input` specifies the directory containing the JAR and dependency files to package; `--main-jar` identifies the launch JAR; `--main-class` specifies the class with the `main` method; `--dest` specifies the directory receiving the installer. Replace the illustrative values with your project's names and paths.

## 3. Choosing Between DEB and RPM on Linux

Linux has many distributions and package management systems. Choose the format according to the package system supported by the target distribution.

### DEB: Debian, Ubuntu, and Compatible Distributions

`.deb` is the package format of the Debian family. Tools such as `apt` and `dpkg` use this format to install, uninstall, and manage packages.

Choose DEB when the application targets Debian, Ubuntu, or distributions using the Debian package system. When releasing, clearly specify the minimum operating system version and the native libraries the application requires.

Example:

```bash
jpackage --type deb \
  --name InventoryApp \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --linux-package-name inventory-app \
  --linux-deb-maintainer "Example Team <packages@example.com>" \
  --dest dist
```

`--linux-package-name` sets the package name in the Linux system; `--linux-deb-maintainer` declares the package maintainer information. Metadata should reflect the actual release information of the application.

### RPM: Fedora, RHEL, and SUSE

`.rpm` is the package format of the RPM family. Tools such as `rpm`, `dnf`, and `zypper` use this format depending on the distribution.

Choose RPM when the application targets Fedora, Red Hat Enterprise Linux, RHEL-compatible distributions, or SUSE. You need to check the operating system version, CPU architecture, native libraries, and packaging policies of each environment.

Example:

```bash
jpackage --type rpm \
  --name InventoryApp \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --linux-package-name inventory-app \
  --linux-rpm-license-type "Apache-2.0" \
  --dest dist
```

`--linux-rpm-license-type` declares the license type in the RPM package metadata. Use a value that matches the actual license of your application and its bundled components.

### Do Not Treat DEB and RPM as Interchangeable Linux Packages

A `.deb` file does not directly substitute for an `.rpm`, and vice versa. Metadata structure, dependencies, installation scripts, and package management tools differ. If supporting both systems, build and test two separate packages.

Beyond the package format, check the system libraries the application depends on. A package that installs successfully on one distribution does not prove the application runs on every Linux distribution sharing that format.

## 4. Choosing Between DMG and PKG on macOS

### DMG: Distributing Applications via Disk Image

`.dmg` is a macOS disk image. Users open the file to view its contents, usually an application that can be dragged into the Applications folder. This is a familiar distribution method for desktop applications downloaded directly from a website.

Choose DMG when:

- You want to provide a single download file for users to install the application themselves.
- The application has a simple installation process, primarily placing the application bundle into Applications.
- You want to include short instructions or introductory content in the disk image window.

DMG is a distribution container, not the same kind as a macOS Installer package. Users typically open the disk image and perform the installation steps as instructed.

Example:

```bash
jpackage --type dmg \
  --name InventoryApp \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --mac-package-identifier com.example.inventory \
  --dest dist
```

### PKG: macOS Installer Package

`.pkg` is a package that macOS Installer can open and use to execute an installation workflow. This format is suitable when you need a guided installer, an installation location defined by the package, or deployment through a Mac management system.

Choose PKG when:

- The release workflow requires an installer package rather than dragging an application from a disk image.
- The organization needs to deploy the application through a managed installation workflow.
- You need a consistent installation approach with other distributed macOS packages.

Example:

```bash
jpackage --type pkg \
  --name InventoryApp \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --mac-package-identifier com.example.inventory \
  --dest dist
```

`--mac-package-identifier` sets the package identifier in reverse-DNS form. Keep the identifier stable across releases of the same application to support package management and updates.

## 5. Quick Comparison Table

| Format | Platform | Primary Experience | Suitable When |
|---|---|---|---|
| EXE | Windows | Run an executable installer | Distributing directly to users or channels that support EXE. |
| MSI | Windows | Windows Installer manages the package | Centralized deployment and device management. |
| DEB | Debian/Ubuntu and compatible | Install via Debian package system | Releasing for environments using `apt`/`dpkg`. |
| RPM | Fedora/RHEL/SUSE and compatible | Install via RPM package system | Releasing for environments using `dnf`/`rpm`/`zypper`. |
| DMG | macOS | Open disk image and install app | Direct download and manual installation on Mac. |
| PKG | macOS | macOS Installer performs installation | Guided installation or managed deployment. |

## 6. How to Choose by Distribution Channel

Start from the environment where users will install the application:

1. **Personal Windows machines:** choose EXE if users download and run the installer directly; choose MSI if the distribution channel or IT policy requires Windows Installer.
2. **Enterprise Windows machines:** check the organization's software management tools. If standard workflows accept MSI, release MSI and test installation/uninstallation against that policy.
3. **Debian/Ubuntu Linux machines:** build DEB and specify the supported distribution versions.
4. **Fedora/RHEL/SUSE Linux machines:** build RPM and verify dependencies on each target distribution family.
5. **End-user Mac machines:** choose DMG if you want a download-and-drag-to-Applications experience.
6. **Organization-managed Mac machines:** consider PKG if deployment workflows require an Installer package.

If you need to support multiple platforms, publish multiple separate artifacts. For example, a desktop product might provide EXE and MSI for Windows, DEB and RPM for Linux, and DMG and PKG for macOS. Do not ask users to convert formats to share a single file across different operating systems.

## 7. Bundling the Java Runtime with the Application

A native installer can distribute the application together with the Java runtime so users do not have to install a separate JDK. This helps control the runtime version the application uses and reduces differences between machines.

You can create a custom runtime with `jlink`, then pass it to `jpackage` via `--runtime-image`:

```bash
jlink \
  --add-modules java.base,java.desktop,java.logging \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output build/runtime
```

The module list in the example is illustrative only. Identify all modules needed by the application and its dependencies; a real application may require additional modules such as `java.sql`, `java.net.http`, `jdk.crypto.ec`, or others.

Then build the installer and attach the runtime:

```bash
jpackage --type msi \
  --name InventoryApp \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --runtime-image build/runtime \
  --dest dist
```

If you do not provide a runtime image yourself, `jpackage` can generate a runtime image during packaging using the `jlink` tool included with the JDK. For applications that need exact control over the module set, size, and runtime configuration, create and test the runtime image separately before packaging.

Bundling the runtime increases installer size, but ensures the application uses the exact tested runtime. If you do not bundle a runtime, installation documentation must clearly state the compatible Java version users need to prepare. Either way, update the runtime for security patches and re-release the application when necessary.

## 8. Building on the Target Platform

`jpackage` creates native formats based on the running platform. The release workflow needs corresponding build environments:

- Create EXE or MSI on Windows.
- Create DEB or RPM on Linux with the corresponding packaging tools.
- Create DMG or PKG on macOS.

Do not assume you can run a single command on Windows to produce complete macOS or Linux installers. Use build machines or CI runners matching the target operating system. If the application supports multiple CPU architectures, build and test the corresponding artifact for each announced architecture.

Beyond the operating system, align the JDK version used for building, the architecture of the JDK and runtime image, the target machine architecture, and any bundled native libraries. A runtime image built for one operating system or architecture cannot arbitrarily be used for another.

## 9. Code Signing and Operating System Trust

Generating an installer does not mean it is ready for public release. Operating systems have mechanisms to verify the publisher and software origin:

- **Windows:** sign EXE and MSI with an appropriate certificate so users and administrative tools can verify the publisher and reduce unknown-origin warnings. Verify the signature after packaging and before release.
- **macOS:** applications distributed outside the Mac App Store generally require code signing with Developer ID and notarization to satisfy Gatekeeper. Verify both the application inside the bundle and the distribution artifact according to release channel requirements.
- **Linux:** use the verification mechanism of the distribution channel. When releasing through a repository, protect repository metadata with signatures and serve packages from a trusted source; for RPM, package signing may be applied according to system policy.

Signing workflows must use certificates and keys managed by the organization. Do not place private keys in source code, public configuration files, or release artifacts.

## 10. Versioning, Upgrades, and Uninstallation

Choosing the right format is only the first step. Users also need to upgrade and uninstall the application without unexpected data loss.

Before releasing, determine:

- Whether the application name, version, and package identifier remain stable across releases.
- Whether a new version upgrades the old version, installs side by side, or requires uninstalling the old version first.
- How shortcuts, launchers, file associations, and installation directories are created or updated.
- Where user data and configuration are stored, and whether they are preserved on uninstall.
- Whether the Java runtime is updated alongside the application or via a separate workflow.
- How failures during installation or rollbacks to a previous version are handled.

Do not store unique user data inside the installation directory if upgrades or uninstallation may replace or delete that directory. Separate long-lived data from program files and test the uninstall policy on a clean machine.

## 11. Testing Artifacts Before Release

For each format, verify on supported operating systems and versions:

1. Perform a fresh install on a clean machine or virtual machine matching the user environment.
2. Launch the launcher and confirm the application finds the required runtime and resources.
3. Verify shortcuts, application menus, icons, and installation locations if the product provides them.
4. Check standard user permissions and administrative permissions according to the intended installation mode.
5. Upgrade from a previous version and verify data and configuration are handled properly.
6. Uninstall, verify program files are cleaned up properly, and confirm user data is preserved or removed according to the published policy.
7. Check digital signatures, security warnings, and operating system logs.
8. Test on the specific CPU architectures and distributions the product commits to supporting.

`jpackage --type app-image` can create an application image to test the launcher and runtime before building an installer. However, testing an app-image does not replace installation, upgrade, and uninstallation testing for EXE, MSI, DEB, RPM, DMG, or PKG.

## 12. Quick Decision Table

| Question | Option to Consider |
|---|---|
| Windows users download and install themselves? | EXE |
| Organization's Windows deployment tool requires Windows Installer? | MSI |
| Target Linux machines use Debian family? | DEB |
| Target Linux machines use RPM family? | RPM |
| Mac users download and drag the app into Applications? | DMG |
| Mac workflow requires an Installer package? | PKG |
| Need to test the bundle before creating an installer? | `app-image` |
| Need the app to use a tested Java runtime? | Bundle a runtime image with the application |

## 13. Applying This in Modern Java Release Workflows

- Identify supported operating systems, CPU architectures, and platform versions before choosing formats.
- Choose EXE/MSI, DEB/RPM, or DMG/PKG based on how users and IT deploy software.
- Use `jpackage` from JDK 16 or later; it is a finalized tool in Java 16 and does not require enabling preview features.
- Use `jlink` when you need a custom runtime image and pass it to `jpackage` using `--runtime-image`.
- Build artifacts on the target platform and test them on real operating systems.
- Keep names, versions, and package identifiers stable; test upgrades and uninstallation.
- Sign artifacts according to Windows, macOS, or Linux repository requirements before distribution.
- Release each format separately and clearly document supported platforms, architectures, and operating system versions.

Choosing a native installer format by platform lets users install your application with familiar operating system tools. `jpackage` provides a consistent packaging workflow for Java applications, while deciding between EXE, MSI, DEB, RPM, DMG, or PKG depends on distribution channels, device management, and real operational requirements. Combining a tested runtime, code signing, and upgrade/uninstallation verification yields an installer suitable for long-term release.
