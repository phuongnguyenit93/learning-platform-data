# Verifying the JDK and OS Packaging Tools Before Running jpackage

> **Context:** Java 14 → *Application Packaging* → **Verifying the JDK and OS packaging tools**. The `jpackage` tool appeared as **incubating** in JDK 14–15 and became **official starting in JDK 16 (JEP 392)**. This lesson uses the current JDK 17+ workflow; do not use the outdated incubator module name or commands from Java 14–15.

## 1. Understand Output Types to Verify the Right Tools

`jpackage` takes a Java application's JAR or modules and creates an **application image** containing a launcher and Java runtime, or a native installer package for the operating system. There are two different verification levels:

- **`--type app-image`:** verifies the JDK, application/JAR configuration, and ability to create the runtime and launcher. On Windows it produces an `.exe` launcher, on macOS an `.app` bundle, and on Linux a directory containing the launcher. **This is not an installer package.**
- **Native installer:** uses `--type exe`/`msi` (Windows), `dmg`/`pkg` (macOS), or `deb`/`rpm` (Linux). Requires packaging tools of **that exact operating system** and sometimes code-signing tools as well.

According to Oracle, **each platform-specific format must be built on that platform itself**. `jpackage` is not a cross-compiler. To release for Windows, Linux, and macOS, run separate build jobs on each OS while also checking the CPU architecture (x86-64, ARM64, etc.) and target OS version.

| OS where `jpackage` runs | `app-image` | Supported Installers | Key Native Prerequisites |
| --- | --- | --- | --- |
| Windows | EXE launcher inside application image | `exe`, `msi` | **WiX Toolset** for installers |
| macOS | `.app` bundle | `dmg`, `pkg` | macOS packaging tools; Xcode Command Line Tools when signing or customizing icons |
| Linux | Launcher and runtime directory | `deb`, `rpm` | Distro-appropriate Debian/RPM build tools, e.g., `fakeroot`, `dpkg-deb`, `rpm-build` |

**Diagnostic principle:** having a working `java` command does not mean a full JDK is installed; having a working `jpackage` command does not mean WiX, `rpm-build`, `fakeroot`, or signing tools are installed; and successfully building an `app-image` **does not guarantee** an installer will build or install properly.

## 2. General Preflight: Confirm the Exact JDK Being Used

Before building, check five areas:

1. **Host:** OS name, OS version, CPU architecture, and where the CI job actually executes (not just the physical host name).
2. **JDK:** version and actual locations of `java`, `javac`, `jar`, `jlink`, and `jpackage`. All tools should come from the **same selected JDK installation**.
3. **Input:** built JARs/modules, main class or main module, resources, and external dependencies. `--input` and `--main-jar` paths must be valid.
4. **Native tools:** EXE/MSI, DMG/PKG, and DEB/RPM formats require different tools; verify accurately per type.
5. **Testing:** create an `app-image` and **run the launcher inside the image**. Only then try the installer, sign the package, and test on a clean machine.

### Purposes of the JDK Commands

| Command | Checks |
| --- | --- |
| `java --version` | Which Java runtime the shell will use |
| `javac --version` | Java compiler, helping detect environments with only a JRE or trimmed runtime |
| `jar --version` | JAR creation tool |
| `jlink --version` | Runtime image creation tool |
| `jpackage --version` | That `jpackage` exists and runs; the builder version |
| `jpackage --help` | Syntax/options supported by **this exact current version** |
| `java --list-modules` | Available JDK modules, including `jdk.jpackage` in a proper builder JDK |
| `jpackage --verbose ...` | Detailed logs during actual build runs to locate errors |

You do not need to call `jlink` manually in every project: `jpackage` typically uses `jlink` to create the runtime if `--runtime-image` is omitted. However, the final runtime still needs all modules and native dependencies required by the application.

### Distinguishing Compile Version from Bundled Runtime Version

~~~bash
javac --release 17 PackCheck.java
~~~

