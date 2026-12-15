# Why Packages Must Be Built on the Target Operating System

A Java application can be compiled into a JAR on one operating system and run across multiple platforms if the application and its dependencies use only cross-platform Java APIs. However, when packaging an application as a native installer with `jpackage`, the output also includes a native launcher, a runtime image, and an installation layout tied to the operating system, CPU architecture, and platform packaging tools.

Therefore, a JAR can be shared, but EXE/MSI, DEB/RPM, and DMG/PKG installers must be built in an environment matching the target platform. A `jpackage` command running on Windows does not produce a macOS or Linux installer simply by changing `--type`. Likewise, a runtime image created on one platform cannot be arbitrarily placed into an installer for another platform.

In the Java 16 module, `jpackage` is a finalized packaging tool that can be used in modern release workflows. This lesson explains why native packages depend on the build environment, how to organize CI for multiple operating systems, architecture and native library requirements, and how to test artifacts. The content focuses on workflows that remain applicable today, without relying on preview features or obsolete distribution tools.

## 1. Cross-Platform JARs vs. Native Installers

A JAR file contains Java bytecode and application resources. If it does not depend on native libraries or OS-specific behavior, the same JAR can run on platforms that have a compatible Java runtime.

A native installer requires several additional platform-dependent components:

- **Native launcher:** the program that launches the application, built for a specific operating system and CPU architecture.
- **Runtime image:** when bundling a Java runtime, the image contains binaries and libraries for the operating system and architecture on which it was created.
- **Application structure:** directories, bundles, shortcuts, icons, metadata, and installation paths follow each operating system's conventions.
- **Package format:** EXE/MSI, DEB/RPM, and DMG/PKG are built and processed using each platform's own toolchain.
- **Signing and trust:** code signing workflows, publisher verification, and distribution mechanisms differ across Windows, macOS, and Linux.

Consequently, being able to compile a JAR on a machine does not mean that machine can build every type of native installer.

| Component | Shareable Across Operating Systems? | Reason |
|---|---|---|
| Pure Java source code | Usually yes | The Java language and standard Java APIs support multiple platforms. |
| JAR without native libraries | Usually yes | Bytecode is executed by a compatible runtime. |
| JAR containing JNI/JNA native libraries | Not by default | Native libraries depend on OS, CPU, and ABI. |
| Runtime image from `jlink` | Not by default | The image contains platform- and architecture-specific runtime binaries. |
| Launcher from `jpackage` | No | The launcher is a native executable. |
| EXE/MSI, DEB/RPM, DMG/PKG | No | Each format belongs to its own operating system and toolchain. |

## 2. `jpackage` Builds Packages for the Running Platform

`jpackage` uses the JDK and native tools available on the build machine to create an application image or installer. Common package types are divided by operating system:

| Build Machine | Suitable Output |
|---|---|
| Windows | EXE, MSI, or `app-image` for Windows |
| Linux | DEB, RPM, or `app-image` for Linux |
| macOS | DMG, PKG, or `app-image` for macOS |

`--type` selects an output type supported by the current platform. Replacing `--type msi` with `--type dmg` in the same command does not turn a Windows machine into a macOS build environment. You must run the packaging process on a machine or runner matching the target platform.

Some installer types also require operating system packaging tools. For example, creating a DEB requires Debian packaging tools; creating an RPM requires RPM packaging tools; Windows installer types require the Windows toolchain supported by the JDK version in use. Before configuring CI, check the `jpackage` documentation for your exact JDK and install the required dependencies on the runner.

## 3. Why You Cannot Just Rename the File Extension

Native formats are not just different ways of compressing the same folder. They have distinct structures and metadata:

- MSI contains Windows Installer data used for installation, repair, and uninstallation via Windows mechanisms.
- DEB declares metadata and dependencies according to the Debian system.
- RPM declares metadata, dependencies, and package information according to the RPM system.
- DMG is a disk image for distributing application contents on macOS.
- PKG is a package intended for macOS Installer.
- EXE is an executable program, which can be an installer created with the Windows toolchain.

Renaming a JAR or ZIP file to `.msi`, `.deb`, or `.dmg` does not produce a valid package. `jpackage` must generate the launcher, directory layout, metadata, and installer according to the rules of the target format.

## 4. Distinguishing Java Compilation from Native Package Building

You can compile source code with `javac --release 16` on one machine to check Java 16 language and API usage. Depending on the project's contents, a pure Java JAR can then be reused in packaging jobs across multiple platforms.

However, `--release 16` is not an option to cross-compile native installers. It does not generate a Windows launcher when run on Linux, does not convert a Linux runtime image into a macOS one, and does not generate DEB/RPM metadata.

The workflow typically has two parts:

1. **Application build:** compile sources and create the JAR along with required resources. If the application is pure Java, this artifact can be shared across platforms.
2. **Platform packaging:** on each runner, use that runner's JDK and toolchain to build the corresponding runtime image, launcher, and installer.

If the application includes JNI, JNA, JavaFX native components, or OS-specific binary dependencies, the application build step may also need to produce separate artifacts per platform. Do not assume every dependency inside a JAR is cross-platform.

