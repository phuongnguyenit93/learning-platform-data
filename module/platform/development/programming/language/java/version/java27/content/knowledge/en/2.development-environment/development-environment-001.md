# Choosing a Distribution and Installing a Suitable JDK for Java 27

Java 27 has been officially released. To compile and run programs with this version, you need to install a **JDK 27** that matches your operating system and computer architecture. There are multiple JDK vendors; distributions can differ in update schedules, terms of use, supported platforms, and support services, even though they all target Java SE 27.

This article focuses on distributions still maintained as of **November 27, 2026**. When downloading a JDK, re-check the update version and platform list on the vendor's official website because installation packages can change over time.

## 1. Distinguishing Java Versions from JDK Distributions

**Java 27** refers to the version of the Java platform. A **JDK distribution** is the toolkit built, packaged, and updated by a vendor, such as Oracle JDK, Eclipse Temurin, or Amazon Corretto.

A JDK used for development typically includes:

- `java`: launches a Java program.
- `javac`: compiles `.java` source code into `.class` bytecode.
- `jshell`: interactively evaluates Java expressions and code snippets.
- Packaging, inspection, documentation, and diagnostic tools such as `jar`, `javadoc`, `jcmd`, and `jstack`.
- The standard library and required Java runtime environment.

Therefore, when learning programming or building applications, choose a **JDK** package, not just a minimal runtime environment. You do not need to install a separate JRE to have the `javac` compiler.

Vendors may release JDKs with different build numbers. For example, for the same November 2026 Java 27 update branch, Oracle JDK and Temurin may display `27.0.1.1+4`, while Amazon Corretto displays `27.0.1.1.4`. Compare the Java version, vendor, and build information instead of assuming the version string must be identical.

## 2. Understanding the Java 27 Release Cycle Before Choosing

JDK 27 was officially released on **September 15, 2026**. The security and bug-fix update `27.0.1.1` was released on **November 17, 2026**; this is the update to prioritize for a fresh installation at the time of writing.

Java 27 is a **Feature Release**, not an LTS release. Java 25 is currently the latest LTS release. According to the OpenJDK release schedule, JDK 28 is expected to replace JDK 27 in March 2027; the exact support schedule also depends on the JDK vendor you choose.

Decide based on your goal:

| Need | Suitable Choice |
|---|---|
| Learning and practicing Java 27 features specifically | JDK 27, always using the latest update from the vendor |
| A project or assignment requiring compilation/execution on Java 27 | JDK 27, and configure the IDE and build tools to use this same version |
| Choosing a platform for a system needing a long maintenance cycle | Consider Java 25 LTS, unless technical requirements mandate Java 27 |
| Testing upgrade compatibility | Install JDK 25 LTS and JDK 27 side by side, then select the JDK per project |

Do not choose Java 27 for a long-term system merely because it has a higher version number. With a Feature Release, the development team needs a plan to update to the next version when the vendor's support cycle ends.

## 3. Available JDK 27 Distributions

The options below all have official JDK 27 builds. Download directly from the vendor's site and read the terms applicable to the specific distribution, version, and intended use.

| Distribution | Characteristics | When to Choose |
|---|---|---|
| **Eclipse Temurin** | OpenJDK builds provided by Eclipse Adoptium; binaries are tested and provided free of charge without use-case restrictions according to the project's announcements. Installers and packages are available for multiple operating systems. | A suitable default choice for learners and development teams needing a widely used OpenJDK JDK with no specific requirements from another vendor. |
| **Amazon Corretto** | Free, multi-platform, production-ready OpenJDK distribution. AWS announces support for Corretto 27 until April 2027. Includes packages for macOS Intel x64 and Apple Silicon ARM64. | Suitable when the project runs on AWS or the organization has standardized update and operations workflows on Corretto. Also a good choice for Intel Macs needing JDK 27. |
| **Oracle JDK** | JDK released by Oracle with official installers and installation guides for Windows, macOS, and Linux. Oracle announces JDK 27 is free to use in production and redistribute under the Oracle No-Fee Terms and Conditions until March 2027. | Suitable when the project uses the Oracle ecosystem, needs to follow Oracle documentation or support processes, or the organization has chosen Oracle JDK. |