`--release 17` tells the compiler to use Java 17 semantics/APIs/class-file target. If you subsequently invoke `jpackage` from **JDK 24**, the auto-generated runtime image may contain JDK 24, **not JDK 17**. Explicitly decide both the **application runtime version** and the **packaging tool version**. Do not mix `javac` from JDK A, `java` from JDK B, and `jpackage` from JDK C unintentionally.

## 3. Windows: PowerShell Checks for JDK, PATH, and JAVA_HOME

Open PowerShell and run:

~~~powershell
# JDK commands currently resolved on PATH:
java --version
javac --version
jar --version
jlink --version
jpackage --version
jpackage --help

# Executable paths resolved by PowerShell:
Get-Command java, javac, jar, jlink, jpackage | Select-Object Name, Source

# If multiple installations exist, list all matches on PATH:
where.exe java
where.exe jpackage

# Check JAVA_HOME separately:
$env:JAVA_HOME
~~~

**How to interpret:**

- `jpackage --version` succeeding shows the tool can run in the current environment. It does not mean WiX is ready.
- `java` succeeds while `javac`/`jpackage` are not found: you may be pointing at a JRE/custom runtime image or a JDK missing tools, or PATH is misconfigured.
- If `Get-Command jpackage` resolves to a different JDK than `JAVA_HOME`, clarify the toolchain and fix PATH or invoke via absolute paths.
- PowerShell `Get-Command` and `where.exe` help inspect PATH; they do not replace actually running the commands.

When `JAVA_HOME` points to a **full JDK** directory:

~~~powershell
Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe')
Test-Path (Join-Path $env:JAVA_HOME 'bin\jpackage.exe')

& (Join-Path $env:JAVA_HOME 'bin\java.exe') --version
& (Join-Path $env:JAVA_HOME 'bin\jpackage.exe') --version
~~~

This is PowerShell syntax; `&` is the call operator needed when executing a path constructed from an expression or containing spaces. If `JAVA_HOME` is empty, `Join-Path` can error; **set the variable before running this snippet**.

### 3.1. Windows Installers Require WiX

Both `--type exe` and `--type msi` depend on **WiX Toolset**. Check whether the tools can be found by the shell:

~~~powershell
Get-Command wix, candle, light -ErrorAction SilentlyContinue |
    Select-Object Name, Source

# For WiX v4/v5, when the wix CLI is installed:
wix --version

# For WiX v3, check candle/light if present:
# candle.exe -?
# light.exe -?
~~~

- **WiX v3** typically provides `candle.exe` and `light.exe`.
- **WiX v4/v5** provides the `wix` CLI.
- If `Get-Command` returns nothing, WiX may not be installed **or may not be on PATH**. Verify the actual installation rather than jumping to conclusions.

**Modern version note:** before JDK 24, `jpackage` on Windows relied primarily on WiX **v3**; **starting in JDK 24**, Oracle notes support for **WiX v3, v4, and v5**. If using a Java 17/21 toolchain with WiX v5, do not assume compatibility. Choose mutually supported JDK/WiX versions or align the toolchain with project policy.

**Important:** Windows `--type app-image` **does not require WiX**, whereas `--type exe`/`msi` do. Use `app-image` to separate JAR/runtime/launcher errors from installer-creation errors.

## 4. Linux: Checking Distribution and Tools for DEB/RPM

Start with host and toolchain information:

~~~bash
uname -s
uname -m
cat /etc/os-release

command -v java
command -v javac
command -v jar
command -v jlink
command -v jpackage

java --version
javac --version
jpackage --version
jpackage --help
~~~

`uname -s` shows the OS type, `uname -m` shows the CPU architecture, and `/etc/os-release` identifies the distribution to pick the right package manager. `command -v jpackage` locates the executable on PATH; it **does not confirm native packaging tools are installed**.

Check according to output format:

~~~bash
# When planning to build DEB:
command -v dpkg-deb
command -v fakeroot

# When planning to build RPM:
command -v rpmbuild
command -v rpm
~~~

