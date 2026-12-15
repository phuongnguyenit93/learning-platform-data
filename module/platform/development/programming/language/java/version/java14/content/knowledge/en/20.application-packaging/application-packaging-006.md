# Target-Platform Packaging Constraints for Java Applications Using `jpackage`

## 1. The Problem: Same Java Code, Different Installers

A Java application can have a **JAR** usable across multiple operating systems if the environment has a compatible Java installation and the application has no platform-specific native components. However, when you need to distribute an application that users **install and launch with an OS launcher**, the installer file, directory layout, embedded runtime, and packaging tools become **specific to the target platform**.

Java provides the `jpackage` tool to build:

- **Application image**: an application directory containing a launcher, application contents, and an appropriate Java runtime.
- **Native installer**: an installer package in an OS format such as `.exe`, `.msi`, `.deb`, `.rpm`, `.dmg`, or `.pkg`.

**Most important rule:** `jpackage` **does not support creating a native package for another operating system from the running host**. To build a Windows package, run `jpackage` on Windows; to build a macOS package, run it on macOS; to build a Linux package, run it on Linux. You can orchestrate jobs via CI/CD, VMs, or corresponding runners, but **there is no `--target-os` option to turn a single run on Windows into macOS/Linux installers**.

This rule also applies **to application images**: an image built on Windows has a Windows launcher and Windows runtime, so that directory cannot be treated as a portable package copied directly to macOS or Linux. **Source/JARs can be reused; images and installers must be built and tested per platform.**

**Current versions:** `jpackage` appeared in Java 14 in an incubating stage (JEP 343), and became a standard tool starting in **JDK 16** (JEP 392). For this Java 14 lesson, use the syntax and deployment approach **stabilized on JDK 17, 21, and modern releases**, without using the deprecated method of enabling the incubator module. Before every packaging run, check `jpackage --help` on the exact JDK/host in use.

## 2. Table of Platforms, Formats, and Packaging Environments

| Platform running `jpackage` | Native package types | Key requirements | Additional checks |
| --- | --- | --- | --- |
| **Windows** | `exe`, `msi` | JDK with `jpackage`; compatible WiX toolset when building installers | JDK-supported WiX version, install permissions, signing, CPU architecture |
| **macOS** | `dmg`, `pkg` | JDK and required macOS system tools | Apple Silicon/Intel architecture, bundle metadata, signing, notarization, and Gatekeeper for distribution |
| **Linux** | `deb`, `rpm` | JDK and distro package-building tools | Debian packaging tools/`fakeroot` for corresponding environments, `rpmbuild` for RPM, native libraries, CPU architecture |
| **Any supported OS** | `app-image` | JDK/`jpackage` for the current platform | Image **still depends on OS/CPU**, not a portable JAR |

A `deb` or `rpm` format name does not mean every Linux distribution installs and runs that package identically. On Linux, check the package manager, glibc/related libraries, file associations, launcher, directory layout, and actual dependencies.

Similarly, **a Windows `.exe` installer is not the same kind of file as the `.exe` launcher** inside an application image. `DemoPack.exe` in the image directory is the program that starts the application; `DemoPack-1.0.exe` produced by `jpackage --type exe` is an installer. Do not send the launcher `.exe` by itself assuming the entire runtime travels with it.

**Practical verification:**

```bash
java -version
javac -version
jpackage --version
jpackage --help
```

Running `jpackage --help` on **Windows** lists the `--type` values supported on that host, typically `app-image`, `exe`, and `msi`; it does not list `dmg` as a package type directly creatable on Windows. On macOS/Linux, the list of package types and platform options differs.

If a machine only has a **JRE** or lacks the JDK toolkit, `jpackage` may be unavailable. You need a **JDK distribution that includes `jpackage`**—do not rely solely on `java -version` to conclude packaging is possible.

## 3. Distinguishing Three Types of Output Artifacts

### 3.1. JAR: Reusable Application Part

A `.jar` file contains compiled Java classes and resources. If built with `javac --release 17`, it can run on a Java runtime compatible with the target bytecode/APIs, but that **does not automatically resolve** native dependencies, file permissions, GUI rendering, or OS integrations.

Example:

```bash
java -jar demo.jar
```

If the application has external dependencies, supply the proper classpath/module path or choose an appropriate dependency-packaging strategy. Having a JAR is an input prerequisite; it does not create an OS launcher or installer on its own.

### 3.2. Application Image: Already Has an OS-Specific Launcher and Runtime

`jpackage --type app-image` creates a **directory** containing the platform launcher, application files, and required Java runtime (created by `jlink` or supplied by you).

Conceptual layout examples:

```text
Windows:
DemoPack/
  DemoPack.exe
  app/
  runtime/

Linux:
DemoPack/
  bin/
  lib/

macOS:
DemoPack.app/
  Contents/
    MacOS/
    app/
    runtime/
```

Internal directory/file names may include extra configuration files, libraries, and resources depending on OS/JDK; **do not modify internal layouts based on fixed assumptions** unless necessary. If distributing an image, distribute the **complete contents**, not just a copied launcher.

`app-image` is useful for **testing first**: build the image, run the launcher, confirm the runtime and resources are complete, and only then build the installer.

### 3.3. Native Installer: Built for OS Installation

A native installer is a separate output, for example:

```bash
# Run only on Windows with an appropriate installer toolchain:
jpackage --type msi --name DemoPack \
  --input input --main-jar demo.jar \
  --main-class sample.Main --dest output
```

This is a **multiline Bash command illustrating option syntax**; in PowerShell place it on one line or use PowerShell line continuation. To build an `msi`, the host must be Windows and the proper installer-creation tools must be available. Without WiX installed, `--type app-image` may succeed while `--type msi` fails.

Installers must also be tested for **install/upgrade/uninstall** behavior, not just launcher execution.

## 4. Complete Java 17+ Example: Creating a Windows Application Image

This test uses **Windows**, as it is a platform where the packaging command and launcher can be verified directly. Commands in this section target **PowerShell on Windows**, with `javac`, `jar`, and `jpackage` on `PATH`.

### 4.1. Create the Source Code

Place `src/sample/Main.java`:

```java
package sample;

public class Main {
    public static void main(String[] args) {
        System.out.println("PACKAGED_OK=" + Runtime.version().feature());
        System.out.println("ARGS=" + args.length);
    }
}
```

The code uses only Java SE with no external dependencies. `Runtime.version().feature()` displays the **Java version running** inside the packaged runtime; it is not the `--release` version used during compilation.

### 4.2. Compile and Create the JAR

In the project directory (containing `src`), run in PowerShell:

```powershell
New-Item -ItemType Directory -Force classes, input, output | Out-Null

javac --release 17 -encoding UTF-8 -d classes src/sample/Main.java

jar --create --file input/demo.jar --main-class sample.Main -C classes .
```

- `javac --release 17` compiles code with Java 17-compatible APIs and bytecode.
- `jar --create` produces `input/demo.jar` with `Main-Class` pointing to `sample.Main`.
- `--main-jar demo.jar` in the next step is a **relative path from the `--input input` directory**, not an arbitrary absolute path.

Before packaging, verify with:

```powershell
java -jar input/demo.jar
```

### 4.3. Create and Run the Image

```powershell
jpackage --type app-image --name DemoPack --input input --main-jar demo.jar --main-class sample.Main --app-version 1.0 --dest output --win-console

.\output\DemoPack\DemoPack.exe
```

**This command was verified on Windows with OpenJDK 24, with code compiled using `--release 17`.** Actual output:

```text
PACKAGED_OK=24
ARGS=0
```

Explanation:

1. `--type app-image` requests creating an **application directory**, not an `msi` or `exe` installer.
2. `--input input` holds the JAR and accompanying resources; `--main-jar` and `--main-class` identify the entry point.
3. `--name DemoPack` sets the app/launcher name; `--app-version 1.0` declares the version.
4. `--dest output` chooses where output is written; the Windows directory is e.g. `output/DemoPack/`.
5. `--win-console` is a **Windows-only option** so the launcher opens a console for CLI programs, making `System.out.println` visible.
6. `PACKAGED_OK=24` reflects **JDK 24 used when building the runtime image during the test**; it does **not** mean the program requires Java 24. On a host using JDK 17 or 21, the expected number changes with the packaging runtime.