## 5. The Runtime Image Must Match the Target Platform

`jlink` creates a runtime image from JDK modules. The image contains native runtime components of the platform used to create it. For example, a runtime image created on Windows x64 is an image for the corresponding Windows x64 environment; do not use that exact image as the runtime for a macOS or Linux package.

Example of creating a runtime image on each runner:

```bash
jlink \
  --add-modules java.base,java.desktop,java.logging \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output build/runtime
```

The module list above is illustrative only. Identify the modules actually used by the application and its libraries. Run the command on the runner matching the operating system and architecture to be released.

Then pass the generated image to `jpackage` on the same runner:

```bash
jpackage \
  --type deb \
  --name InventoryApp \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --runtime-image build/runtime \
  --dest dist
```

The command above illustrates a Linux job creating a DEB. A Windows job would choose EXE or MSI; a macOS job would choose DMG or PKG. Each job creates a runtime image matching its own platform before packaging.

If `--runtime-image` is not provided, `jpackage` can create a runtime image during packaging using the `jlink` tool from the JDK. Either way, the generated runtime remains tied to the current build platform.

## 6. Both Operating System and CPU Architecture Matter

Choosing the right operating system alone is not enough. Windows x64 and Windows ARM64, Linux x64 and Linux ARM64, and macOS on Apple silicon and Intel Macs may require different binaries or runtimes.

When planning a build matrix, clearly specify:

- Target operating systems and minimum supported versions.
- CPU architectures of the build machine, JDK, runtime image, and user machines.
- Native libraries used by the application or its dependencies.
- ABI and system libraries that binaries depend on.
- Ability to run on older OS versions within the supported range.

Generally, produce separate artifacts for each supported operating system/architecture pair unless a specific multi-architecture artifact has been designed and tested. Do not infer that a package built on x64 will run on ARM64 just because it is the same operating system.

## 7. Specific Considerations for Building on Linux

Linux has many distributions, library versions, and package systems. Building a DEB on one Debian system does not automatically prove the package runs on every Debian or Ubuntu version. Similarly, an RPM built on Fedora is not inherently compatible with every RHEL or SUSE version.

Factors to verify include:

- **glibc and ABI:** native binaries are linked against system library versions. Building in an environment that is too new can produce binaries requiring symbols or an ABI absent on older systems.
- **Package dependencies:** DEB/RPM metadata must reflect the system libraries the application actually needs.
- **Architecture:** the package and runtime must match the announced architecture.
- **Toolchain:** the runner needs the corresponding packaging tools, such as DEB or RPM build tools.
- **Support baseline:** build on an environment compatible with the oldest Linux version the product commits to supporting, or use a controlled build environment with a compatible ABI.

Testing a package on the latest distribution does not replace testing on the oldest supported baseline. If releasing for multiple Linux families, test on representatives of each family and state the compatibility scope clearly.

## 8. Specific Considerations for Building on Windows

EXE and MSI require a Windows environment and an installer toolchain compatible with the JDK. Building on Windows enables `jpackage` to create the launcher, directory structure, and metadata according to Windows conventions.

Verify:

- Minimum Windows version and supported CPU architectures.
- Packaging toolchain required by the JDK version for EXE/MSI.
- Per-user or per-machine installation scope according to product design.
- Shortcuts, application menu entries, icons, and file associations if applicable.
- Digital signature and publisher verification status after artifact creation.
- Upgrades from previous versions, uninstallation, and user data handling.

Do not use an MSI or EXE built on one architecture to claim support for another architecture if the internal launcher and runtime were not built and tested for that architecture.

## 9. Specific Considerations for Building on macOS

DMG and PKG are created using native macOS tools. Desktop applications also have platform-specific bundle structures, metadata, icons, launchers, and security requirements.

Verify:

- The JDK and runtime image match the target architecture, such as Apple silicon or Intel.
- The bundle has the correct name, identifier, icon, and required metadata.
- The application is code-signed with the appropriate release identity.
- Notarization and Gatekeeper processes meet distribution channel requirements.
- DMG opens and installs properly; PKG runs through macOS Installer as expected.
- The application runs on the declared minimum macOS version.

Code signing and notarization are tied to the publisher identity and actual artifact. Therefore, you cannot take an unsigned installer from another platform and simply rename its extension to obtain a valid macOS package.

## 10. Organizing CI for Multiple Platforms

For products supporting multiple operating systems, CI should have a packaging job for each platform and architecture. A pure Java JAR can be built once and passed to jobs if dependencies are truly cross-platform. Each job must use its corresponding runner to build the runtime image and native installer.

Example release matrix:

| CI Job | Runner | Artifact |
|---|---|---|
| `windows-x64` | Windows x64 | EXE or MSI x64 |
| `linux-x64-deb` | Linux x64 with Debian toolchain | DEB x64 |
| `linux-x64-rpm` | Linux x64 with RPM toolchain | RPM x64 |
| `macos-arm64` | macOS ARM64 | DMG or PKG ARM64 |
| `macos-x64` | macOS x64 | DMG or PKG x64 |