Oracle notes **`rpm-build`** is required on the Red Hat family when building RPMs and **`fakeroot`** is required on Ubuntu when building DEBs; check `dpkg-deb`/`rpmbuild` in your specific environment. Package installation names can vary by distro. Do not hardcode `apt` commands for all Linux systems.

**Example after the JAR is built:**

~~~bash
# Run on a Linux host suited for Debian packaging:
jpackage --type deb --name PackCheck \
  --input build/input --main-jar packcheck.jar \
  --main-class PackCheck --dest build/dist

# When an RPM is needed, run a separate jpackage command with --type rpm.
~~~

Do not use Linux `jpackage` to build Windows EXE/MSI installers. A Linux **container** running on a Windows host is still a Linux environment to `jpackage` inside the container.

### What to Verify After Building DEB/RPM

- Does it match the target **architecture** and OS/distro?
- Does the bundled runtime have any native system dependencies not already available on the target machine?
- Do install/uninstall operations through the package manager work with the expected permissions?
- When running the launcher from the installed path, does it load Java modules, JARs, resources, and JNI/native libraries?

A Linux directory tree generated by `--type app-image` **does not guarantee** it runs across all distros, glibc versions, or architectures.

## 5. macOS: Checking JDK, DMG/PKG Tools, and Code Signing

In Terminal (Bash or Zsh):

~~~bash
uname -s
uname -m

command -v java
command -v javac
command -v jar
command -v jlink
command -v jpackage

java --version
javac --version
jpackage --version
jpackage --help

# Related macOS tools:
command -v pkgbuild
command -v hdiutil
command -v codesign
~~~

If multiple JDKs are installed, you can check:

~~~bash
/usr/libexec/java_home -V
echo "$JAVA_HOME"
"$JAVA_HOME/bin/jpackage" --version
~~~

Run the last line only after `JAVA_HOME` is properly configured. Do not assume the IDE, terminal, and CI all use the same JDK.

| Target | Items to Verify |
| --- | --- |
| `--type app-image` | JDK and `.app` bundle runnable on the target macOS |
| `--type dmg` | Tools to create DMG, application bundle, and custom icon options if used |
| `--type pkg` | Native package tooling, install location, and permissions |
| Code signing/notarization | Developer identity, certificates, Xcode Command Line Tools, and signing/notarization workflow |

Per Oracle, **Xcode Command Line Tools** are required when specifying `--mac-sign` and when using `--icon` to customize the DMG image. Check with:

~~~bash
xcode-select -p
~~~

A successful result only indicates CLT is configured; it **does not prove** you have certificates, profiles, entitlements, or notarization permissions. Never treat a newly created `.dmg` as automatically code-signed.

Example once the JAR and appropriate toolchain are ready:

~~~bash
jpackage --type dmg --name PackCheck \
  --input build/input --main-jar packcheck.jar \
  --main-class PackCheck --dest build/dist
~~~

Other macOS options such as `--mac-sign` should only be used when the project already has a valid signing identity and key management process.

## 6. Complete Java 17+ Example: Build a JAR and Test `app-image`

To verify the JDK has all required tools, we create a console app with no external dependencies. **Run on each platform using its corresponding shell syntax**. Building an `app-image` helps rule out basic mistakes before attempting a native installer.

Create **`PackCheck.java`**:

~~~java
public class PackCheck {
    public static void main(String[] args) {
        System.out.println("PACKAGE_OK");
    }
}
~~~

### 6.1. Windows PowerShell

From the directory containing `PackCheck.java`:

~~~powershell
New-Item -ItemType Directory -Force -Path .\build\classes, .\build\input, .\build\dist | Out-Null

javac --release 17 -d .\build\classes .\PackCheck.java
jar --create --file .\build\input\packcheck.jar -C .\build\classes .

jpackage --type app-image --name PackCheck --input .\build\input --main-jar packcheck.jar --main-class PackCheck --dest .\build\dist --win-console

