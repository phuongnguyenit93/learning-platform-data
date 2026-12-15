# Managing Multiple JDK Versions on a Development Machine

A development machine often needs multiple Java versions at the same time. A project under maintenance may require JDK 17 or 21, a new project may use JDK 25 LTS, while an experimental branch needs JDK 27 to test new features. Installing multiple JDKs is not difficult; the part that needs careful management is **selecting the right JDK for each project and each tool**, while ensuring the development team and CI machines use the same configuration.

In this article, JDK 25 is used as an example for the current LTS line and JDK 27 for the current feature release line at the time of writing (November 2026). JDK 27 has been officially released but is not an LTS release; feature releases have shorter support lifecycles. Therefore, use the version required by the project, and consider LTS for systems that require long-term maintenance. Release schedules and support windows also depend on the JDK vendor.

## 1. Understanding the Components Being Managed

### JDK, JRE, and JVM

- **JVM (Java Virtual Machine)** executes Java bytecode.
- **JRE (Java Runtime Environment)** provides the environment for running Java applications.
- **JDK (Java Development Kit)** includes the runtime environment and development tools such as `javac`, `jar`, `javadoc`, `jshell`, and `jlink`.

When developing applications, install a **JDK**. A standalone JRE may be sufficient to run an application, but it lacks the `javac` compiler and required development tools.

### Version, Vendor, and Distribution

Two installers with the same Java version number can still come from different vendors. Some common JDK distributions today include:

| Vendor / Distribution | When to Consider |
| --- | --- |
| Eclipse Temurin | Popular, free OpenJDK build with a clear update schedule |
| Oracle JDK | When the organization needs Oracle's distribution and support terms |
| Amazon Corretto | When needing an AWS-maintained distribution or consistency with AWS environments |
| Azul Zulu | When the organization has standardized on Azul or needs this vendor's platform options |
| Microsoft Build of OpenJDK | When the organization wants to use the OpenJDK build provided by Microsoft |

Choose a vendor based on your organization's support policy, target platforms, certification requirements, licensing, and security update process. Do not switch vendors arbitrarily across machines in the same build pipeline if the project depends on behavior or components specific to a distribution.

### LTS Releases and Feature Releases

Java releases on a six-month cadence. LTS releases receive longer support according to each vendor's policy; feature releases between LTS milestones typically have shorter support periods.

| Java Line | Role at Time of Writing | Appropriate Usage |
| --- | --- | --- |
| JDK 25 | Current LTS | Suitable platform for new projects needing long-term maintenance |
| JDK 27 | Latest feature release | Experimentation, learning, feature evaluation, and projects actively following the new release cadence |
| JDK 21, 17 | Previous LTS milestones | Maintaining and developing systems that still require these versions |

Do not infer the Java version a project needs solely from the latest available version. Check project, framework, library, build plugin, deployment environment, and support policy requirements before upgrading.

## 2. Distinguishing JDK Selection Layers

A computer can have multiple JDKs installed, yet each process uses only one specific Java environment at runtime. There are several independent configuration layers:

1. **OS and terminal configuration:** the `java` command is searched according to directory order in `PATH`. `JAVA_HOME` is often read directly by build tools and scripts.
2. **Version managers:** tools like mise or SDKMAN can switch JDKs per shell or project directory.
3. **IDE:** IntelliJ IDEA, Eclipse, and VS Code can select JDKs separately for the project, compiler, or build process.
4. **Build tool:** Gradle and Maven have toolchain mechanisms to specify the JDK for compilation, testing, and documentation generation.
5. **CI/containers:** pipelines or build images can specify a JDK independently of the development machine.

These layers may not match. For example, `java -version` in the terminal might show JDK 25, while IntelliJ IDEA still uses JDK 21 for Gradle; another Gradle task might compile with JDK 17 according to its toolchain configuration. Therefore, when encountering discrepancies between terminal, IDE, and CI, check each layer rather than looking only at a single `java -version` output.

Nor does `JAVA_HOME` automatically make the `java` command switch versions. The terminal only runs the intended JDK if that JDK's `bin` directory is placed with priority in `PATH`, or if a version manager has configured corresponding shim commands.

