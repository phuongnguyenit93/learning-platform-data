# Build Wrapper: Pinning Tool Versions and Bootstrapping the Project

When multiple people develop a Java project together, they need to run the same build process using the same tool version. If each person's machine has a different version of Maven or Gradle installed, build results can differ due to changes in behavior, plugins, configuration syntax, or dependency handling.

A **build wrapper** solves this problem by placing a bootstrapper directly inside the repository. Team members and CI systems invoke the wrapper included with the project; the wrapper reads configuration to determine the required Maven or Gradle version, downloads the corresponding distribution if the machine does not have it yet, and then launches the build command.

For Java, the two common wrappers are **Maven Wrapper** and **Gradle Wrapper**. This lesson explains the purpose of a wrapper, its constituent files, how to create and update a wrapper, how to use it when starting a project, and considerations when working on personal machines or CI.

## 1. What Is a Build Wrapper?

A build wrapper is a collection of scripts and configuration files placed in a project to launch a project-selected build tool version.

Without a wrapper, team members typically have to:

1. Install Maven or Gradle on their machine.
2. Manually check the installed version.
3. Ensure that version is compatible with the project.
4. Run build commands using the globally installed program.

This approach allows each machine to use a different version. A wrapper lets the project declare the required build tool version right inside the repository. Developers run the wrapper command, and the wrapper automatically finds or downloads the right distribution.

For example, instead of calling directly:

```bash
mvn clean verify
gradle clean build
```

we invoke the wrapper inside the project:

```bash
./mvnw clean verify
./gradlew clean build
```

On Windows, the corresponding script names are typically:

```powershell
.\mvnw.cmd clean verify
.\gradlew.bat clean build
```

Command syntax may vary slightly depending on the shell, but the principle is the same: the command invoked from the repository selects the build tool version configured by the project.

## 2. Why Use a Wrapper?

### 2.1. Keeping the Build Tool Version Consistent

A project may work reliably with a specific version of Maven or Gradle. When a build tool releases a new version, default behaviors, plugin APIs, or runtime requirements may change. If each person uses their own version, errors may appear only on some machines.

The wrapper stores the required version in a configuration file committed alongside source code. New team members can clone the repository and run the wrapper command without having to guess the version.

### 2.2. Reducing Initial Setup Steps

People joining a project often do not know which version of Maven or Gradle to download. The wrapper makes this choice explicit. On the first run, the wrapper downloads the configured distribution if it is not yet in the local cache.

Users still need an appropriate Java environment to launch the wrapper. The wrapper manages the build tool version; it does not automatically replace all JDK requirements of the project.

### 2.3. Helping CI Run the Right Tool

CI machines also need a build tool. If a pipeline installs a separate Maven or Gradle version itself, the pipeline's configuration can drift from what the team uses on personal machines.

Using the wrapper in CI ensures build commands take the version from the repository. When the project updates the wrapper and commits that change, both developer machines and CI can transition to the new version in the same source change.

### 2.4. Making Project Startup Clear

The project's README can instruct one unified command such as **./gradlew build** or **./mvnw verify**. Members do not need to remember global installations or look up the build tool version before getting started.

### 2.5. Easy Reproducibility and Change Review

The wrapper version is stored in Git. Reviewers can inspect build tool version changes via diffs of configuration files. This helps teams deliberately decide when to upgrade, test, and adopt a new version.

## 3. Maven Wrapper

Maven Wrapper provides scripts to invoke Maven at the version specified by the project. Typical files in the repository are:

```text
my-project/
├── .mvn/
│   └── wrapper/
│       ├── maven-wrapper.jar
│       └── maven-wrapper.properties
├── mvnw
├── mvnw.cmd
└── pom.xml
```

The files play the following roles:

| File | Role |
|---|---|
| **mvnw** | Wrapper launch script on macOS and Linux |
| **mvnw.cmd** | Wrapper launch script on Windows |
| **.mvn/wrapper/maven-wrapper.properties** | Declares the URL and properties for the wrapper to fetch the Maven distribution |
| **.mvn/wrapper/maven-wrapper.jar** | Wrapper bootstrap component in wrapper configurations that use a JAR |
| **pom.xml** | Maven project configuration: dependencies, plugins, build, and other information |