& .\build\dist\PackCheck\PackCheck.exe
~~~

### 6.2. Linux Bash

~~~bash
mkdir -p build/classes build/input build/dist
javac --release 17 -d build/classes PackCheck.java
jar --create --file build/input/packcheck.jar -C build/classes .

jpackage --type app-image --name PackCheck \
  --input build/input --main-jar packcheck.jar \
  --main-class PackCheck --dest build/dist

./build/dist/PackCheck/bin/PackCheck
~~~

### 6.3. macOS Terminal

~~~bash
mkdir -p build/classes build/input build/dist
javac --release 17 -d build/classes PackCheck.java
jar --create --file build/input/packcheck.jar -C build/classes .

jpackage --type app-image --name PackCheck \
  --input build/input --main-jar packcheck.jar \
  --main-class PackCheck --dest build/dist

./build/dist/PackCheck.app/Contents/MacOS/PackCheck
~~~

**Application launcher stdout on success:**

~~~text
PACKAGE_OK
~~~

- `javac --release 17` verifies the compiler and compiles code targeting Java 17.
- `jar --create` creates `packcheck.jar`. `--main-jar` in `jpackage` is the JAR name **inside `--input`**. `--main-class PackCheck` sets the entry point; this JAR does not need a `Main-Class` manifest entry because the option is passed explicitly.
- `jpackage --type app-image` combines the JAR with the launcher and bundled runtime. `--win-console` is **Windows-only** so a console application can display stdout.
- The launcher execution path **differs by OS**: Windows `PackCheck.exe`, Linux `bin/PackCheck`, macOS `PackCheck.app/Contents/MacOS/PackCheck`.
- If the output directory from a previous build already exists, the tool may refuse to create the app image. Use a new/clean build directory **intentionally** without overwriting other artifacts.
- These commands will not work on a machine lacking a suitable JDK 17+. There is no guarantee a single installer or runtime image works across all OSes.

**Actual verification result:** on Windows with JDK 24, the sequence `javac --release 17` → `jar` → `jpackage --type app-image --win-console` created the launcher; running the launcher printed `PACKAGE_OK` and exited with code 0. This is a check in one environment, **not a guarantee** that any Windows, Linux, or macOS installer will work if tools are missing.

## 7. After `app-image`: Building Native Installers Once Prerequisites Are Ready

### Windows with Compatible WiX

~~~powershell
jpackage --type msi --name PackCheck --input .\build\input --main-jar packcheck.jar --main-class PackCheck --dest .\build\dist --win-console

# Or run separately with --type exe if an EXE installer is needed.
~~~

Run only after verifying WiX. Do not add `--win-console` for GUI apps that do not use a console. Test both the installer and uninstaller on a clean machine; do not merely check that an `.msi`/`.exe` file appeared.

### Linux DEB or RPM

~~~bash
jpackage --type deb --name PackCheck \
  --input build/input --main-jar packcheck.jar \
  --main-class PackCheck --dest build/dist

# On an appropriate RPM distro/toolchain, use --type rpm instead of deb.
~~~

Building `deb` requires a Linux environment and DEB tools; `rpm` requires an RPM toolchain. Do not confuse `--type deb` with placing a bare JAR into a `.deb` without a runtime.

### macOS DMG or PKG

~~~bash
jpackage --type dmg --name PackCheck \
  --input build/input --main-jar packcheck.jar \
  --main-class PackCheck --dest build/dist

# Run separately with --type pkg if a .pkg installer is desired.
~~~

Packaging does not equate to code signing or notarization. For broad distribution, perform the security steps required by your distribution channel and macOS policies.

## 8. Using `jlink` and Verifying the Real Runtime Inside the Package

If `--runtime-image` is omitted, `jpackage` builds the runtime via `jlink`. This generally spares end users from installing a separate JVM, but **the runtime image is only correct when all required Java modules and native libraries are included**.

An application can build successfully yet its packaged launcher may miss a provider/module loaded indirectly via `ServiceLoader`, JNI, or reflection.