## 3. Installing and Managing Multiple JDKs

There are two main approaches: installing separate JDKs and choosing paths manually, or using a version manager to install and switch automatically. For teams working across multiple operating systems, a version management tool helps reduce configuration drift across machines.

### 3.1. Using mise for Per-Project Management

[mise](https://mise.jdx.dev/) supports Windows, macOS, and Linux. This tool can install JDKs from multiple vendors, set `JAVA_HOME` according to the version chosen by the project, and store configuration in a `mise.toml` file.

After installing mise according to the official instructions for your operating system and activating the corresponding shell, open a terminal in the project directory and run:

```bash
# Install and select the latest Temurin build in the Java 25 line for the project.
mise use java@temurin-25

# Check Java and the compiler currently selected by mise.
mise exec -- java -version
mise exec -- javac -version

# View installed Java versions.
mise ls java
```

To select JDK 27 for another project, run the command inside that project's directory:

```bash
mise use java@temurin-27
```

The `mise use` command installs any missing version and writes the version requirement to the project configuration. You can commit `mise.toml` to Git so team members share the version requirement. Specifying the vendor, such as `temurin`, helps avoid each machine picking a different distribution.

To set a default JDK for your user account instead of per project:

```bash
mise use --global java@temurin-25
```

Some useful commands:

| Command | Effect |
| --- | --- |
| `mise ls java` | List installed Java versions |
| `mise where java` | Print the installation path of the currently selected JDK |
| `mise current java` | Display the active version in the current directory |
| `mise doctor` | Check configuration and shell integration |
| `mise exec -- java -version` | Run a Java command in the mise environment |

Mise needs to be activated in the shell so that normal Java commands and environment variables update with the current directory. If running via `mise exec` gives the right version while direct `java` still outputs an older version, check shell activation, `PATH`, and any lines manually setting `JAVA_HOME` in your shell config file. IDEs that read environment variables on startup may need to be restarted after switching JDKs.

### 3.2. Using SDKMAN on Linux, macOS, or WSL

[SDKMAN!](https://sdkman.io/) works with Bash and Zsh on Linux, macOS, and Windows Subsystem for Linux (WSL). SDKMAN requires a Bash environment; it is not installed directly in Windows PowerShell or Command Prompt. On Windows, you can install SDKMAN inside a WSL distribution.

List Java versions installable by SDKMAN:

```bash
sdk list java
```

Choose a specific version identifier from the list and install it, for example:

```bash
sdk install java <version-identifier>
```

Replace `<version-identifier>` with the exact identifier shown by `sdk list java`; the identifier typically contains the version number and vendor suffix. Do not copy an old version identifier from another tutorial because the build list changes over time.

Switch the JDK in the current terminal:

```bash
sdk use java <version-identifier>
```

Set the default JDK for new terminals:

```bash
sdk default java <version-identifier>
```

Check the active version:

```bash
sdk current java
java -version
javac -version
```

To save the JDK requirement per project, navigate to the project directory and create a `.sdkmanrc` file:

```bash
sdk env init
```

The generated file will contain the currently active SDK version. After editing the `java` value to the version identifier required by the project, load the configuration with:

```bash
sdk env install
sdk env
```

`sdk env install` installs missing SDKs declared in `.sdkmanrc`; `sdk env` switches the current shell to those versions. You can enable `sdkman_auto_env=true` in SDKMAN's configuration to switch automatically when entering or leaving a project directory. Only commit `.sdkmanrc` when the team has agreed on the management approach and version identifiers.

JDKs installed inside WSL belong to WSL's Linux environment. Windows applications like IntelliJ IDEA running outside WSL cannot automatically use that Linux JDK path; configure the IDE to run in WSL or install an additional JDK for Windows.

### 3.3. Installing JDKs Directly and Selecting via Environment Variables

If a machine only needs a few JDKs or the organization has a centralized installation process, you can install each release from the vendor's official site. Place them in separate directories that are easy to identify by vendor and version, for example:

```text
C:\Java\temurin-25\
C:\Java\temurin-27\
```

On macOS or Linux, paths may look similar:

```text
/opt/jdks/temurin-25/
/opt/jdks/temurin-27/
```

The paths above are examples only; use the actual paths of the installations on your machine.

**Windows PowerShell — temporarily switching JDK in the current terminal window:**

```powershell
$env:JAVA_HOME = 'C:\Java\temurin-25'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
```

To switch to JDK 27 in the same window:

```powershell
$env:JAVA_HOME = 'C:\Java\temurin-27'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
```

This is a per-terminal-session configuration. To set a persistent default on Windows, open **Edit the system environment variables → Environment Variables**, point `JAVA_HOME` to the JDK root directory, and put `%JAVA_HOME%\bin` in `Path`. Open a new terminal after making changes to pick up the configuration. Avoid using `setx PATH` to arbitrarily append paths because it can create an invalid `Path` value or lose existing entries.

**Linux or macOS — temporarily switching JDK in the current shell:**

```bash
export JAVA_HOME=/opt/jdks/temurin-25
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
```

To use JDK 27, change the path in `JAVA_HOME` to the JDK 27 directory and update `PATH`. You can set a default configuration in your shell startup file, but avoid adding multiple fixed JDK paths to `PATH` in multiple places. Older entries may appear before the newly chosen JDK and cause the terminal to run the wrong version.

On macOS, you can list JDKs recognized by the operating system with:

```bash
/usr/libexec/java_home -V
```

Select a registered JDK by major version:

```bash
export JAVA_HOME=$(/usr/libexec/java_home -v 25)
export PATH="$JAVA_HOME/bin:$PATH"
```

Not every JDK installed by a version manager is automatically registered for all macOS apps to find via `java_home`. If an IDE or GUI application does not see a JDK, check how that application detects JDKs and follow the integration guide for the tool in use.

## 4. Selecting a Separate JDK per Project

Changing `JAVA_HOME` machine-wide is simple but not reliable enough when multiple projects require different JDKs. Store the version requirement at the project level using a version manager, then configure the build tool to specify the JDK for compilation and testing.

### 4.1. Configuring Java Toolchains in Gradle

Gradle Java Toolchains allow declaring the JDK version that compilation, test, and Javadoc tasks must use. Example with Groovy DSL in `build.gradle`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}
```

With Kotlin DSL in `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}
```

Change `25` to `27` when the project genuinely requires JDK 27. Gradle will look for a matching JDK installed on the machine; if none is found, Gradle can download the JDK automatically when the project has configured a toolchain download repository. Do not assume every project has automatic downloads enabled.

The JDK version running Gradle and the JDK version used for compilation are related but not identical choices. You can check which JVM version Gradle is running on with:

```bash
./gradlew --version
```

On Windows, use:

```powershell
.\gradlew.bat --version
```

If you need to run Gradle with a different JDK, check the Gradle JVM setting, `org.gradle.java.home`, or Daemon JVM criteria. Daemon JVM criteria, when configured, take precedence over `JAVA_HOME` and `org.gradle.java.home`. Always verify the compatibility matrix of the Gradle Wrapper version in use. According to the current matrix at the time of writing, Gradle 9.8 or newer is required to support JDK 27 as a toolchain; Gradle 9.8 or newer also supports running on JVM 27.

### 4.2. Distinguishing Toolchain and `--release`

The toolchain determines the actual JDK used for compilation. Meanwhile, the `--release` option restricts the Java language features, bytecode, and APIs that source code is allowed to use. When you need to compile with a newer JDK while still releasing an application for a lower Java version, you can combine both.

For example, using JDK 25 to compile while allowing only Java 21 APIs and bytecode:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
```