The actual generated files may differ depending on the Maven Wrapper version and chosen wrapper type. Commit all wrapper files generated by the project and documented for use; do not arbitrarily omit a file just because its name looks secondary.

### 3.1. Configuring the Maven Version

The **.mvn/wrapper/maven-wrapper.properties** file usually contains the **distributionUrl** property, pointing to the Maven distribution the project wants to use. Example:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
```

In this example, the wrapper is configured to use Maven 3.9.9. When invoking **mvnw**, the wrapper reads the URL, checks the cache, and downloads the distribution if needed.

Some wrapper configurations also have other properties such as the bootstrap component URL or checksums. Property meanings and names depend on the wrapper version. When editing configuration, preserve the format generated by Maven Wrapper rather than rewriting the entire file by hand.

### 3.2. Creating a Maven Wrapper for a Project

If Maven is already installed on the machine, the Maven Wrapper Plugin can be used to generate the wrapper. From the directory containing **pom.xml**, a commonly used command is:

```bash
mvn wrapper:wrapper -Dmaven=3.9.9
```

This command tells the plugin to generate the wrapper scripts and configuration files for the specified Maven version. Exact syntax and options may depend on the Maven Wrapper Plugin version the project uses.

After generating, verify the repository contains the necessary files, especially:

- **mvnw**
- **mvnw.cmd**
- **.mvn/wrapper/maven-wrapper.properties**
- The bootstrap component generated according to the wrapper type used

Then add the wrapper files to Git along with the project configuration changes.

### 3.3. Running a Project with Maven Wrapper

From the project root directory, on macOS or Linux:

```bash
./mvnw -v
./mvnw clean test
./mvnw clean verify
```

On Windows PowerShell or Command Prompt:

```powershell
.\mvnw.cmd -v
.\mvnw.cmd clean test
.\mvnw.cmd clean verify
```

The **-v** flag displays Maven and Java information being used. **clean**, **test**, and **verify** are goals/phases of the Maven lifecycle; the wrapper forwards them to the configured Maven version.

If the machine does not yet have the corresponding Maven distribution in the cache, the first run needs a network connection to download it. Subsequent runs usually reuse the downloaded distribution.

## 4. Gradle Wrapper

Gradle Wrapper is the standard mechanism integrated into Gradle projects. The file set typically has the structure:

```text
my-project/
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── gradlew
├── gradlew.bat
└── build.gradle or build.gradle.kts
```

The files play these roles:

| File | Role |
|---|---|
| **gradlew** | Wrapper launch script on macOS and Linux |
| **gradlew.bat** | Wrapper launch script on Windows |
| **gradle/wrapper/gradle-wrapper.jar** | Bootstrap JAR that helps launch the wrapper |
| **gradle/wrapper/gradle-wrapper.properties** | Configures the URL and type of the Gradle distribution |
| **build.gradle** or **build.gradle.kts** | Project build configuration |

Unlike invoking a globally installed **gradle**, invoking **gradlew** from the repository uses the version declared in the wrapper properties.

### 4.1. Configuring the Gradle Version

The **gradle/wrapper/gradle-wrapper.properties** file typically looks similar to:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
distributionSha256Sum=<sha256-checksum-of-the-distribution>
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

Where:

- **distributionUrl** specifies the Gradle distribution to download.
- **distributionBase** and **distributionPath** specify where to store the unpacked distribution in Gradle User Home.
- **zipStoreBase** and **zipStorePath** specify where to store the downloaded ZIP file.
- **distributionSha256Sum** can be used to verify the distribution's checksum before use.

The checksum value in the example is a placeholder. In real configuration, replace it with the official SHA-256 corresponding to the exact ZIP file selected; do not copy a checksum from another version or distribution type.

Gradle typically provides distribution types such as **bin** and **all**. The **bin** distribution contains the components needed to run Gradle; the **all** distribution adds documentation and source code useful when developing or browsing in an IDE. Teams should pick the type suited to their needs and keep that choice consistent.

### 4.2. Creating a Gradle Wrapper

If Gradle is already installed, you can generate the wrapper from the project root directory with:

```bash
gradle wrapper --gradle-version 8.14.3 --distribution-type bin
```

This command creates or updates the wrapper scripts and files so the project uses Gradle 8.14.3 with distribution type **bin**.

After generating, verify the files:

- **gradlew**
- **gradlew.bat**
- **gradle/wrapper/gradle-wrapper.jar**
- **gradle/wrapper/gradle-wrapper.properties**

Commit the wrapper files to Git. In projects that already have a wrapper, use the current wrapper itself to perform upgrades when possible, then review the diff of all updated files.

### 4.3. Running a Project with Gradle Wrapper

On macOS or Linux:

```bash
./gradlew --version
./gradlew tasks
./gradlew clean test
./gradlew clean build
```

On Windows:

```powershell
.\gradlew.bat --version
.\gradlew.bat tasks
.\gradlew.bat clean test
.\gradlew.bat clean build
```

**--version** displays the launched Gradle wrapper version and JVM details. **tasks** lists available tasks. **test** runs configured tests; **build** typically includes testing and building artifacts according to the plugins applied by the project.

## 5. How Does a Wrapper Bootstrap a Project?

The general flow of Maven Wrapper and Gradle Wrapper can be visualized through these steps:

```mermaid
flowchart TD
    A["Developer or CI invokes wrapper"] --> B["Run OS-specific script"]
    B --> C["Read wrapper configuration"]
    C --> D{"Distribution already in cache?"}
    D -->|Yes| F["Launch build tool"]
    D -->|No| E["Download specified distribution"]
    E --> G["Verify integrity if configured"]
    G --> F
    F --> H["Read project configuration"]
    H --> I["Execute requested goal or task"]