When supplying a pre-built runtime:

~~~bash
# Syntax illustration only; path/to/runtime must be a real runtime image.
jpackage --type app-image --name PackCheck \
  --input build/input --main-jar packcheck.jar \
  --main-class PackCheck --dest build/dist \
  --runtime-image path/to/runtime
~~~

Do not treat this as a runnable command without first creating an OS/architecture-matching `path/to/runtime`. To customize modules, review `--add-modules`, `--module-path`, `--jlink-options`, or use `jlink` deliberately.

**Detail applicable starting in JDK 25:** Oracle states that `jpackage` **no longer automatically includes service bindings** in the runtime image as in earlier releases; if the application actually depends on such service providers, check and use `--jlink-options` with `--bind-services` where appropriate, while preserving any required default options documented for the active JDK. This is why testing the **launcher inside the output** is necessary instead of merely checking that `jpackage` exists.

## 9. Designing CI/CD for Multiple Operating Systems

A cross-platform release pipeline should have separate jobs:

| Job | Runner | Checks |
| --- | --- | --- |
| `win-x64` | Windows x64 + JDK + WiX | JDK PATH, WiX version, app-image, EXE/MSI, install/uninstall |
| `macos-arm64` | macOS ARM64 + JDK, CLT if needed | App bundle, DMG/PKG, sign/notarize if required |
| `linux-deb` | Linux distro with `dpkg-deb`/`fakeroot` | App-image, DEB, install/uninstall, and runtime |
| `linux-rpm` | Linux distro with `rpmbuild` | App-image, RPM, install/uninstall, and runtime |

Each job should log **OS, architecture, java/javac/jpackage versions, package type, native tool versions, exit codes, and output paths**. Never expose signing keys, tokens, or passwords in logs. A package built on one runner cannot be considered valid on another platform without corresponding tests.

**Do not assume cross-packaging:** a Linux container running on a Windows host is still `jpackage` running inside Linux. If you need a Windows installer, you need a job actually running the tools on Windows.

## 10. Common Failure Table and Isolation Guide

| Symptom | Check First | Resolution |
| --- | --- | --- |
| `java --version` works, `jpackage` not found | PATH, full JDK, custom runtime, `JAVA_HOME` | Choose a JDK 17+ with tools, invoke the right executable |
| `javac` and `jpackage` from different JDKs | `Get-Command`/`command -v`, IDE/CI toolchains | Pin a consistent JDK for the build |
| Windows MSI/EXE reports auxiliary tool error | Is WiX installed, CLI on PATH, compatible version | Use compatible WiX/JDK; JDK 24+ supports WiX 4/5 |
| Windows `app-image` runs, MSI fails to build | Installer prerequisites/metadata | Keep `app-image` verification; inspect `--verbose` installer log |
| Linux DEB fails to build | `dpkg-deb`, `fakeroot`, distro | Install dependencies per distro/format |
| Linux RPM fails to build | `rpm-build`/`rpmbuild` | Prepare the RPM toolchain |
| macOS DMG/PKG or signing fails | `pkgbuild`, `hdiutil`, `xcode-select`, identity | Check tools and signing policy |
| Trying to build EXE from Linux | Wrong builder OS | Run the job on Windows |
| `--win-console` invalid | Running on Linux/macOS | Use only options from the platform's `--help` |
| JAR not found | `--input`, `--main-jar`, filename | Fix paths/inputs |
| Launcher appears but fails to start | Runtime missing module/provider/native library; wrong architecture | Run launcher; inspect `--runtime-image`, JAR, and dependencies |
| No GUI or stdout visible | Launcher config, platform, permissions, display | Check `--win-console`, GUI libs, and runtime environment |
| Package installs only on developer machine | OS/CPU/dependency/signing differences on target | Test on clean machines matching the support matrix |
| `--type app-image` says output already exists | Reusing output from a previous run | Use clean output directories and manage artifacts deliberately |