### Quick Selection by Scenario

- **No project or enterprise requirement yet:** choose Eclipse Temurin 27.
- **Application deployed on AWS:** you can choose Amazon Corretto 27 to align development and production JDKs.
- **Need Oracle JDK or commercial support from Oracle:** choose Oracle JDK and verify the current terms of use.
- **Using an Intel Mac:** prioritize Amazon Corretto 27 or another distribution with macOS x64 binaries. Eclipse Temurin 27 currently does not publish a macOS x64 build; the Oracle JDK 27 download page currently also lists only a macOS ARM64 package.
- **Need a long support window:** evaluate JDK 25 LTS and the vendor's support schedule before finalizing the platform.

No single vendor is always best for every project. Prioritize a distribution that the development team can update regularly, whose terms of use are well understood, and that is used consistently across development, testing, and deployment environments.

## 4. Identifying Your Operating System and CPU Architecture

Before downloading, identify your operating system and CPU architecture accurately. Downloading the wrong architecture can prevent the installer from running or the JVM from starting.

| Platform | Common Identifiers | Package to Look For |
|---|---|---|
| Windows on 64-bit Intel/AMD | `x64` or `AMD64` | Windows x64, typically `.msi` or `.exe` |
| macOS on Apple Silicon | `arm64` or `aarch64` | macOS ARM64 / AArch64, typically `.pkg` or `.dmg` |
| macOS on Intel | `x86_64` | macOS x64; verify whether the vendor publishes Java 27 for this architecture |
| Linux on 64-bit Intel/AMD | `x86_64` | Linux x64, typically `.deb`, `.rpm`, or `.tar.gz` |
| Linux on 64-bit ARM servers | `aarch64` or `arm64` | Linux ARM64 / AArch64, choose the package format matching your Linux distribution |

You can check your architecture with the following commands:

```powershell
# Windows PowerShell
$env:PROCESSOR_ARCHITECTURE
```

```bash
# macOS or Linux
uname -m
```

On Windows, `AMD64` typically corresponds to the x64 package; `ARM64` corresponds to the ARM64 package if the vendor publishes one. On macOS, `arm64` is Apple Silicon and `x86_64` is an Intel Mac. On Linux, `x86_64` and `aarch64` are the two common 64-bit architectures.

## 5. Downloading JDK 27 from Official Sources

Official download pages:

- [Eclipse Temurin 27](https://adoptium.net/temurin/releases/?version=27)
- [Amazon Corretto 27](https://docs.aws.amazon.com/corretto/latest/corretto-27-ug/downloads-list.html)
- [Oracle JDK 27](https://www.oracle.com/java/technologies/downloads/)

When opening the download page, select in order:

1. **Version:** 27.
2. **Package:** JDK.
3. **Operating System:** the operating system in use.
4. **Architecture:** x64 or ARM64 matching your machine.
5. **Installer/Package Type:** the format appropriate for your operating system, such as MSI on Windows, PKG on macOS, or DEB/RPM on Linux.

If multiple updates are available, choose the latest update in the 27 branch. As of November 27, 2026, choose update `27.0.1.1` or the corresponding build released by the vendor. Do not download Early Access or nightly builds for standard learning and development environments.

Download only from official websites or official package repositories. If the vendor publishes a SHA-256 checksum or digital signature, use it to verify the downloaded file before installing, especially when deploying across multiple machines or servers.

## 6. Installing on Windows

The example below uses Eclipse Temurin 27 on Windows x64. If you choose Oracle JDK or Corretto, download the corresponding Windows x64 installer from its site; the installer steps are similar.

1. Open the [Temurin 27 download page](https://adoptium.net/temurin/releases/?version=27), select `JDK`, `Windows`, `x64`, and the `MSI` package.
2. Open the downloaded `.msi` file to launch the installer.
3. Accept the license terms if you agree.
4. On the options screen, enable adding the JDK to `PATH`. Also enable updating the `JAVA_HOME` environment variable if the installer provides this option.
5. Complete the installation, close any open terminal windows, and open a new PowerShell window.

Verify:

```powershell
java -version
javac -version
where.exe java
$env:JAVA_HOME
```

The first two commands should display Java version 27. `where.exe java` shows which `java.exe` files Windows finds in `PATH` order. If the result points to an older JDK, check the directory order in `PATH`.

### Setting `JAVA_HOME` Manually

If `JAVA_HOME` was not created automatically:

1. Open **Settings** and search for **Edit the system environment variables**.
2. In the **System Properties** window, select **Environment Variables**.
3. Create a `JAVA_HOME` variable pointing to the JDK 27 root directory, for example an installation directory under `C:\Program Files\Eclipse Adoptium\`. Use the actual directory name on your machine.
4. Edit the `Path` variable and add `%JAVA_HOME%\bin`.
5. Save the changes and open a new terminal to verify again.

`JAVA_HOME` must point to the JDK root directory; do not append `\bin` to its value. The actual path varies by vendor and update version.

## 7. Installing on macOS

### Apple Silicon Macs

1. Open the [Temurin 27 download page](https://adoptium.net/temurin/releases/?version=27).
2. Select `JDK`, `macOS`, `AArch64`, and the `PKG` package.
3. Open the `.pkg` file, follow the wizard, and complete the installation.
4. Open a new Terminal and verify:

```bash
java -version
javac -version
/usr/libexec/java_home -V
```

If you need to select JDK 27 for the current terminal:

```bash
export JAVA_HOME=$(/usr/libexec/java_home -v 27)
export PATH="$JAVA_HOME/bin:$PATH"
```

To apply this to future Terminal sessions, add the two `export` lines to `~/.zshrc` if you use zsh, then run `source ~/.zshrc` or open a new Terminal.

### Intel Macs

Eclipse Temurin 27 does not provide macOS x64 binaries. Choose a distribution that has a Java 27 package for `x86_64`, such as Amazon Corretto 27. On the Corretto page, download the macOS x64 `.pkg` package, install it via the wizard, and run the verification commands above.

Do not choose an ARM64 package for an Intel Mac. If a vendor does not list macOS x64 on the Java 27 download page, treat that architecture as unsupported by that vendor for this version.

## 8. Installing on Linux

Choose the right package format for your operating system:

- Debian or Ubuntu: download the `.deb` package for Linux x64 or AArch64 accordingly.
- Fedora, RHEL, or RPM-compatible systems: download the `.rpm` package for your architecture.
- Systems without a suitable DEB/RPM package: use the `.tar.gz` archive from the official download page and follow the vendor's installation instructions.

Example of installing a downloaded DEB package on Debian/Ubuntu:

```bash
sudo apt install ./ten-goi-jdk-27.deb
```

Example of installing an RPM package on Fedora/RHEL:

```bash
sudo dnf install ./ten-goi-jdk-27.rpm
```

Replace the sample filename with the actual name of the downloaded package. If you want to install and update via the Eclipse Adoptium repository, follow the repository configuration guide on the [Adoptium Linux installation page](https://adoptium.net/installation/linux/); the JDK package name takes the form `temurin-27-jdk` once the corresponding repository is configured.

Verify after installation:

```bash
java -version
javac -version
which -a java
```

If you need to set `JAVA_HOME`, get the JDK root directory path from the vendor's installation location and configure it in the current shell:

```bash
export JAVA_HOME=/duong/dan/toi/jdk-27
export PATH="$JAVA_HOME/bin:$PATH"
```

Replace `/duong/dan/toi/jdk-27` with the actual path on your machine. To persist this, add these lines to your shell configuration file, such as `~/.bashrc` or `~/.zshrc`, then open a new terminal.

## 9. Verifying the JDK Is Ready

Run both `java` and `javac`:

```bash
java --version
javac --version
jshell --version
```

The output should show version branch **27**. The detailed string may differ between Oracle JDK, Temurin, and Corretto. If `java` is version 27 but `javac` is not found or belongs to a different version, check `JAVA_HOME` and the order of `PATH`.

You can also test with a small program. Create a file `Hello.java`:

```java
class Hello {
    public static void main(String[] args) {
        System.out.println("Java 27 is ready");
    }
}
```

Compile and run:

```bash
javac Hello.java
java Hello
```

If the terminal prints `Java 27 is ready`, the JDK can compile and run a basic Java program.

## 10. Troubleshooting Common Installation Issues

| Symptom | Common Cause | Resolution |
|---|---|---|
| Terminal reports `java` not found | The JDK's `bin` directory is not in `PATH`, or the terminal has not loaded the new environment variables | Check `PATH`, add `%JAVA_HOME%\bin` on Windows or `$JAVA_HOME/bin` on macOS/Linux; open a new terminal |
| `java` runs but `javac` does not exist | Pointing to a runtime-only environment or `PATH` does not point to a JDK | Install a JDK package and verify `JAVA_HOME` points to the JDK root directory |
| `java -version` shows an older version | The machine has multiple JDKs and an older path appears earlier in `PATH` | Use `where.exe java` on Windows or `which -a java` on macOS/Linux to find which installations are invoked; reorder `PATH` |
| Installer reports wrong architecture or incompatibility | Downloaded the wrong x64/ARM64 package or the vendor does not release a package for that OS | Check architecture with `uname -m` or `$env:PROCESSOR_ARCHITECTURE`, then re-download the right package |
| IDE runs a different version than the terminal | The IDE or project configuration selects a separate JDK | Select JDK 27 in the corresponding Project SDK/Gradle JVM/Maven JDK setting for your IDE and build tool |
| Updated JDK but terminal still uses the old version | Environment variables or system links still point to the old version | Re-check `JAVA_HOME`, `PATH`, and the OS mechanism for selecting JDK versions |

When a machine has multiple JDKs, specify the version clearly per project. There is no need to uninstall other JDKs if they still serve maintained projects; what matters is that the IDE, build tool, and runtime environment for each project all use the chosen version.

## 11. Official References

- [Oracle — Java Downloads](https://www.oracle.com/java/technologies/downloads/): current JDK versions, download packages, architectures, and Oracle No-Fee Terms and Conditions.
- [Oracle — JDK 27 Installation Guide](https://docs.oracle.com/en/java/javase/27/install/index.html): guide for installing Oracle JDK 27 on Windows, macOS, and Linux.
- [OpenJDK — JDK Releases](https://ops.java/releases/): release dates, update schedules, and support cycles for JDK branches.
- [Eclipse Adoptium — Temurin 27 Available](https://adoptium.net/news/2026/10/eclipse-temurin-27-available): announcement of Temurin 27 and note on not publishing a macOS x64 build.
- [Eclipse Adoptium — November 2026 security update](https://adoptium.net/news/2026/11/temurin-november-2026-cspu-java4shell): Temurin 27.0.1.1+4 patched in the November 2026 update cycle.
- [Eclipse Adoptium — Installation](https://adoptium.net/installation): guide for installing Temurin using OS-appropriate packages.
- [Amazon Corretto — Downloads for Corretto 27](https://docs.aws.amazon.com/corretto/latest/corretto-27-ug/downloads-list.html): installers and checksums for Windows, macOS, and Linux.
- [Amazon Corretto — FAQ](https://aws.amazon.com/corretto/faqs/): support schedule for Corretto 27 and LTS versions.

The versions, support schedules, architectures, and terms of use in this article were verified against information published up to **November 27, 2026**. Before actual deployment, re-check the vendor's release page to choose the latest update and currently effective terms.
