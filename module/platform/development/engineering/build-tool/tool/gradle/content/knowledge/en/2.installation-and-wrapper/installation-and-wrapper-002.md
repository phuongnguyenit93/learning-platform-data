# Installing Gradle Manually, via Version Managers, and Through IDEs

## Lesson Objectives

After this lesson, you will be able to: (1) choose a Gradle installation method suited to your operating system and use case; (2) manually install a Gradle distribution and configure the environment; (3) install or switch versions using a package/SDK manager; (4) configure IntelliJ IDEA, Eclipse, or VS Code to work with Gradle projects; (5) verify your setup and troubleshoot common issues.

**Distinguish this upfront:** Gradle is the build tool; **Gradle Wrapper** is a set of scripts inside each project that automatically uses the exact Gradle version specified by that project. If you open a project that already has **gradlew**, **gradlew.bat**, and **gradle/wrapper/gradle-wrapper.properties**, you normally **do not need a global Gradle installation**. Installing Gradle separately is useful when initializing a new project from the command line, testing a Gradle release, or administering a development machine. Once a project is created, switch to the Wrapper so the whole team and CI run the same version.

## 1. Preparing Before Installation

### 1.1. Check Existing Java and Gradle

Gradle runs on the JVM, so a compatible JDK is required. **Gradle 9.x requires JDK 17 or higher to run Gradle**; for projects using older or newer Gradle versions, check the [Java–Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html). The JDK version *running Gradle* can differ from the Java version the application is compiled for using Java Toolchains; do not confuse the two concepts.

On Linux/macOS (Terminal) or Windows (PowerShell/Command Prompt), check:

~~~text
java -version
javac -version
gradle --version
~~~

- **java -version** confirms the Java runtime; **javac -version** helps confirm a JDK is installed.
- If **gradle --version** works, check the displayed version and JVM before installing another copy.
- If **gradle** is not recognized, you cannot immediately conclude Gradle is absent: it may already be extracted without adding its **bin** directory to **PATH**.
- Check **JAVA_HOME** when you need to select a specific JDK. Its value must point to the **JDK root directory**, not to **bin** or a JRE directory.

Example ways to inspect environment variables:

~~~bash
# Linux/macOS
echo "$JAVA_HOME"
command -v java
command -v gradle
~~~

~~~powershell
# Windows PowerShell
$env:JAVA_HOME
Get-Command java
Get-Command gradle
~~~

**GRADLE_HOME** (optional) is where the Gradle installation is extracted. **GRADLE_USER_HOME** is the directory storing caches, user configuration, and Wrapper distributions (by default, usually the **.gradle** directory under your home directory). These serve two different purposes. For a globally installed Gradle, the distribution's **bin** directory must be on **PATH**; setting **GRADLE_HOME** alone without updating **PATH** is not enough to invoke **gradle** from anywhere.

### 1.2. Choosing an Approach

| Approach | Best suited when | Key considerations |
| --- | --- | --- |
| **Manual ZIP install** | You need exact control over the distribution, cannot use package managers, or are configuring a special environment | Manual extraction, managing PATH, updating, and cleaning up old versions |
| **SDKMAN!** | On Linux/macOS/WSL and want to install and switch among multiple Gradle versions | Supports a user default version and a temporary version per shell session |
| **Homebrew / Scoop / Chocolatey / winget** | You want quick installation and updates using an existing package manager | Repository versions may lag behind Gradle's latest stable release |
| **IDE + Gradle Wrapper** | Working on real projects in IntelliJ IDEA, Eclipse, VS Code, or Android Studio | The IDE may download Gradle for the project while the global **gradle** command still does not exist |