```

Exact steps differ between Maven Wrapper and Gradle Wrapper, but they share the same goal:

1. Select the right script for the operating system.
2. Locate the version and distribution URL.
3. Check the distribution in the cache.
4. Download and store the distribution if missing.
5. Launch Maven or Gradle.
6. Forward user-supplied arguments to the build tool for execution.

The wrapper does not need to re-download the entire distribution on every run. Once downloaded successfully, it can reuse the cached copy. When the project changes its wrapper version, the new version is downloaded separately if not yet on the machine.

## 6. Does the Wrapper Pin the JDK?

This is a very important point: **the wrapper pins the build tool version, not the JDK version**.

For example, **gradle-wrapper.properties** may select Gradle 8.14.3, yet the project still has separate requirements for the Java runtime running Gradle and the JDK used to compile source code.

Three concepts must be distinguished:

| Component | Role |
|---|---|
| Wrapper version | Selects the Maven or Gradle version |
| JVM running build tool | Java runtime used to launch Maven or Gradle |
| Project JDK/toolchain | JDK and Java language level required by source code during compilation or testing |

A project can run Gradle with one JVM while configuring a Java toolchain to compile code with another JDK. Maven can also use Maven Toolchains or compiler plugin configuration to select the JDK for compilation. These mechanisms are configured separately.

Therefore, for a more reproducible environment, teams should document JDK requirements in the README, configure appropriate toolchains, and configure CI accordingly. Adding a wrapper alone does not guarantee every machine uses the same JDK.

## 7. Updating the Wrapper Version

Do not automatically upgrade build tools across all machines without a plan. When a team wants to bump the version, change the wrapper in a reviewable and testable commit.

### 7.1. Updating Gradle Wrapper

In a Gradle project that already has a wrapper, the current version can invoke the update task:

```bash
./gradlew wrapper --gradle-version 8.14.3 --distribution-type bin
```

On Windows:

```powershell
.\gradlew.bat wrapper --gradle-version 8.14.3 --distribution-type bin
```

After running, review changes in **gradle-wrapper.properties**, scripts, and the wrapper JAR. Depending on the Gradle version and current wrapper state, you may need to run the wrapper task a second time so all wrapper components are fully updated. Inspect the diff rather than assuming only one file will change.

Then check the version and run the build:

```bash
./gradlew --version
./gradlew clean build
```

### 7.2. Updating Maven Wrapper

With Maven Wrapper Plugin, you can regenerate or update the wrapper configuration using an installed Maven or the current wrapper, depending on project state. Example:

```bash
mvn wrapper:wrapper -Dmaven=3.9.9
```

If the project already has a Maven Wrapper, check the documentation of the plugin version in use to choose the right upgrade command. After updating, review changes in **maven-wrapper.properties**, scripts, and the bootstrap JAR if present.

Verify the selected version:

```bash
./mvnw -v
./mvnw clean verify
```

### 7.3. Things to Review When Upgrading

Before accepting a new wrapper version, the team should check:

- Is that version compatible with the JDK used by the project and CI?
- Are Maven or Gradle plugins compatible?
- Is the current build script syntax still supported?
- Can dependencies and plugins be downloaded from the team's repositories?
- Do build, tests, and packaging succeed on CI?
- Are there significant changes that need to be documented in project docs?

Upgrading a wrapper may require upgrading the JDK or plugins as well. Handle related changes in the same branch of work and document the requirements needed for others to reproduce the results.

## 8. Committing the Wrapper to Git and Onboarding New Developers

A wrapper is only useful if other members receive its files when cloning the repository. Therefore, normally commit the scripts, bootstrap, and properties files generated by the wrapper.

A Gradle repository typically commits:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

A Maven repository typically commits the generated wrapper scripts and config, for example:

```text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.jar
.mvn/wrapper/maven-wrapper.properties
```

Cache files or downloaded distributions should not be committed to the repository. For example, do not put the entire Gradle User Home, Maven local repository, or wrapper cache directories into Git. These files are created per machine and can be re-downloaded.

The README can guide new members in sequence:

1. Install a JDK matching the project's requirements.
2. Clone the repository.
3. Open a terminal at the project root directory.
4. Run the wrapper command documented by the project.
5. Wait for the wrapper to download the build tool on the first run if needed.
6. Run tests or build to confirm the environment works.

Example instruction snippet for Gradle:

```markdown
## Build the project

