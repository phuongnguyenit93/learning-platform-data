# Choosing a jpackage Installer Format Supported on the Target Operating System

## 1. The Problem to Solve

When distributing a Java application to end users, a `.jar` file may not be enough: users want to install software using the familiar workflow of their operating system. The **`jpackage`** tool in the JDK creates a distribution package containing the Java application, a native launcher, and the required Java runtime.

The option that determines the **output format** is:

~~~text
jpackage --type <package-type> [application options]
~~~

Not every `--type` value is supported on every machine. For example, `--type msi` is a **Windows Installer package**, `--type deb` is a **Debian package**, and `--type dmg` is a **macOS disk image**. Simply changing the `--type` parameter **cannot** make Windows directly build a native package for macOS or Linux.

**Rules for choosing correctly:**

1. Identify the **target operating system and installation mechanism**.
2. Choose a **format suitable for that operating system**.
3. Build with `jpackage` **on the corresponding operating system**.
4. Verify that the required **native packaging tools** are available.
5. Test **installing, running, upgrading, and uninstalling** with the real artifact on the target environment.

**Modern Java versions:** `jpackage` was introduced in JDK 14/15 as an incubating tool, then became an official tool starting in **JDK 16** (JEP 392). This lesson is based on options and behavior still maintained in Oracle JDK 17/25/26 documentation. Java examples use `--release 17` and do not require preview APIs or the old incubator module.

## 2. Table of Supported Formats by Operating System

| Target OS | `--type` value for **native package** | Generated artifact | Installation / consumption system |
| --- | --- | --- | --- |
| **Windows** | `exe` | `.exe` installer | Native Windows installer |
| **Windows** | `msi` | `.msi` | Windows Installer; suited for many software management workflows |
| **macOS** | `dmg` | `.dmg` | Disk image, typically containing `.app` for users to drag/copy |
| **macOS** | `pkg` | `.pkg` | macOS installer package |
| **Linux** | `deb` | `.deb` | Debian/Ubuntu ecosystem and systems supporting DEB packages |
| **Linux** | `rpm` | `.rpm` | RPM ecosystems such as Fedora/RHEL/openSUSE |
| **Windows, macOS, Linux** | `app-image` | Application directory / bundle | **Not a native installer**; runs the launcher directly |

**Note the distinction:** `--type app-image` is a `jpackage`-supported value for creating an **application image with a launcher, application, and runtime**, but it is **not a native installation package**. It is useful for QA and as an intermediate step before creating an installer.

### Windows: `exe` or `msi`?

- Choose **`exe`** if the product wants an executable installer, fitting a workflow where users download and run the installer.
- Choose **`msi`** if you need a Windows Installer package, such as MSI-based deployment and application administration workflows.
- Both are **Windows outputs**, different from the `.exe` file that is the **launcher** inside the app image directory.
- To create both formats for the same application, you must run `jpackage` **twice**, once for each `--type` value.
- Do not assume MSI automatically solves the entire problem of auto-update, upgrade control, or code signing. Those requirements still need separate configuration, testing, and release processes.

### macOS: `dmg` or `pkg`?

- **`dmg`** suits a distribution model where users open a disk image and copy the `.app` application to their desired location. It **does not necessarily** have a PKG-style installation wizard.
- **`pkg`** is the macOS installation package format, suitable when a package-based installation workflow is required.
- Do not confuse `HelloApp.app` with being a `.pkg` itself. `.app` is an **application bundle**, which can reside inside a `.dmg` or be installed by a `.pkg`.
- For macOS releases, check **code signing** and **notarization** requirements according to your application's distribution policy. Choosing `dmg` or `pkg` does not automatically prove the artifact is properly signed or notarized.

### Linux: `deb` or `rpm`?

- **`deb`** is for machines and distribution channels that support DEB (Debian/Ubuntu and compatible systems).
- **`rpm`** is for machines and distribution channels that support RPM (Fedora/RHEL/openSUSE and compatible systems).
- Choose based on the **package management system on the target machine**. The word "Linux" alone is not enough to know whether users will use DEB or RPM.
- Running on a Linux operating system does not automatically mean every toolchain is present; building each format requires the appropriate additional tools on the build machine.
- Successfully generating a DEB/RPM file does not guarantee compatibility with every Linux distribution or version; installation and runtime dependencies must still be tested.

## 3. Checking Supported `--type` Values on the Build Machine

`jpackage` has a self-describing command:

~~~text
jpackage --help
~~~