`sourceCompatibility` and `targetCompatibility` only set the source and bytecode compatibility levels; they do not select an installed JDK on the machine and do not fully replace toolchains. For new builds, prefer toolchains and use `--release` when you need to lock the target API.

### 4.3. Configuring JDK Toolchains in Maven

Maven Toolchains allow a project to choose a JDK for compatible plugins to use, independent of the JDK running Maven. This approach requires two parts: configuring `maven-toolchains-plugin` in `pom.xml` and declaring the JDK path on the build machine in `toolchains.xml`.

Example plugin configuration in `pom.xml` to require Temurin 25:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
</plugin>
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>25</version>
                <vendor>temurin</vendor>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

Create a `toolchains.xml` file in `${user.home}/.m2/` on each development or CI machine:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>25</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/path/to/temurin-25</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Replace `/path/to/temurin-25` with the actual JDK path on the machine. On Windows, use the corresponding Windows JDK path. Do not commit personal machine paths to the source repository because each machine may install JDKs in different locations.

Starting from version 3.2.0, Maven Toolchains Plugin can also auto-detect installed JDKs via the `toolchains:select-jdk-toolchain` goal. If using this mechanism, configure the version and vendor criteria clearly, then verify the actual JDK selected. Do not assume every Maven plugin supports toolchains; check the documentation for the plugins in use.