**Example version used in this article:** **9.9.0** (stable release listed on 2026-11-09). When practicing after this date, substitute a stable version compatible with your project from [Gradle Releases](https://gradle.org/releases/); do not arbitrarily upgrade the Wrapper of an active project.

## 2. Manual Installation from a ZIP Distribution

### 2.1. Download the Right Gradle Release

1. Open [https://gradle.org/releases/](https://gradle.org/releases/), choose the desired stable version, and download **Binary-only (bin)**. The **all** distribution includes documentation and source code; it is not required to run builds.
2. Download the corresponding **SHA-256** checksum file if you want to verify integrity. Compare the hash of the downloaded ZIP with the value published by Gradle; do not rely solely on the filename.
3. Obtain distributions only from official sources or trusted internal repositories. Remember that the ZIP contains a **gradle-9.9.0** directory, while the executables reside in **gradle-9.9.0/bin**.

Example SHA-256 verification inside the directory containing the ZIP file:

~~~bash
# Linux
sha256sum gradle-9.9.0-bin.zip

# macOS
shasum -a 256 gradle-9.9.0-bin.zip
~~~

~~~powershell
# Windows PowerShell
Get-FileHash -Algorithm SHA256 .\gradle-9.9.0-bin.zip
~~~

### 2.2. Linux and macOS: Extract and Set PATH

Assuming the ZIP was downloaded into **Downloads**, you can install it under your home directory without administrator privileges:

~~~bash
mkdir -p "$HOME/tools/gradle"
unzip "$HOME/Downloads/gradle-9.9.0-bin.zip" -d "$HOME/tools/gradle"

export GRADLE_HOME="$HOME/tools/gradle/gradle-9.9.0"
export PATH="$GRADLE_HOME/bin:$PATH"

gradle --version
~~~

These **export** commands apply only to the current terminal session. To make them persistent, add both **export** lines to the configuration file of the shell you actually use, typically **~/.zshrc** (zsh) or **~/.bashrc** (bash), then open a new terminal or reload the configuration. If you install multiple versions, keep each in its own directory and point **GRADLE_HOME** to the desired version. Prepending to **PATH** ensures your chosen version takes precedence over older ones.

You may also install under **/opt/gradle** or **/usr/local/gradle** according to machine policy, though creating those directories may require administrator privileges. There is no technical requirement to install in a system-wide location.

### 2.3. Windows: Extract and Set PATH

GUI method: extract **gradle-9.9.0-bin.zip** so you have **C:\Gradle\gradle-9.9.0**; open **System Properties → Advanced → Environment Variables**. Create **GRADLE_HOME = C:\Gradle\gradle-9.9.0** (optional), then add **%GRADLE_HOME%\bin** or **C:\Gradle\gradle-9.9.0\bin** to the **Path** variable. Open a **new** PowerShell/Command Prompt and run **gradle --version**.

You can test quickly in PowerShell before making permanent environment variable changes:

~~~powershell
# Assuming the ZIP is in the current account's Downloads folder.
$zip = Join-Path $HOME 'Downloads\gradle-9.9.0-bin.zip'
New-Item -ItemType Directory -Force -Path 'C:\Gradle' | Out-Null
Expand-Archive -LiteralPath $zip -DestinationPath 'C:\Gradle'

$env:GRADLE_HOME = 'C:\Gradle\gradle-9.9.0'
$env:Path = "$env:GRADLE_HOME\bin;$env:Path"

gradle --version
~~~

The **$env:** assignments above only modify the **current PowerShell session**. To persist them, use the **Environment Variables** UI or an environment configuration mechanism approved by your organization. Do not point PATH to the **gradle.bat** file; point it to the **bin directory** containing that file. If drive **C:** is restricted, extract into a user directory and adjust paths accordingly.

### 2.4. Verify Successful Manual Installation

~~~text
gradle --version
~~~

Correct output will show the **Gradle 9.9.0** header (or the version you chose) along with **Launcher JVM / Daemon JVM / OS** details. This is an example of the **fields to look for**, not a fixed literal output: build date, Java version, and OS will vary by machine.

On Windows, use **where.exe gradle**; on Linux/macOS, use **command -v gradle** (or **type -a gradle**) to see which executable takes precedence. If the result points to an old version, check the order of entries in **PATH**.

## 3. Installing via a Version Manager or Package Manager

Distinguish between the two categories: a **version manager** supports switching between SDK versions (such as SDKMAN!), whereas a **package manager** installs and updates packages from a repository (Homebrew, Scoop, Chocolatey, winget). Avoid installing through multiple tools at the same time unless necessary, as having multiple **gradle** paths on PATH easily causes version confusion.

### 3.1. SDKMAN! (Linux, macOS, WSL)

Install SDKMAN! following the [official guide](https://sdkman.io/install/) and open a shell where the **sdk** command is available. Then:

~~~bash
sdk version
sdk list gradle
sdk install gradle 9.9.0
sdk current gradle
gradle --version
~~~

Switch to an installed version for the **current terminal**:

~~~bash
sdk use gradle 9.9.0
gradle --version
~~~

Set the **default version for new shells**:

~~~bash
sdk default gradle 9.9.0
~~~

If you do not need to pin a version, **sdk install gradle** installs the stable version provided by SDKMAN! at that time. You can use a **.sdkmanrc** file and **sdk env** to select SDKs per project if your team standardizes on it; however, this does not replace the Gradle Wrapper committed in the repository. On Windows, SDKMAN! is typically used **inside WSL**; PATH and Gradle inside WSL belong to the Linux environment and do not automatically become native Windows commands.

### 3.2. Homebrew (macOS, some Linux setups)

If Homebrew is already installed:

~~~bash
brew install gradle
gradle --version
~~~

Update Homebrew-managed Gradle:

~~~bash
brew upgrade gradle
~~~

Homebrew manages formulas and command symlinks; manually setting **GRADLE_HOME** is usually unnecessary. When you need to lock a version for a project, prefer the **Wrapper**, because Homebrew formulas may be updated by the repository.

### 3.3. Windows: Choose One of winget, Scoop, or Chocolatey

The following commands are **three alternatives**, not three sequential steps. Use only a tool already installed and permitted on your machine:

~~~powershell
# Windows Package Manager (winget)
winget install --id Gradle.Gradle --exact
~~~

~~~powershell
# Scoop
scoop install gradle
~~~

~~~powershell
# Chocolatey
choco install gradle -y
~~~

After installing, open a new terminal and run **gradle --version**. To upgrade, use the corresponding mechanism such as **winget upgrade --id Gradle.Gradle --exact**, **scoop update gradle**, or **choco upgrade gradle -y**. Some environments require an elevated PowerShell for Chocolatey or follow specific package policies. Versions published on third-party repositories may lag behind official Gradle releases.

### 3.4. Pros and Cons of Each Tool

| Criterion | Manual ZIP | SDKMAN! | Package manager |
| --- | --- | --- | --- |
| Installs without external management tools | Yes | No | No |
| Switching multiple versions on one machine | Adjust paths manually | Built-in version switch commands | Depends on tool/package; not inherently convenient |
| Updates | Download, extract, and update PATH manually | Via sdk commands | Via package update commands |
| Exact Gradle version control | Pick the exact ZIP | Pick any available version | Depends on repository version |
| Suitability for team projects | Useful for setup/testing environments | Useful for individual developers | Convenient for personal machines; still run projects via Wrapper |

## 4. Working with Gradle Through an IDE

**An IDE with Gradle integration does not mean the gradle command is installed system-wide.** The IDE may download or use a Gradle distribution via the Wrapper or its own settings while an external terminal still reports **gradle** not found. Normally, you should **open the project at the root directory containing settings.gradle or settings.gradle.kts** and let the IDE import the Gradle model.

### 4.1. IntelliJ IDEA

1. Install a compatible JDK, choose **File → Open**, and select the Gradle project directory or Gradle build file; for a new project, choose **Gradle** in the project wizard.
2. Wait for IntelliJ to import/sync. Open **Settings/Preferences → Build, Execution, Deployment → Build Tools → Gradle** (label names may vary slightly across versions).
3. Under **Distribution / Use Gradle from**, prefer **Gradle Wrapper** based on **gradle-wrapper.properties**. When testing a manually installed Gradle, select **Local installation / Specified location** and point to the **gradle-9.9.0** root directory, not the **bin** folder.
4. Under **Gradle JVM**, choose a JDK compatible with the Gradle version being run; note that **Project SDK**, **Gradle JVM**, and Java Toolchain can be three separate selections.
5. In the **Gradle** tool window, run **Reload/Sync**, then run the **help** or **tasks** task. Running builds/tests via Gradle inside the IDE aligns more closely with terminal Wrapper commands when configurations match.

**When should you choose Local installation?** Only when you intentionally want to use the system Gradle for testing or when a project does not yet have a Wrapper. For team projects that already have a Wrapper, letting the IDE use the Wrapper reduces the risk of plugin/build logic version mismatches.

### 4.2. Eclipse IDE with Buildship

1. Make sure Eclipse includes **Buildship Gradle Integration** (bundled in some packages or installed via Eclipse Marketplace).
2. Choose **File → Import → Gradle → Existing Gradle Project** and point to the project root directory.
3. In the Gradle distribution option during import or in Buildship preferences, choose **Gradle Wrapper** if provided by the project; specify **Local Gradle installation** only if a manual install is needed.
4. Check which JDK Eclipse/Buildship uses to run Gradle, finish the import, and run a Gradle task from the UI.

Remember that **Eclipse Buildship** is an integration for importing and running Gradle projects. It does not indicate that the global Gradle CLI is on **PATH**. If import fails, run the Wrapper in a terminal to separate project errors from IDE configuration errors.

### 4.3. Visual Studio Code

1. Install a JDK and the required Java extensions; also install **Gradle for Java** from the Visual Studio Code Marketplace.
2. Open the **entire Gradle project folder** (not just a single Java file). The extension detects the Gradle configuration, imports the build model, and displays **Gradle Tasks** and related tools.
3. Wait for import/sync, then run **help**, **test**, or **build** in Gradle Tasks. You can open the integrated terminal to run the project's Wrapper script and compare results.
4. If the extension fails to import the project, check the Java runtime configured in VS Code, the build files, the Wrapper, and dependency download status. Gradle for Java focuses on Java projects and does not replace dedicated Android tooling.

Installing the extension **does not automatically put the global gradle command on PATH**. For projects with a Wrapper, the integrated terminal can still run **./gradlew** or **.\gradlew.bat** even when **gradle** is not recognized.

### 4.4. Android Studio

Android Studio integrates Gradle workflows for Android projects and typically uses the **Gradle Wrapper** and **Android Gradle Plugin** configured by the project. Do not upgrade the Wrapper to a newer Gradle version just because you installed a global release: **Android Gradle Plugin**, Gradle, and JDK versions must match compatibility requirements in the Android documentation. When sync fails, check the versions specified by the **project** first.

## 5. Practical Verification and Relationship to the Wrapper

### 5.1. On a Machine with Gradle Installed

In an empty directory for practice, run:

~~~bash
mkdir gradle-install-demo
cd gradle-install-demo
gradle init --type basic --dsl kotlin --project-name gradle-install-demo
gradle help
~~~

`gradle init` initializes a simple project and generates configuration/Wrapper files (the initializer may prompt additional questions depending on version). `gradle help` is a lightweight task confirming Gradle can read the project; on success, the output usually ends with **BUILD SUCCESSFUL**. Downloading dependencies may require network access on the first run.

Once the project has a Wrapper, **from the project root directory**:

~~~bash
# Linux/macOS
./gradlew --version
./gradlew help
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat --version
.\gradlew.bat help
~~~

- **gradle help**: uses the globally installed Gradle selected by PATH.
- **./gradlew help** or **.\gradlew.bat help**: uses the version declared by the project in **gradle/wrapper/gradle-wrapper.properties**. On first run, the Wrapper may download the distribution into cache.
- If the two commands report **two different versions**, that can be completely normal; the **Wrapper version** is the one that should be used for team project builds.
- When generating or changing the Wrapper for **your own project**, you can run **gradle wrapper --gradle-version 9.9.0 --distribution-type bin** (or the existing Wrapper command) and inspect the changes. For projects that already have a Wrapper, only bump the version after verifying compatibility and agreeing with the team.
- When adding the project to Git, normally commit **gradlew**, **gradlew.bat**, **gradle/wrapper/gradle-wrapper.jar**, and **gradle/wrapper/gradle-wrapper.properties**; they ensure others and CI can launch the exact Gradle version. Avoid editing the Wrapper JAR directly or assuming only one script file is needed.

### 5.2. Post-Installation Checklist

1. **java -version** and **javac -version** show an appropriate JDK; **JAVA_HOME** (if set) points to the JDK root directory.
2. **gradle --version** works if you installed Gradle globally and shows the expected version.
3. Opening a new terminal still recognizes **gradle** (confirming PATH was saved persistently).
4. If the project has a Wrapper, **./gradlew help** or **.\gradlew.bat help** runs successfully.
5. IDE sync/import succeeds; **Gradle JVM** in the IDE is compatible and **Gradle distribution** targets the right choice (Wrapper or local).
6. In team projects, build with the Wrapper before concluding that installing system Gradle "solved" a project issue.

## 6. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| **gradle: command not found** or **'gradle' is not recognized** | Not installed, bin directory missing from PATH, or terminal hasn't loaded new variables | Check **gradle-*/bin**, add to PATH, open a new terminal; use **command -v gradle** / **where.exe gradle** |
| **JAVA_HOME is set to an invalid directory** or Java not found | JAVA_HOME points to **bin**, a JRE, or a moved JDK | Point JAVA_HOME to the JDK root directory; re-run **java -version** / **javac -version** |
| **Unsupported Java / Gradle requires Java ...** | The JDK running Gradle is incompatible | Check Gradle version and [compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html); for Gradle 9.x use JDK 17+; also check **Gradle JVM** in the IDE |
| Machine reports **Gradle 8.x** despite installing 9.x | PATH prioritizes an older path or another package manager is active | Check **where.exe gradle** / **type -a gradle**, fix PATH order, or switch the active version in your version manager |
| Terminal builds succeed but IDE sync fails | IDE uses a different JDK/Gradle distribution or hits a plugin/repository error | Check **Gradle JVM**, choose Wrapper, inspect sync messages, and run the Wrapper in terminal |
| Wrapper fails to download Gradle | Proxy, DNS, TLS, network, cache write permissions, or invalid distribution URL | Check connectivity and **distributionUrl** in **gradle-wrapper.properties**, configure proxy for your environment, check cache/permissions; never download JARs from unknown sources |
| Build differs between two machines | Global/IDE local Gradle differs from project version; different JDK or dependencies | Use the same Wrapper; compare JDK and plugin/toolchain config; keep Wrapper in Git |
| **Permission denied** running **./gradlew** on Unix | Script lacks executable permission | For trusted projects, run **chmod +x gradlew** and commit the executable bit when needed |
| **gradle** works but **.\gradlew.bat** is missing | Wrong directory or project has no Wrapper | Move to the project root, check Wrapper files; do not alter an active project's structure without knowing its conventions |

**Security note:** verify checksums of manually downloaded ZIPs; prefer official sources, keep Wrapper JARs from trusted repositories, and avoid running scripts from unfamiliar projects without inspection. The first run may download Gradle and dependencies, so "running offline" only works when required components are already cached.

## 7. Choosing an Installation Method by Scenario

- **You cloned a company repo containing gradlew:** install a compatible JDK, run **./gradlew build** (Windows: **.\gradlew.bat build**), select Wrapper in your IDE; no need to install Gradle globally yet.
- **You want to learn Gradle CLI from scratch on macOS:** use Homebrew to start quickly, or SDKMAN! if you want to try multiple versions; after **gradle init**, use the Wrapper in practice projects.
- **You are on Windows without permission to install package managers:** download the official ZIP, extract to an allowed folder, configure PATH, and verify with **gradle --version**.
- **You use IntelliJ IDEA and gradle does not exist in external terminals:** you can still import and build via the Wrapper successfully. Only install global Gradle if you need the **gradle** command outside projects.
- **You switch between multiple projects using different Gradle versions:** each project should run its own Wrapper. A version manager helps for standalone CLI tasks, but do not override project versions via personal machine PATH.

## 8. Official References

- [Gradle — Installing Gradle](https://docs.gradle.org/current/userguide/installation.html): Java prerequisites, ZIP, package managers, and verification.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): role of Wrapper, file contents, running, and upgrading versions.
- [Gradle — Releases](https://gradle.org/releases/): releases, installers, and checksums.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java/JVM and Gradle compatibility.
- [SDKMAN! — Usage](https://sdkman.io/usage/): installing, temporarily using, and setting default SDK versions.
- [JetBrains — Gradle settings](https://www.jetbrains.com/help/idea/gradle-settings.html): choosing Wrapper/local distribution and Gradle JVM.
- [Eclipse Buildship](https://github.com/eclipse-buildship/buildship): Gradle integration for Eclipse.
- [Visual Studio Code — Java build tools](https://code.visualstudio.com/docs/java/java-build): Gradle for Java extension and import/build mechanics.

**Practical takeaway:** manual installation or package managers give you the **gradle** command on your machine; IDEs make importing and running builds convenient; and the **Wrapper** is the primary mechanism ensuring real-world projects use the exact Gradle version consistently.