The result was verified by running **the launcher inside the application image**, not merely by `jpackage` returning success.

### 4.4. From Image to Installer

Once the Windows image runs reliably, you can create an installer on the **same Windows platform**:

```powershell
jpackage --type msi --name DemoPack --input input --main-jar demo.jar --main-class sample.Main --app-version 1.0 --dest output --win-console
```

This command is **a reference step only, not executed in the test above**, because creating a native installer also depends on a WiX toolset compatible with the `jpackage` version and machine setup. Do not infer that an installer succeeded solely because `app-image` worked.

Other options such as `--win-shortcut` and `--win-menu` can be added per release requirements. Check `jpackage --help` on the active Windows JDK for exact options instead of copying `--win-` prefixed options onto Linux/macOS.

## 5. How Are Linux and macOS Packages Built for the Same Application?

The **reusable parts** are the source code, JAR, release version, and version metadata. The **part that must be re-run** is `jpackage` on a runner with the target OS and architecture.

Assuming each runner already has `input/demo.jar` (built from the same source) and a compatible JDK:

### Debian/Ubuntu Linux: DEB

```bash
jpackage --type deb \
  --name DemoPack \
  --input input \
  --main-jar demo.jar \
  --main-class sample.Main \
  --app-version 1.0 \
  --dest output
```

Must be run **on Linux** with the required Debian packaging tools and actual OS dependencies. Do not run `--type deb` on Windows. Before releasing, test installation on the target Debian/Ubuntu environment or an equivalent test machine, verifying the launcher and runtime.

### RPM-Based Linux

```bash
jpackage --type rpm \
  --name DemoPack \
  --input input \
  --main-jar demo.jar \
  --main-class sample.Main \
  --app-version 1.0 \
  --dest output
```

Linux runners building RPMs typically need `rpmbuild`/`rpm-build` and distribution tooling. `rpm` and `deb` are **not two file extensions you can rename between**; they have distinct metadata and package management systems.

### macOS: DMG or PKG

```bash
jpackage --type dmg \
  --name DemoPack \
  --input input \
  --main-jar demo.jar \
  --main-class sample.Main \
  --app-version 1.0 \
  --dest output
```

```bash
jpackage --type pkg \
  --name DemoPack \
  --input input \
  --main-jar demo.jar \
  --main-class sample.Main \
  --app-version 1.0 \
  --dest output
```

These commands must be run **on macOS**. A `dmg` typically holds the `.app` for distribution, while `pkg` is an installer format with its own installation logic. If distributing to users outside a trusted environment, check **code signing, notarization, and Gatekeeper** requirements; succeeding in creating `dmg` or `pkg` does **not** automatically prove macOS will accept the package without warnings.

**These Linux/macOS commands are example configurations based on official tools, not output executed on Windows.** For each OS, run on its corresponding runner.

## 6. Why Cannot One Host Build Every Installer?

`jpackage` does not simply "zip a JAR and rename the file." It creates or integrates multiple platform-dependent components:

- **Native launcher:** a Windows, macOS, or Linux executable with platform-specific startup conventions.
- **Java runtime image:** runtime libraries and native modules must match the target OS and **CPU architecture**.
- **Installation metadata:** name, version, install path, menus, shortcuts, file associations, and install/uninstall permissions differ.
- **OS tools:** WiX, Debian/RPM tools, and macOS utilities for packaging and signing.
- **Additional native code:** JNI libraries, DLL/`.so`/`.dylib` files, UI libraries, or codecs may require separate builds per OS/CPU.

For example, running a Windows x64 JDK will not yield a macOS ARM64 launcher or a Linux ARM64 runtime simply because Java bytecode is portable. You need the target's JDK toolchain, dependencies, and build environment.

**The right solution is not hunting for a `--target-os` flag** (which does not exist in standard `jpackage`), but organizing builds on the corresponding Windows/macOS/Linux hosts. VMs, containers, or CI runners can be used **when they genuinely run the matching OS/toolchain**. A Linux container is not macOS, and a container does not turn a Windows runtime into a macOS runtime.

## 7. CPU Architecture and JDK Version Constraints