`mvn -version` shows the JVM running Maven. This result may differ from the JDK selected by the toolchain for compilation. When verifying a Maven configuration, check the Maven version, toolchains plugin, `toolchains.xml`, and build output together.

## 5. Configuring the JDK in IDEs

IDEs can maintain multiple JDKs and assign them per project. This is an IDE-specific configuration, so it must stay synchronized with the build tool.

### IntelliJ IDEA

1. Open **File → Project Structure → Project** and choose the appropriate **Project SDK**.
2. Check **Project language level** to ensure the Java syntax level matches the source code.
3. If the project uses Gradle, open **Settings → Build, Execution, Deployment → Build Tools → Gradle** and select a **Gradle JVM** compatible with the Gradle Wrapper version.
4. Keep the Java toolchain configuration in the build script so builds from the terminal and CI also pick the right JDK.

Project SDK, language level, and Gradle JVM serve different purposes. Selecting the Project SDK does not automatically guarantee Gradle uses the same JDK if Gradle JVM or toolchains are configured separately.

### Eclipse

1. Open **Window → Preferences → Java → Installed JREs** to add installed JDKs.
2. Select the default JDK for the workspace if needed.
3. For each project, open **Properties → Java Build Path** to check the JRE System Library.
4. Check **Java Compiler** to set the appropriate language compliance level.
5. If the project uses Maven or Gradle, check the JDK configuration of the build integration.

### Visual Studio Code

With Extension Pack for Java, VS Code can detect installed JDKs and allow configuring Java runtimes in `settings.json`. Use the **Java: Configure Java Runtime** command to view detected runtimes and choose the project configuration. If the integrated terminal or Maven/Gradle runs a different JDK, check `JAVA_HOME`, `PATH`, and the build toolchain configuration separately.

## 6. Verifying the JDK Actually in Use

After installing or switching versions, check both the path and the version. A machine may have multiple `java` executables on `PATH`.

**Windows PowerShell:**

```powershell
$env:JAVA_HOME
java -version
javac -version
Get-Command java -All
Get-Command javac -All
```

`Get-Command ... -All` lists all commands PowerShell can find, helping identify an older JDK appearing before the desired JDK.

**Linux and macOS:**

```bash
echo "$JAVA_HOME"
java -version
javac -version
command -v java
command -v javac
type -a java
```

`command -v` shows the first executable resolved by the shell; `type -a` lists all matches of the same name in the shell environment.

**Checking build tools:**

```bash
mvn -version
./gradlew --version
```

On Windows, use `mvn -version` and `.\gradlew.bat --version` in PowerShell. If using Gradle toolchains, you can run the build with verbose logging to see which JDK Gradle detects and selects. If using Maven Toolchains, inspect the plugin configuration and `toolchains.xml`.

## 7. Troubleshooting Common Issues

### Terminal Still Runs an Older Java Version

The cause is usually an older JDK's `bin` directory appearing earlier in `PATH`, or the shell not having loaded the new configuration. Check `Get-Command java -All` in PowerShell or `type -a java` in Bash/Zsh; then fix the `PATH` order, verify `JAVA_HOME`, and open a new terminal. If using mise or SDKMAN, confirm the shell has activated the tool and the project is in the properly configured directory.

### `java -version` Is Correct, but `javac` Does Not Exist