The help output lists the **valid `--type` values for the environment running the tool**, along with options specific to that platform. This is the fastest way to verify the current build machine instead of copying a global list and guessing.

In an actual test run on **Windows with `jpackage 24.0.2`**, the package type section of `jpackage --help` displayed:

~~~text
Valid values are: {"app-image", "exe", "msi"}
~~~

The command **`jpackage --type deb`** on Windows was rejected with the message:

~~~text
Error: Invalid or unsupported type: [deb]
~~~

These two results only confirm the behavior **on Windows JDK 24 during the test run**, not an identical printout for Linux or macOS. On another operating system, the local `--type` list corresponds to that platform.

Reading `jpackage --help` checks **format support at the tool level**, but **does not prove all prerequisites are ready**. For example, on Windows, help may list `msi`, while the actual build command still fails if the machine lacks an appropriate **WiX Toolset**.

### Four Independent Conditions That Must Be True

| Condition | Verification question |
| --- | --- |
| **Correct OS** | Is the build machine Windows, macOS, or Linux matching the installer? |
| **Correct package type** | Does `jpackage --help` on that machine include the desired `exe/msi/dmg/pkg/deb/rpm`? |
| **Sufficient toolchain** | Are WiX, Debian/RPM tools, or required macOS tools installed in the right version? |
| **Correct application** | Are the JAR/module, main class, dependencies, compatible Java runtime/modules, and metadata present? |

If any one of the four conditions is false, do not treat the format's appearance in global Java documentation as proof that the build command will succeed.

## 4. The Default Format Is Not Necessarily the Desired Release Format

If `--type` is **not passed**, `jpackage` creates a package with a **platform-dependent default format** according to Oracle documentation:

| Build machine platform | `jpackage` default when `--type` is omitted |
| --- | --- |
| Windows | `exe` |
| macOS | `dmg` |
| Debian-based Linux | `deb` |
| Other Linux distributions per the default rule described in Oracle documentation | `rpm` |

Example on Windows:

~~~powershell
jpackage --name ExampleApp --input .\input --main-jar ExampleApp.jar
~~~

If other optional flags are omitted and the environment has the required toolchain, `jpackage` will default to creating an **EXE installer**, **not** an `app-image`, and it will not automatically choose MSI. On macOS, the default may be DMG; on Debian, DEB.

**CI/CD practice:** always specify `--type` explicitly, such as `--type msi` or `--type deb`. That way the workflow will not accidentally switch formats when moving to a different runner. Also specify `--name`, `--app-version`, and `--dest` explicitly so artifacts are easy to identify, classify, and deploy.

Do not use the default selection as a form of "auto-detection" for all users' package management mechanisms; the build system typically only knows **its own** environment, whereas users may be on various distros or companies using specific deployment policies.

## 5. Java 17: Example of Validating Format by Target OS

To make the support boundaries clear, you can write a small program that **only advises and validates formats**. It **does not run `jpackage`** and **does not replace toolchain checks**, but illustrates rejecting invalid choices right at configuration time.

Create the file **`PackageFormatChooserDemo.java`**:

~~~java
import java.util.List;
import java.util.Locale;

public class PackageFormatChooserDemo {
    static List<String> supported(String target) {
        return switch (target.toLowerCase(Locale.ROOT)) {
            case "windows" -> List.of("exe", "msi");
            case "macos" -> List.of("dmg", "pkg");
            case "linux" -> List.of("deb", "rpm");
            default -> throw new IllegalArgumentException("Unknown platform");
        };
    }

    static String select(String target, String requestedType) {
        if (!supported(target).contains(requestedType)) {
            throw new IllegalArgumentException(
                    "Unsupported installer type for " + target);
        }
        return requestedType;
    }