Operating system is not the only factor. Distinguish across these axes:

| Compatibility Axis | Examples | What Must Be Verified |
| --- | --- | --- |
| OS | Windows, macOS, Linux | Launcher/native installer created on the matching OS |
| Architecture | x86-64, ARM64 | JDK/runtime and native libraries match target architecture |
| Java Version | 17, 21, 25... | Application bytecode/API and bundled runtime |
| Linux Distribution | Debian/Ubuntu, RPM-based | Package manager, system libraries, and dependencies |
| Install Policy | User/system-wide, signed/unsigned | Permissions, paths, trust mechanisms, and signing |

Understand two independent operations:

```bash
javac --release 17 ...
jpackage --type app-image ...
```

`javac --release 17` sets the **Java compilation compatibility level**; it does not turn `jpackage`'s runtime and launcher into Java 17. If `jpackage` runs from JDK 24, the generated runtime is typically based on JDK 24; to control the runtime, use the intended packaging JDK or explicitly pass a matching `--runtime-image`.

### `--runtime-image` and `jlink`

When `--runtime-image` is omitted, `jpackage` typically calls `jlink` to create the runtime. You can also build the runtime in advance:

```bash
jlink --add-modules java.base,java.logging --output appRuntime
```

Then use it during packaging:

```bash
jpackage --type app-image --name DemoPack \
  --input input --main-jar demo.jar --main-class sample.Main \
  --runtime-image appRuntime --dest output
```

These commands are **illustrative templates**; `appRuntime` must be built for the matching OS/CPU and contain **all modules the application actually uses**, not just the sample modules in the `jlink` command. For apps using JDBC, JavaFX, crypto/providers, reflection, `ServiceLoader`, or other libraries, verify the corresponding modules/services and test the real launcher.

One version difference to watch when upgrading: in **JDK 25 and later**, `jpackage` no longer automatically includes **service bindings** in the runtime image as in some earlier releases. If the application relies on `ServiceLoader`, inspect providers in the image and consider `jlink --bind-services` via an appropriate `--jlink-options` configuration. This is why you should never change the build JDK while skipping smoke tests.

## 8. OS Tooling Constraints Before Creating an Installer

### Windows: WiX and Installers

When creating `--type exe` or `--type msi`, the tool needs Windows installer build components (typically **WiX Toolset** at a version compatible with the JDK). If missing or incompatible, installer creation can fail **even though the JAR runs well and `app-image` succeeded**.

Before building, you should:

- Check `jpackage --help`, the Windows environment, and the compatible WiX tools per the active JDK's documentation.
- Verify name/version metadata, per-user/system-wide install behavior, menus/shortcuts, and update mechanisms.
- If distributing broadly, verify **executable/installer signing** and Windows trust/reputation policies.
- Run **install – launch – upgrade – uninstall** tests, not just `java -jar`.

**Do not use `--type app-image` success to conclude WiX is ready.** `app-image` does not necessarily require the full installer toolchain.

### macOS: Signing and Notarization

Packaging on macOS may require **Xcode command-line tools** for certain operations, especially signing or customizing the DMG icon. Public release workflows usually must address signing identities, entitlements, notarization requirements, and Gatekeeper policies.

`jpackage --mac-sign` is a **macOS-specific option** and does not work on Windows/Linux. Do not assume unsigned macOS packages cannot be built; **being able to produce a file** and **being able to distribute/install without warnings** are two separate requirements.

When supporting both Intel and Apple Silicon, check architecture/compatibility of the JDK and every native library. Never assume an `.app` built with an x64 runtime becomes ARM64 when moved to another machine.

### Linux: DEB/RPM Tools and Dependencies

In the appropriate environment, building a DEB usually requires **Debian packaging tools** (some distros/runners require `fakeroot`); building an RPM requires **RPM build tools**. Confirm against the JDK and target Linux documentation rather than assuming a fixed dependency list for every distribution.

After building, check package metadata, native dependencies, and install permissions. A DEB working on one Ubuntu version is not guaranteed to work on every Linux, especially when graphics libraries, glibc, or other native libraries are involved.

## 9. Easily Confused Options