**Time-saving verification sequence:**

~~~text
1. Verify OS and architecture
2. Are java + javac + jar + jlink + jpackage working and from the same JDK?
   - No -> fix JDK, JAVA_HOME, PATH
3. Build JAR and create --type app-image, run launcher?
   - No -> inspect main-class, modules, runtime, libraries, output
4. Build installer on target OS with WiX / DEB / RPM / mac tools ready?
   - No -> inspect --verbose and native toolchain errors
5. Install/run/uninstall on a clean machine matching OS/architecture
~~~

`--help` confirms syntax, **not that native dependencies are ready**; `--verbose` and actual package-creation runs pinpoint the root cause.

## 11. Final Checklist and Exercises

**Pre-release checklist:**

- [ ] Exact OS and architecture of both build host and target are known.
- [ ] `java`, `javac`, `jar`, `jlink`, and `jpackage` are verified on the right toolchain.
- [ ] `JAVA_HOME`/`PATH` are checked; JDK versions do not drift between IDE and CI.
- [ ] Valid `--type` selected for the **running platform**.
- [ ] WiX checked for Windows EXE/MSI, DEB/RPM builders on Linux, pkg/dmg tools and CLT/signing as needed on macOS.
- [ ] JARs/modules, main class/module, resources, native libraries, and license/metadata prepared.
- [ ] `--type app-image` and the real launcher executed successfully.
- [ ] Target installer format tested for install/uninstall/upgrade per product policy.
- [ ] Bundled runtime, Java modules/service providers, and real dependencies verified.
- [ ] Package tested on a clean machine with the target OS/version and CPU.
- [ ] Tool versions, logs, and artifact hashes recorded; signing secrets kept out of logs.

**Practice exercises:**

1. Run `java --version`, `javac --version`, and `jpackage --version` on your machine. If the versions differ, explain their `PATH`/`JAVA_HOME` sources.
2. Create `PackCheck.java`, build the JAR, create an `app-image`, and run the launcher for your OS. Record the `PACKAGE_OK` output.
3. On Windows, inspect `Get-Command wix,candle,light`. Explain why having only WiX 5 may not satisfy a JDK 17/21 toolchain.
4. On Linux, explain the difference between building DEB and RPM, and why `jpackage` cannot build a Windows EXE directly on Linux.
5. On macOS, run `xcode-select -p` and explain why having CLT alone is not enough to sign/notarize.
6. An `app-image` builds successfully, but the installer reports a missing native tool. Propose a fix **without needlessly changing Java code**.
7. Compare `javac --release 17` with `jpackage` invoked from JDK 24: which JDK does the bundled runtime use?
8. Design a CI matrix for Windows, Linux, and macOS; what version details and tests should each job record?
9. An application using `ServiceLoader` runs normally in the IDE but misses a provider in a JDK 25 `app-image`; how will you inspect the runtime and `--bind-services`?

## 12. Authoritative References

- [Oracle JDK 25 – Packaging Overview and Packaging Pre-Reqs](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): per-OS requirements, app-image, bundled runtime, and the JDK 25 service-binding change.
- [Oracle JDK 25 – jpackage command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): `--type`, `--input`, `--main-jar`, `--runtime-image`, and package types.
- [Oracle JDK 17 – jpackage command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): usage on JDK 17.
- [OpenJDK JEP 392 – Packaging Tool](https://openjdk.org/jeps/392): `jpackage` stabilized since JDK 16.
- [Oracle JDK 24 Release Notes – WiX Toolset v4/v5](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): support for WiX 3, 4, and 5 starting in JDK 24.
- [Oracle JDK 25 – jlink command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): creating runtime images.

**Key takeaway:** **A full JDK + consistent toolchain**, **native packaging tools for the exact OS/format**, and **a tested launcher from `app-image`** are three separate verification layers. Modern `jpackage` packages applications on Windows, macOS, and Linux, but **does not support creating a native installer for a different OS on the same build host**.