Requirement: JDK matching the version described in the project configuration.

On macOS/Linux:

    ./gradlew clean build

On Windows:

    .\gradlew.bat clean build
```

For Maven, replace the command with **./mvnw clean verify** or **.\mvnw.cmd clean verify** accordingly.

## 9. Using the Wrapper in CI

In CI pipelines, invoke the wrapper from the repository instead of installing an arbitrary build tool version and calling a global command.

Example build commands in a Linux environment:

```bash
./gradlew clean build
```

or:

```bash
./mvnw clean verify
```

On Linux machines, scripts may need execute permission. If a Git checkout does not preserve script execute permissions, you may need to restore permissions with:

```bash
chmod +x gradlew mvnw
```

Then commit the file mode change if the repository did not record it properly. On Windows, invoke the **.bat** or **.cmd** file directly.

The pipeline must install or provide a compatible JDK before running the wrapper. The wrapper will download the build tool if the CI cache does not have it yet. To speed up the pipeline, you can cache the distribution directory or dependency cache via the CI system's mechanism, but caching should not be the sole condition for the build to succeed.

A good pipeline should:

- Use the wrapper committed in the repository.
- Install the JDK required by the project.
- Run tests and builds with commands reproducible on developer machines.
- Save logs when builds fail.
- Avoid depending on globally installed Maven or Gradle.
- Control proxy settings and repository access when running inside an internal network.

## 10. Network, Proxies, and Offline Mode

The first time the wrapper runs, the machine usually needs access to the distribution URL to download Maven or Gradle. Afterward, the wrapper stores the distribution in the local cache.

If an internal network uses a proxy or restricts Internet access, the first run may fail even if the wrapper config is correct. In that case, check:

- Can the machine reach the host in **distributionUrl**?
- Is the system proxy or build tool proxy configured properly?
- Does the JVM trust the internal network's TLS certificates?
- Does the repository have an internal mirror or proxy for Maven/Gradle distributions?
- Does the user have write permission to the cache directory?

Offline mode in Maven or Gradle can only use dependencies already present in the cache. It does not help download a missing wrapper distribution when the machine lacks the required Maven or Gradle. Therefore, distinguish downloading the build tool from downloading project dependencies.

When working in environments without Internet access, teams must prepare distributions in advance or provide an internal mirror and document how to configure it. Do not arbitrarily change the wrapper URL to an unverified source.

## 11. Security When Using a Wrapper

The wrapper is part of the executable code in the repository. When running the wrapper, the machine executes scripts and bootstrap code checked out with the project, then downloads and launches the build tool from the configured URL. Therefore, treat the wrapper as code that requires trust.

Some principles:

- Obtain the wrapper from official repositories or a project the team trusts.
- Review changes in scripts, wrapper JARs, and properties when pull requests update the wrapper.
- Verify that **distributionUrl** points to the expected distribution source.
- For Gradle, configure **distributionSha256Sum** with the official checksum of the exact distribution to verify downloaded files.
- Do not run a wrapper from an unfamiliar repository without reviewing its contents.
- Keep write permissions to the cache scoped to the needed user; do not grant administrator privileges just to run a wrapper.

A checksum helps detect a distribution that does not match the expected value, but it does not replace verifying a trusted download source. An unknown URL remains a risk even if the user sees no download error.

## 12. Common Misconceptions

| Misconception | Explanation |
|---|---|
| The wrapper is a full Maven or Gradle installation stored in the repository | The repository holds scripts, bootstrap, and config; the distribution is typically downloaded and cached on the machine |
| The wrapper installs the JDK itself | The wrapper selects the build tool; the JVM needed to run the wrapper must be provided separately |
| Changing the version in **pom.xml** changes the Maven version | **pom.xml** describes the project and plugins; the Maven distribution is chosen by Maven Wrapper configuration |
| Changing the Gradle version in **build.gradle** changes the wrapper | The Gradle wrapper version lives in **gradle-wrapper.properties** |
| Once Gradle is installed globally, **gradlew** is unnecessary | Projects should still use the wrapper so everyone invokes the same version |
| Running offline always works with the wrapper | The machine still needs the wrapper distribution in cache before it can run offline |
| The wrapper makes all dependencies identical | The wrapper pins the build tool version; dependencies still need to be declared and managed in project config |
| Wrapper JARs or scripts do not need to be committed | New members and CI need these files to bootstrap the wrapper after cloning |

## 13. Process for Bootstrapping a New Project

When creating a new Java project with Maven or Gradle, you can apply the following sequence:

```mermaid
flowchart TD
    A["Create project structure"] --> B["Choose Maven or Gradle"]
    B --> C["Choose appropriate build tool version"]
    C --> D["Generate wrapper"]
    D --> E["Verify scripts and properties"]
    E --> F["Run wrapper to confirm version"]
    F --> G["Run tests and build"]
    G --> H["Commit wrapper with project config"]
    H --> I["Use same wrapper command on team machines and CI"]