The machine may be pointing to a runtime without the compiler toolkit, or `java` and `javac` come from two different paths. Install a full JDK, set `JAVA_HOME` to the JDK root directory, and verify `PATH` points to `JAVA_HOME/bin`.

### IDE Uses a Different JDK than the Terminal

The IDE may have saved a separate Project SDK or Gradle JVM, or may have been opened before environment variables changed. Check the JDK configuration in the IDE, then restart the IDE if the application reads environment variables at startup. Also check the toolchain in the build script.

### Gradle Reports Unsupported Java Version

Gradle must run on a JVM supported by that Gradle version. The JDK used as a toolchain for compilation must also fall within the support range of the Gradle Wrapper and plugins. Consult the official compatibility matrix and update the Gradle Wrapper and plugins according to the project's upgrade plan. Do not merely install a new JDK and expect an old Gradle Wrapper to run on it.

### Maven Compiles with an Unexpected JDK

`JAVA_HOME` may only control the JVM running Maven, while the toolchain in `pom.xml` selects another JDK for the compiler or test plugin. Check `mvn -version`, the `maven-toolchains-plugin` configuration, the entries in `toolchains.xml`, and whether the plugins support toolchains.

### Works Locally but Fails in CI

A personal machine may be using a pre-installed JDK or local IDE configuration absent from the pipeline. Declare the JDK version in the build configuration, configure JDK installation explicitly in CI/containers, and use the same Gradle Wrapper or Maven Wrapper. Do not rely on whatever default Java version happens to be on the runner.

## 8. Long-Term Management Principles

- **Choose versions based on project requirements:** clearly document the target Java version, framework compatibility level, and support horizon.
- **Prefer LTS for long-lived systems:** use feature releases like JDK 27 when there is a specific technical reason and an appropriate update plan.
- **Standardize the vendor:** the team should agree on one JDK distribution, unless actively testing cross-vendor compatibility.
- **Declare the JDK at the project level:** use `mise.toml`, `.sdkmanrc`, or an equivalent mechanism to describe the development environment; use Gradle/Maven toolchains to describe the build environment.
- **Do not commit personal machine paths:** installation paths such as `C:\Java\...` or `/opt/jdks/...` belong in local configuration.
- **Apply security patches:** monitor vendor advisories, test updates in CI, and upgrade periodically. Pinning a major version does not mean staying on an outdated patch release forever.
- **Verify both IDE and CI:** run builds using the project's wrapper and ensure results do not depend on the machine's default JDK.
- **Remove unneeded versions in a controlled manner:** before deleting a JDK, check whether any project, IDE, service, or pipeline still references it.

## 9. Sample Workflow for a Development Team

Suppose a team maintains a Java 21 service, develops a new service on Java 25 LTS, and has a Java 27 experimental branch. The environment can be organized as follows:

1. Install JDK 21, 25, and 27 from the vendor agreed upon by the team.
2. Each repository declares its JDK version and vendor in the version manager config file, such as `mise.toml`.
3. Gradle or Maven declares the corresponding toolchain so the compiler and tests use the right JDK.
4. Team members select the matching Project SDK and Gradle JVM in their IDE.
5. CI installs or downloads the right JDK, uses the committed wrapper, and runs the same test suite.
6. When upgrading the JDK, the team checks build plugins, frameworks, libraries, tests, deployment images, and support horizons before changing shared configurations.

With this organization, a single machine can serve multiple Java projects without continually changing the system-wide default JDK. Each project has explicit requirements, and the build tool and CI are responsible for enforcing them.

## References

- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [OpenJDK — Java Release Timeline](https://ops.java/releases/?lang=en)
- [mise — Java](https://mise.jdx.dev/lang/java.html)
- [mise — Installation](https://mise.jdx.dev/installing-mise.html)
- [SDKMAN! — Installation](https://sdkman.io/install/)
- [SDKMAN! — Usage and project environments](https://sdkman.io/usage/)
- [Gradle — Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle — Java compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains)
- [Apache Maven — JDK toolchain selection](https://maven.apache.org/plugins/maven-toolchains-plugin/select-jdk-toolchain-mojo.html)
- [Microsoft Learn — Get started with Java on Windows](https://learn.microsoft.com/en-us/windows/dev-environment/java)