The matrix above is only an example. Choose the jobs actually needed based on customer platforms and organizational build capacity. You can combine DEB/RPM creation in a suitable Linux runner if the toolchain and build environment are fully configured, but you must verify the results on each target system.

Reference CI flow:

```mermaid
flowchart TD
    A[Source code] --> B[Build JAR]
    B --> C{Platform matrix}
    C --> D[Windows runner]
    C --> E[Linux runner]
    C --> F[macOS runner]
    D --> G[Runtime + EXE/MSI]
    E --> H[Runtime + DEB/RPM]
    F --> I[Runtime + DMG/PKG]
    G --> J[Sign and test]
    H --> J
    I --> J
    J --> K[Publish release artifacts]
```

Each job should store separate artifacts with names indicating platform, architecture, application version, and package format. Avoid overwriting artifacts with identical names from multiple jobs.

## 11. Can Containers or Virtual Machines Be Used?

A build machine does not have to be a dedicated physical machine. You can use CI runners, virtual machines, or containers when the environment provides the exact required operating system, architecture, and toolchain.

- **Linux containers:** useful for pinning distribution versions, toolchains, and build libraries. Containers still share the host kernel; verify limitations when building or running native binaries and packages.
- **Virtual machines:** suitable when isolated, reproducible, and testable Windows, macOS, or Linux environments are needed.
- **Hosted CI runners:** convenient for running a platform matrix without maintaining every build machine yourself.
- **Self-hosted runners:** suitable when signing certificates, specialized hardware, or internal environments are required; access and secrets must be managed securely.

Linux containers do not replace Windows or macOS runners for building installers for those two operating systems. Use an environment for the right platform and comply with operating system and CI service licensing terms, especially for macOS.

## 12. Signing After Package Creation

Code signing is a release step tied to the platform and artifact. Workflows can vary:

- **Windows:** sign EXE/MSI with an appropriate code signing certificate and verify the signature on the final artifact.
- **macOS:** code-sign the bundle and perform notarization according to Apple and distribution channel requirements.
- **Linux:** sign RPM packages if policy requires; when distributing through a repository, sign repository metadata and manage verification keys according to system processes.

Private keys and certificates must be stored in a secret store or controlled signing system. Do not place private keys in repositories or embed them directly into build commands logged publicly.

Signing artifacts on the right platform ensures proper checking of that platform's structure and verification tools. After signing, do not modify binaries or packages in a way that invalidates the signature; if changes are needed, re-run packaging and signing.

## 13. Testing Workflow for Each Artifact

After each job produces a package, verify on the target operating system and architecture:

1. Confirm the artifact's format, name, version, and architecture.
2. Verify signatures and package metadata if applicable.
3. Perform a fresh install on a clean machine or VM matching the supported baseline.
4. Launch the launcher and confirm the runtime image is found.
5. Verify native libraries, resources, configuration files, and system integration.
6. Upgrade from a previous version to confirm user data and configuration are preserved properly.
7. Uninstall and confirm application files and data are handled according to policy.
8. Run critical functional tests on each supported platform.

`jpackage --type app-image` can be used to verify the launcher and runtime before creating an installer. However, app-image does not fully test installation, upgrade, uninstallation, and operating system package verification behavior.

## 14. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Running `jpackage --type dmg` on Windows fails to build DMG | macOS format requires a macOS environment and tools | Run the job on a macOS runner. |
| Runtime image fails to launch on target machine | Image mismatches OS/CPU or lacks required modules/libraries | Create the runtime on a runner for the target platform and test on the target machine. |
| DEB installs but app fails on older Linux | ABI or dependencies exceed the older system's baseline | Build on a compatible baseline and test on the minimum supported version. |
| ARM64 package fails to run on x64 machine | Artifact contains binaries/runtime for another architecture | Create separate artifacts per architecture. |
| MSI/PKG builds successfully but triggers security warnings | Artifact is unsigned or trust workflow is incomplete | Perform code signing/notarization according to platform requirements. |
| Fresh install works but upgrade fails | Identifier, version, data, or uninstall policy is misaligned | Test upgrading and uninstalling from the previous version. |

## 15. Applying This in Modern Java Release Workflows

- Distinguish pure Java artifacts from native launchers, runtimes, and installers.
- Produce a shared JAR if source code and dependencies contain no platform-dependent components.
- Use runners matching the target operating system and architecture to run `jpackage`.
- Create a runtime image with `jlink` on the target runner or let `jpackage` build an appropriate runtime.
- On Linux, control distribution baseline, glibc, ABI, and package dependencies.
- On Windows and macOS, prepare native toolchains and corresponding code signing workflows.
- Use a CI matrix to generate separate artifacts for each supported operating system/architecture.
- Test installation on a clean machine, checking upgrades, uninstallation, and runtime behavior before release.

Building native installers on the target operating system is a technical requirement driven by platform-bound launchers, runtime images, package formats, and security mechanisms. Pure Java JARs can be reused across jobs, but native artifacts must be built and tested separately for each operating system and architecture. Organizing CI as a platform matrix makes releases repeatable, keeps toolchains controlled, and reduces bugs that only appear on user machines.