| Option | What Is It For? | Notes |
| --- | --- | --- |
| `--type app-image` | Creates a runnable app directory on the host OS | Not an installer |
| `--type exe/msi/deb/rpm/dmg/pkg` | Creates an OS-specific installer | Specify a type matching host/toolchain |
| `--app-image DIR` | Uses an **already-created image** as input for packaging/signing | **Different** from `--type app-image` |
| `--input DIR` | Directory containing JARs and app files copied into the image | Control contents; avoid copying extra/secret files |
| `--main-jar FILE` | Main JAR for non-modular apps | Filename relative to `--input` |
| `--main-class CLASS` | Main class in the main JAR | Must match the actual package/class |
| `--module MOD/CLASS` | Entry point for modular apps | Do not mix with `--main-jar` |
| `--runtime-image DIR` | Uses a pre-built runtime | Must match OS/CPU and include all modules |
| `--add-modules` | Adds modules to the generated runtime | Cannot compensate for missing external dependencies |
| `--dest DIR` | Output directory | Does not change the target platform |
| `--icon FILE` | Application/package icon | Format and rules per OS, e.g., ICO/ICNS/PNG |
| `--win-console` | Windows console launcher for CLI | Not a general Linux/macOS option |
| `--verbose` | Prints extra diagnostics during packaging | Use when packaging fails |

**Common mistake:** passing `--app-image output` when the intent is to **create a new** image. To create a new image, use `--type app-image`. `--app-image` accepts **a path to an existing image** as input when appropriate.

## 10. Designing CI/CD for Three Operating Systems

A pipeline can combine a **shared** stage with **OS-specific** jobs:

```text
              Java Source + Tests
                       |
             Build JAR / modules
                       |
             Store shared artifact
                       |
             +---------+---------+
             |         |         |
        Windows job  macOS job  Linux job
             |         |         |
           jpackage  jpackage  jpackage
             |         |         |
          exe/msi    dmg/pkg    deb/rpm
             |         |         |
         Test inst/  Test app   Test inst/
          uninstall   /signing   uninstall
             +---------+---------+
                       |
                 Release per OS
```

Principles:

1. **Reuse source/JAR:** compilation and unit tests can share one artifact if dependencies are pure Java.
2. **Run `jpackage` separately:** use a Windows runner for Windows, macOS for macOS, and Linux for Linux. If both `msi` and `exe` are needed, create each format in a separate step.
3. **Match architectures:** produce x64/ARM64 artifacts matching the environment and native dependencies; include OS/architecture in distribution artifact names.
4. **Provision tools per job:** WiX, Linux packaging tools, macOS/signing tools; pin versions instead of relying on an "arbitrary build machine."
5. **Verify real outputs:** launcher from `app-image`, install, launch, uninstall, upgrade, and file associations/shortcuts if used.
6. **Protect signing secrets:** certificates/private keys and notarization credentials live only on protected jobs; never package them into JARs, packages, JFR, or logs.
7. **Attach version metadata:** JDK toolchain, `jpackage` version, app code, installer version, and architecture must be traceable.

**If building in a container or VM**, make sure the OS inside **genuinely** matches the package type and has the needed permissions and tools. A Linux Docker container running on a macOS machine is still a Linux environment when calling `jpackage` inside the container; it will not build a valid macOS DMG just because the physical host is a Mac.

## 11. Post-Packaging Verification Workflow

Meaningful testing should cover **three levels**.

### Level 1 — Pre-Packaging Application Testing

- `javac` and unit tests pass.
- JAR/module starts; resources and dependencies are present.
- Verify target Java version (`--release` or toolchain config).

### Level 2 — Application Image Testing

- `jpackage --type app-image` succeeds.
- The **generated launcher** is present on the host, runs, and prints/renders expected output.
- The app can read expected resources, fonts, locales, native libraries, and configs.
- No accidental reliance on a pre-installed JDK on the developer machine or current working directory.
- The application does not assume the installation directory is **writable**; user data and caches use OS-appropriate paths.

### Level 3 — Native Installer Testing