    public static void main(String[] args) {
        System.out.println("windows=" + String.join(",", supported("windows")));
        System.out.println("macos=" + String.join(",", supported("macos")));
        System.out.println("linux=" + String.join(",", supported("linux")));
        System.out.println("windowsSelected=" + select("windows", "msi"));
        System.out.println("linuxSelected=" + select("linux", "deb"));

        boolean rejected = false;
        try {
            select("windows", "deb");
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("windowsDebRejected=" + rejected);
        System.out.println("appImageIsNotInstaller=true");
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 PackageFormatChooserDemo.java
java PackageFormatChooserDemo
~~~

**Verified stdout:**

~~~text
windows=exe,msi
macos=dmg,pkg
linux=deb,rpm
windowsSelected=msi
linuxSelected=deb
windowsDebRejected=true
appImageIsNotInstaller=true
~~~

Explanation:

- `supported("windows")` returns the two native installer formats for Windows: `exe` and `msi`.
- `supported("macos")` and `supported("linux")` list the package types supported by Java documentation on those two platforms.
- `select("windows", "deb")` is rejected **before running the tool**, avoiding an impossible request on a Windows runner.
- The line `appImageIsNotInstaller=true` is a **fixed explanatory message** printed by the example program, not a variable checked by `jpackage`.
- The `select` method accepts a **target OS already determined by the caller**; it does not auto-detect distros or verify installation permissions. It also matches the type name strictly; input normalization can be added if the application needs to accept arbitrary strings.
- On Linux, getting `deb` or `rpm` in the list **does not mean both toolchains are ready** or that the package will install on the target distro. This is only a **platform-level** format selection step.

In a real pipeline, combine this mapping with running `jpackage --help`, checking the toolchain, and testing installation of the generated package.

## 6. Hands-on Windows Example: Building an App Image to Verify Before Choosing an Installer

When preparing to create an MSI or EXE, first ensure the packaged application **actually runs**. Below is a Java file example using Java 17 that builds a JAR and then creates an app image on Windows. It proves the launcher/runtime works before the installer packaging step.

Create the file **`FormatSelectionApp.java`**:

~~~java
public class FormatSelectionApp {
    public static void main(String[] args) {
        System.out.println("Launcher works on Windows");
        System.out.println("argumentCount=" + args.length);
    }
}
~~~

Open **Windows PowerShell** with `javac`, `jar`, and `jpackage` in `PATH`; run in the directory containing the source file:

~~~powershell
New-Item -ItemType Directory -Force -Path classes, input, out
javac --release 17 -encoding UTF-8 -d classes .\FormatSelectionApp.java
jar --create --file .\input\FormatSelectionApp.jar --main-class FormatSelectionApp -C classes .
jpackage --type app-image --name FormatSelectionApp --input .\input --main-jar FormatSelectionApp.jar --dest .\out --win-console
.\out\FormatSelectionApp\FormatSelectionApp.exe one two
~~~

**Actual launcher stdout:**

~~~text
Launcher works on Windows
argumentCount=2
~~~

On the Windows JDK 24 test machine, the verification step confirmed:

~~~text
appImageDirectory=True
launcherExists=True
runtimeExists=True
Launcher works on Windows
argumentCount=2
~~~

Key takeaway: the `jpackage --type app-image` command created the **`out\FormatSelectionApp` directory**, containing the `.exe` launcher and runtime. **This is not yet an EXE/MSI installer.** Only after the image runs properly should you decide on the native installer format appropriate for Windows users.

`--win-console` is a **Windows-only** option that allows the command-line example to print stdout to the console when running the launcher. Do not copy this option to Linux/macOS commands.

**Verification scope:** creating and running the **app image** executed successfully. The test environment did not have WiX tools in `PATH`; therefore, the MSI/EXE installer creation commands in the next section are **syntax guides per the documentation**, not results from actually generating MSI/EXE files.

## 7. jpackage Commands for Each Operating System

Assume the application has been compiled into `FormatSelectionApp.jar`, placed in the `input` directory, and has the proper `Main-Class` in its manifest. Choose **one line** for the format you want to create.

### Windows: EXE or MSI

~~~powershell
# Run on Windows with compatible WiX.
jpackage --type exe --name FormatSelectionApp --app-version 1.0 --input .\input --main-jar FormatSelectionApp.jar --dest .\installers --win-console

jpackage --type msi --name FormatSelectionApp --app-version 1.0 --input .\input --main-jar FormatSelectionApp.jar --dest .\installers --win-menu --win-shortcut
~~~

The two commands above are **documentation examples and were not executed to build installers**. The goal is the **same application** in two different Windows output formats. You can run both if the product needs two distribution channels, but one command does not create EXE and MSI simultaneously.

`--win-menu` and `--win-shortcut` are options for Start Menu/shortcut integration on Windows when creating an installer. `--win-console` is useful for console app examples; for a real GUI app, usually consider omitting it.

### Debian/Ubuntu: DEB

~~~bash
# Run on suitable Linux with DEB toolchain.
jpackage --type deb --name FormatSelectionApp --app-version 1.0 --input input --main-jar FormatSelectionApp.jar --dest installers
~~~

Requires a Linux build system and suitable Debian packaging tools. Oracle lists `fakeroot` as a prerequisite on Ubuntu. The expected output is a `.deb` package to be installed via a compatible package manager.

### RPM-based Linux: RPM

~~~bash
# Run on suitable Linux with RPM toolchain.
jpackage --type rpm --name FormatSelectionApp --app-version 1.0 --input input --main-jar FormatSelectionApp.jar --dest installers
~~~

According to Oracle documentation, Red Hat Linux environments require `rpm-build`. The expected output is an `.rpm` package, though dependencies and specific distro policies must still be verified before release.

### macOS: DMG or PKG

~~~bash
# Run on macOS; choose one distribution style.
jpackage --type dmg --name FormatSelectionApp --app-version 1.0 --input input --main-jar FormatSelectionApp.jar --dest installers

jpackage --type pkg --name FormatSelectionApp --app-version 1.0 --input input --main-jar FormatSelectionApp.jar --dest installers
~~~

The Linux/macOS commands **were not executed on the Windows test machine**; they are reference syntax aligned with Oracle documentation. For macOS, Xcode command-line tools are needed for certain signing operations (`--mac-sign`) and DMG icon customization. Adding `--type dmg/pkg` does not automatically sign or notarize.

**Do not run two commands concurrently into the same output directory if artifacts could be confused.** In CI, use separate destination directories by OS/format/version, for example `artifacts/windows-msi` and `artifacts/windows-exe`. These directory names are a project deployment convention, not a strict requirement of `jpackage`.

## 8. Prerequisites: Supported Type Does Not Mean Build Success

Oracle JDK 26 documentation specifies **building native packages on the target platform**, requiring the JDK, the application, and packaging support software.

| OS / format | Requirement to check |
| --- | --- |
| Windows `exe` / `msi` | **WiX Toolset** compatible with the JDK version; Oracle states WiX 3.0 or later is required, but check the exact support for the running JDK |
| Linux `deb` | Debian packaging tools; for instance, Oracle cites `fakeroot` for Ubuntu |
| Linux `rpm` | RPM packaging tools; for instance, Oracle cites `rpm-build` on Red Hat |
| macOS `dmg` / `pkg` | Tools provided by macOS; signing or icon customization may require Xcode command-line tools |

**Distinguish three categories of errors:**

1. **Unsupported type:** e.g., `--type deb` on Windows -> `jpackage` reports unsupported (verified).
2. **Supported type but missing toolchain:** e.g., `--type msi` on Windows without compatible WiX -> cannot build MSI; this is not automatically a Java source error.
3. **Sufficient toolchain but mispackaged application:** missing JAR, wrong `--main-jar`, missing main class, incompatible Java modules/native dependencies, or invalid options -> error in packaging inputs/configuration.

Do not try to solve the first category merely by installing another OS's toolchain. For example, installing `dpkg` on Windows does not mean `jpackage` officially supports cross-building native Linux DEBs on Windows.

### Practical Verification Steps

Before building, run on **each runner**:

~~~text
java -version
javac -version
jpackage --version
jpackage --help
~~~

On Linux, also check the tools matching the package manager (e.g., `fakeroot`, `rpmbuild`) per the pipeline. On Windows, verify WiX is properly installed and discoverable by `jpackage`. On macOS, check signing/notarization tools when required by the release process.

**Note:** some check commands only tell you a tool exists in `PATH`. To be sure, run an actual build and test-install the artifact: version requirements, permissions, dependencies, or environment conditions may differ.

## 9. If Releasing for Multiple OSes, Design a Build Matrix

Common practice in CI:

| Job / runner | Artifact type | Meaning |
| --- | --- | --- |
| Windows runner | `--type exe` | EXE installer |
| Windows runner | `--type msi` | Windows Installer package |
| macOS runner | `--type dmg` | Mac disk image |
| macOS runner | `--type pkg` | Mac installer package |
| DEB-compatible Linux runner | `--type deb` | Debian package |
| RPM-compatible Linux runner | `--type rpm` | RPM package |

Shared Java source/JARs and logic tests can be reused. However, each job must **create a runtime and launcher matching its OS/architecture**, and only then produce the native package.

Example pipeline plan (structural illustration, not a concrete CI config file):

~~~text
Build & test application
  ├─ Windows: prepare JDK + WiX
  │    ├─ jpackage --type exe
  │    └─ jpackage --type msi
  ├─ macOS: prepare JDK + native packaging tools
  │    ├─ jpackage --type dmg
  │    └─ jpackage --type pkg
  └─ Linux: prepare JDK + distro packaging tools
       ├─ jpackage --type deb
       └─ jpackage --type rpm
            ↓
     OS-specific install/launch QA
            ↓
     Approved release artifacts
~~~

Do not expect a single Windows job to produce all six formats just because `jpackage` globally lists all possible `--type` values. If the project supports **multiple CPU architectures**, identify the appropriate runner/runtime for each architecture rather than treating format names as sufficient.

**When are all formats unnecessary?** If users are exclusively enterprise Windows environments requiring MSI, there is no need to build `dmg` or `rpm`. If distributing a Linux utility only for Debian-based systems, DEB alone may suffice. Formats should derive from the **actual platform scope supported by the product**, not a checklist forcing every package to be built.

## 10. App Image Is a QA Option, Not a Replacement for Native Installers

Creating an app image is a way to test before spending time building an installer:

~~~bash
jpackage --type app-image --name ExampleApp --input input --main-jar ExampleApp.jar --dest image-output
~~~

On Windows, the output is a directory containing the `ExampleApp.exe` launcher and runtime; on macOS, an `.app` bundle; on Linux, an application directory tree with a launcher. You can run the launcher to check the classpath, Java modules, resources, JVM options, and dependencies.

From a tested image, you can use a two-stage workflow:

~~~text
Application JAR/module
         |
         v
jpackage --type app-image
         |
         v
Verify launcher and runtime
         |
         v
jpackage --type <installer type> --app-image <image path>
         |
         v
Native installable package
~~~

Use `--app-image` with the proper platform syntax; do not combine `--app-image` and `--runtime-image` in the same command when building an installer from an image. To change the runtime, select the runtime earlier when creating the image. **An app image itself does not have installed/uninstalled states like a native installer.**

**Do not equate with native compilation:** a native launcher does not mean Java classes have been fully compiled into JVM-less machine code. `jpackage` bundles a Java runtime inside the image and installer; tools like GraalVM Native Image are a different topic.

## 11. Post-Build Artifact Checks: From "Right Extension" to "Installs and Runs"

**Having the right file extension is not enough to declare validity.** A release pipeline should check:

### Artifact Level

- The generated file type matches `--type` and the target OS/format.
- Metadata includes application name, version, vendor, and description if required by the workflow.
- The OS/CPU architecture matches, and the application and bundled Java runtime are compatible.
- Signatures of the installer/app bundle and the download source comply with release policy; checksums are only useful if distributed from a trusted source.
- Artifacts are stored/named by platform/format/version to avoid confusing an EXE launcher with an EXE installer.

### Installation Level

- Can be **installed** on a clean machine without a separate development JDK.
- Shortcuts/menus/file associations are created properly **if configured**.
- The application runs via the launcher after installation, uses the right JVM options, and has all required Java modules.
- The installation directory and read/write permissions are valid for the target user.
- Can be **uninstalled**, retaining or removing user data according to specification.
- Can be **upgraded** from a previous version; do not test only fresh installs.

### Functional Level

- Network/database connections, file I/O, locale, timezone, fonts, TLS, and native libraries work on the target OS.
- The application does not accidentally depend on `JAVA_HOME` or the build machine's JDK.
- Logging and error handling work in the real installed environment.
- When changing the bundled Java runtime version, re-test relevant modules or service providers.

Starting with JDK 25, Oracle documentation notes that runtimes generated by `jpackage` no longer automatically include **service bindings** as in earlier versions; applications relying on `ServiceLoader` may need to configure `--jlink-options --bind-services` per the documentation and re-test. This is an example showing that **choosing the right installer type still does not guarantee the runtime has all capabilities the application needs**.

## 12. Common Mistakes and How to Fix Them

**Mistake 1 — Choosing `--type deb` on Windows.**  
Unsupported. Run DEB builds on Linux with appropriate tools.

**Mistake 2 — Choosing `--type dmg` on Linux.**  
Unsupported. Use a macOS runner to build DMG.

**Mistake 3 — Assuming every Linux system should use DEB.**  
Incorrect. Choose DEB or RPM based on the supported user distro/package manager.

**Mistake 4 — Omitting `--type` in CI.**  
May yield a different default format when switching runners. Specify `--type exe/msi/deb/rpm/dmg/pkg` explicitly.

**Mistake 5 — Confusing `--type app-image` with an installation package.**  
An app image is a runnable launcher/app/runtime, not a native installer. Another packaging step is needed if users want OS-level installation.

**Mistake 6 — Confusing the two `.exe` files on Windows.**  
The EXE launcher inside the image and the EXE installer created by `--type exe` are two different artifacts.

**Mistake 7 — Seeing `msi` in `--help` and assuming WiX is unnecessary.**  
Incorrect. `--help` confirms which package types are permitted on the OS, not whether toolchain prerequisites are met.

**Mistake 8 — Thinking a single `jpackage` run can output both MSI and EXE.**  
To produce multiple formats, you must run **once per type**.

**Mistake 9 — Building a package without test-installing it.**  
File existence does not prove install/uninstall/upgrade workflows succeed.

**Mistake 10 — Assuming macOS DMG and PKG install the same way.**  
Incorrect. DMG is a distribution disk image, whereas PKG is a macOS installer package.

**Mistake 11 — Thinking `--release 17` determines the bundled Java runtime.**  
Incorrect. `javac --release 17` controls bytecode/API level at compile time; the runtime used when `jpackage` creates an image depends on the packaging JDK or `--runtime-image`.

**Mistake 12 — Thinking native packages self-sign and auto-update.**  
No. Code signing, notarization, auto-update, upgrade policies, and CI releases must be designed separately.

**Mistake 13 — Thinking having a runnable JAR is enough.**  
You must verify the launcher, native libraries, modules, permissions, and post-install behavior on the target machine.

**Mistake 14 — Thinking you can "emulate" macOS with a target flag.**  
There is no `--target-os macos` option to create native Mac installers from Windows within the supported `jpackage` workflow.

## 13. Self-Check Questions

**Question 1.** Can you run `jpackage --type msi` on Linux?  
**Answer:** Not officially supported. MSI is a Windows format requiring a Windows runner.

**Question 2.** Do Ubuntu and Fedora usually use the same `jpackage` package format?  
**Answer:** Usually not. Debian/Ubuntu use DEB; Fedora/RPM-based distros use RPM.

**Question 3.** On Windows, `jpackage --help` lists `app-image, exe, msi`. Does this prove WiX is installed?  
**Answer:** No. The list indicates formats valid for the OS; installer creation tools are still required.

**Question 4.** If `--type` is omitted on macOS, what is the default native format according to Oracle?  
**Answer:** `dmg`. In CI, specify `--type dmg` explicitly.

**Question 5.** To create both MSI and EXE for the same Windows application, how many `jpackage` invocations are needed?  
**Answer:** At least **two**, once for each `--type` value.

**Question 6.** Does `--type app-image` create a native installer?  
**Answer:** No. It creates an image containing a launcher, application, and runtime for direct execution.

**Question 7.** Can a Windows app image be used for a macOS installer?  
**Answer:** No. The image contains a Windows launcher and runtime and cannot be converted into a Mac build simply by changing the type.

**Question 8.** Why is a successfully generated `.dmg` not enough to declare a macOS release ready?  
**Answer:** You still need to test mounting/copying/launching, permissions, compatibility, and signing/notarization if applicable.

**Question 9.** If `jpackage --type deb` returns an unsupported error on Windows, do you need to modify the JAR contents?  
**Answer:** Not necessarily. Move the build to a suitable Linux environment; the error concerns OS/format support, not proof that the JAR is faulty.

**Question 10.** Once a Java runtime is bundled, can you skip checking `ServiceLoader`/modules?  
**Answer:** No. The runtime image needs all modules and service bindings for real functionality; `jlink/jpackage` rules can change between JDK versions.

## Official Documentation

- **Oracle JDK 26 – Packaging Overview**: OS and native formats table (Windows `exe/msi`; macOS `dmg/pkg`; Linux `deb/rpm`), target-platform build requirement, additional toolchains: https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html
- **Oracle JDK 25 – Basic Packaging**: platform defaults (Windows `exe`, macOS `dmg`, Debian `deb`, other Linux `rpm`), `--name`, `--app-version`, and `--dest`: https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html
- **Oracle JDK 26 – jpackage Command**: usage of `--type`, `--input`, `--main-jar`, `--module`, and platform options: https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html
- **Oracle JDK 25 – Packaging Overview**: Java runtime, prerequisites, and `jpackage` service binding changes since JDK 25: https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html
- **Oracle JDK 17 – jpackage Command**: stabilized syntax for Java 17+: https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html
- **OpenJDK JEP 392 – Packaging Tool**: `jpackage` official since JDK 16, replacing the old incubating workflow: https://openjdk.org/jeps/392