```

For an existing project, do not generate a new wrapper if the current wrapper already works. Check the configured version, use that wrapper to build, and only update when there is a clear reason.

## 14. Key Points to Remember

- A build wrapper provides scripts to launch Maven or Gradle at the version specified by the project.
- Maven Wrapper typically uses **mvnw**, **mvnw.cmd**, and **.mvn/wrapper/maven-wrapper.properties**.
- Gradle Wrapper typically uses **gradlew**, **gradlew.bat**, and **gradle/wrapper/gradle-wrapper.properties**.
- The wrapper downloads the distribution if not yet in the machine's cache, then reuses the downloaded copy.
- The wrapper ensures developer machines and CI use the same build tool version.
- The wrapper does not pin the JDK itself; project JVM and toolchain requirements must be configured separately.
- Wrapper files must be committed so new members can start the project after cloning.
- When upgrading a wrapper, review diffs, check compatibility, and run builds/tests on CI.
- Verify download sources, checksums, and execute permissions of wrapper scripts when needed.

## 15. Self-Check

1. What problem does a build wrapper solve when multiple members build the same project?
2. Which file does Maven Wrapper store the required Maven version in?
3. Which file does Gradle Wrapper store the distribution URL in?
4. How does **./gradlew build** differ from **gradle build**?
5. Why can't a wrapper replace installing a JDK?
6. Which wrapper files should be committed to Git?
7. Why might the first run require Internet access even when the project did not change dependencies?
8. What does **distributionSha256Sum** in Gradle Wrapper help with?
9. Why should CI invoke the wrapper from the repository instead of installing a different Gradle or Maven version itself?
10. When bumping a wrapper version, which components should the team check besides the properties file?

When you can explain how a wrapper selects a build tool version, downloads a distribution, launches commands, and works together with the JDK, you understand how to standardize the build environment so both the team and CI bootstrap Java projects using the same process.