- Built with the right format and architecture.
- Installed on a test machine **without a pre-installed JDK**; the app still runs using its bundled runtime.
- Verify install/uninstall permissions, paths, shortcuts, icons, and file associations if any.
- Verify upgrade/downgrade per version policy, especially for Windows MSI/EXE.
- On macOS, verify signature/notarization/Gatekeeper per distribution channel.
- On Linux, verify dependencies and the target distro's package manager.
- Archive build artifacts, error logs, and tool versions for reproducibility.

Do not treat an installer build returning **exit code 0** as completed QA. Install and run it for real on a target machine or an identically configured test environment.

## 12. Troubleshooting Common Errors

| Symptom | Likely Cause | Solution |
| --- | --- | --- |
| `jpackage: command not found` | Machine lacks JDK/tool in PATH | Install a JDK with `jpackage`, verify `jpackage --version` |
| `--type dmg` rejected on Windows | Format does not match host OS | Run on a macOS job |
| `--type msi` fails while `app-image` works | Missing/incompatible WiX or installer config | Check toolchain, run `--verbose` |
| `--type deb` fails on Linux | Missing Debian packaging tools, permissions/directories | Install proper tools, inspect logs |
| `--type rpm` fails | Missing `rpmbuild` or invalid metadata | Install RPM build tools and check config |
| App inside image fails to open | Wrong main class, missing dependency/module/resource, wrong-OS JNI | Test launcher and check logs, runtime modules |
| App works with `java -jar` but image fails | Generated runtime image differs from dev environment | Review `jlink`, `--add-modules`, service providers, native libs |
| macOS warns app is untrusted | Signing/notarization or Gatekeeper policy issue | Sign, verify entitlements, and check distribution process |
| Windows launcher runs with no `println` | Console launcher not configured | Use `--win-console` for Windows CLI apps |
| Installer works on x64 but fails on ARM64 | Runtime/native library has wrong architecture | Build/test package on matching-architecture runner |
| Renaming `.exe` to `.dmg` | Does not convert OS binaries | Repackage on the target OS |
| App tries to write to install folder | Install folders typically restrict write permissions | Use platform-appropriate user data/cache paths |

Do not fix packaging errors by bypassing install permissions, running everything as administrator, or disabling OS security protections. Investigate the root cause across the tools and target environment.

## 13. Knowledge Self-Check

**Q1:** Can you run `jpackage --type msi` once on Linux to get a Windows package?

**Answer:** No. `jpackage` does not support cross-platform packaging; you must run on Windows with a suitable installer toolchain.

**Q2:** Does `javac --release 17` guarantee the runtime inside the package will be JDK 17?

**Answer:** No. `--release` controls compilation level. The runtime built by `jpackage`/`jlink` matches the packaging JDK unless explicitly configured with a suitable runtime image.

**Q3:** If a Windows `app-image` runs successfully, can you assume `msi` is ready?

**Answer:** No. Native installers may require WiX and separate metadata/build steps; test building and installing the `msi` separately.

**Q4:** Why is copying a Windows-built application image directory directly to Linux not a cross-platform solution?

**Answer:** The image contains a **Windows native launcher and runtime**, not just Java bytecode.

**Q5:** What might an app using `ServiceLoader` need to check when changing the packaging JDK?

**Answer:** Verify the runtime image has the required modules/providers; watch for service-binding policy differences across JDKs (especially JDK 25+), inspect `--jlink-options`/`--bind-services` when genuinely needed, and smoke-test the launcher.

**Q6:** How should a CI pipeline for three OSes be split?

**Answer:** You can build/test the JAR in common, then run **separate packaging jobs on Windows/macOS/Linux**, each with its own JDK, OS toolchain, signing, and installation tests.

**Key takeaway:** `jpackage` produces a launcher, runtime, and installer tailored to the **target platform**, not a cross-OS installer compiler. To release across multiple operating systems, **use the same Java code/JAR while packaging on each OS/architecture**, and verify native tools, runtime images, signing, and real installation. `--type app-image` helps test the product before building native installers.

### Applicable Official References

- [JEP 392 — Packaging Tool (standard since JDK 16)](https://openjdk.org/jeps/392).
- [JDK 25 — Packaging Overview and Prerequisites](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html).
- [JDK 25 — jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html).
- [JDK 21 — jpackage Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html).
- [JDK 25 — Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html).