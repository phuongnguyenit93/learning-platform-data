# Choosing a Supported JDK to Practice Java Knowledge That Remains Valuable Today

> Context: This lesson belongs to the Java 15 topic, yet the goal is to learn and run **Java knowledge that is still used, maintained, and supported today**. You do not need to install JDK 15 simply because the module is named "Java 15". The version details below were verified as of **08/11/2026**; before installing or deploying, always re-check vendor support lifecycles and updates.

## 1. Understanding "Supported JDK" Correctly

- **JDK (Java Development Kit)** includes the `javac` compiler, the `java` launcher, standard libraries, and development tools. To **learn Java programming**, install a **JDK**, not just a JRE (Java Runtime Environment).
- **Java/JDK version** (e.g., 21, 25) determines the language level, standard APIs, and corresponding bytecode format.
- **Distribution/vendor** is the organization supplying builds and patches, such as **Eclipse Temurin (Adoptium)**, Oracle JDK, Amazon Corretto, Azul Zulu, or Microsoft Build of OpenJDK. Sharing the same major version does not mean every vendor has the same support timeline or licensing terms.
- **LTS (Long-Term Support)** is a release line that one or more vendors commit to maintaining longer than six-month feature releases. LTS does not mean "supported forever". Check **vendor end-of-support dates**, **latest security patches**, **supported OS/CPU architectures**, and **license terms**.
- **GA/stable** is an official general-availability release. Early Access builds, nightlies, or preview features are only for intentional experimentation; they are not the default choice for learning stable knowledge.

Key takeaway: choose **an LTS JDK actively receiving security updates from a trusted vendor**, and use that same version consistently across your terminal, IDE, and projects.

## 2. Which Version Should You Choose?

| JDK Line | Status as of 08/11/2026 | Recommended Use |
| --- | --- | --- |
| **JDK 25 (LTS)** | Latest LTS release | **Default choice** for learners starting Java and standalone exercises when a course or project does not require an older version. |
| **JDK 21 (LTS)** | Previous LTS release before JDK 25, still maintained by vendors | Choose when a curriculum, framework, library, or project has confirmed Java 21 compatibility. |
| **JDK 17 (LTS)** | Still receiving updates from some vendors | Prefer only when an existing maintained project explicitly requires Java 17; for new unconstrained lessons, prefer 25 or 21. |
| **JDK 27 (feature release)** | Latest Java release, but **not LTS** | Suitable for short-term testing of new features; unnecessary for learning stable fundamentals. |
| **JDK 15** | Short-term feature release, past its normal update lifecycle | **Do not install as your default learning environment.** You can still learn concepts from the Java 15 era that became standard and apply on current LTS JDKs. |

**Decision rules:**

1. **Learning Java independently without constraints:** pick the latest **Eclipse Temurin JDK 25 LTS** build suitable for your machine.
2. **Following a project, configured exercises, or a specified curriculum:** prefer the major version declared by the project and still vendor-supported (typically **21**, occasionally **17**), even if 25 is installed.
3. **Need to verify compatibility across multiple versions:** you can install 25 and 21 side by side, but always explicitly specify which JDK is used to run, compile, and build.
4. **Want to try JDK 27 or preview features:** use a separate environment; carefully verify a feature's final status before bringing it into core lessons.

**Why recommend Temurin?** Eclipse Adoptium publishes its LTS release list, installers for multiple operating systems, update schedules, and support policies openly. It is a convenient option for learning Java. Other supported JDK distributions are also fine if they fit your project requirements and licensing.

**Licensing note:** **Oracle JDK** policies do not necessarily match Temurin or other OpenJDK builds; Oracle JDK 21 updates from October 2026 onward carry different licensing terms than the earlier NFTC update period. When deploying in an organization or distributing products, read the terms **for your exact vendor and exact release** before choosing.

## 3. Pre-Download Checklist

- **Version:** pick a major version actively receiving updates, preferring LTS; download **the latest patch of that line**, rather than pinning an old patch number from a guide.
- **Package:** choose **JDK** (includes `javac`), not a JRE-only package.
- **Operating system:** Windows, macOS, or your Linux distribution must be on the installer's supported list.
- **CPU architecture:** pick `x64` for most 64-bit Intel/AMD machines, or `aarch64/arm64` for corresponding ARM devices (such as many Apple Silicon Macs).
- **Download source:** obtain packages from the vendor's official site or vendor-documented repository; prefer downloads with checksums/signatures and verify them when required.
- **Project compatibility:** check the Java configuration of your project, libraries, frameworks, build tools, IDE, and actual runtime environment. "Works on my machine" is not enough to prove deployment compatibility.
- **Maintenance:** know who provides patches, the update schedule, end-of-support date, and how patches are upgraded.

Recommended pages to check: [Temurin Releases](https://adoptium.net/temurin/releases/), [Temurin Support](https://adoptium.net/support/), and [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html).

## 4. Installing an LTS JDK

### Windows

1. Open the [official Adoptium installation page](https://adoptium.net/installation) or [Temurin Releases](https://adoptium.net/temurin/releases/); select **JDK 25 LTS**, Windows, and your machine's architecture.
2. Use the **MSI** installer following Adoptium's instructions. During setup, enable adding Java to `PATH` and optionally enable `JAVA_HOME`.
3. Alternatively, if Windows Package Manager is available, run in PowerShell:

```powershell
winget install EclipseAdoptium.Temurin.25.JDK
```

4. Close and reopen your terminal/IDE after installation to pick up the new environment variables.

### macOS

Download the appropriate Temurin JDK 25 **PKG** installer (choose **aarch64/arm64** for Apple Silicon, **x64** for Intel), install per [Adoptium Installation](https://adoptium.net/installation), then open a new terminal. If multiple JDKs are installed, check which path is active before running exercises.

### Linux

Follow [Adoptium Linux Installation](https://adoptium.net/installation/linux) for Ubuntu/Debian, Fedora/RHEL, or your supported distribution. On Debian/Ubuntu **after adding the Adoptium package repository per the guide**, the JDK 25 package name is `temurin-25-jdk`. On Fedora/RHEL with the repository configured, run `sudo dnf install temurin-25-jdk`. Do not copy installation commands written for a different OS.

### JAVA_HOME and PATH

- `JAVA_HOME` points to the **JDK root directory**, not the `bin` folder and not the `java` executable.
- `PATH` should prioritize the `bin` directory of the JDK you intend to use. When multiple Java installations exist, `PATH` ordering can cause the terminal to invoke a different version than expected.
- IDEs can configure separate JDKs for **project SDK**, **Gradle JVM**, or **Maven runner**; installing the right JDK at the OS level does not guarantee your IDE uses it.

## 5. Verifying That the JDK Actually Works

Open a new terminal and run:

```text
java --version
javac --version
```

The first line confirms the runtime, and the second confirms the compiler. If you chose JDK 25, both should display **major version 25**; patch numbers and vendor names depend on the actual installation. If `javac` reports "not found" or "not recognized", the usual cause is installing only a runtime or having `PATH` point to the wrong location.

To check where Java commands are resolved from:

```powershell
# PowerShell on Windows
Get-Command java -All
Get-Command javac -All
```

```bash
# Terminal on macOS/Linux
type -a java
type -a javac
```

Next, check `JAVA_HOME` (if configured) and the JDK path in your IDE. When using Maven or Gradle, separately check `mvn -version` or `gradle --version` to see which JVM runs the build tool; do not infer the build JVM solely from `java --version`.

## 6. Hands-On Verification of Compiling and Running

Create a file **`HelloJdk.java`** in a study folder with the following complete content:

```java
public class HelloJdk {
    public static void main(String[] args) {
        System.out.println("Java OK");
    }
}
```

Open a terminal in the folder containing the file and run:

```bash
javac -encoding UTF-8 HelloJdk.java
java HelloJdk
```

Expected stdout:

```text
Java OK
```

Explanation: `javac` compiles `HelloJdk.class` from the `.java` source; `java HelloJdk` executes the `HelloJdk` class on the JVM. The filename must match the `public class` name, and you do not include `.class` when running. This example needs no external libraries, preview features, or legacy APIs.

### If a Project Needs to Run on Java 21

Even with JDK 25 installed, you can compile the simple example above for Java 21 APIs, syntax, and bytecode using:

```bash
javac --release 21 -encoding UTF-8 HelloJdk.java
java HelloJdk
```

The `--release 21` option lets the compiler enforce the target API set and language level rather than merely lowering the bytecode version. **However**, you must still test the real application on JDK/JRE 21 and check third-party libraries; `--release` does not replace runtime testing.

`UnsupportedClassVersionError` usually means the bytecode was compiled for a newer Java version than the runtime attempting to execute it. When this happens, compare the compiler JDK, target release, actual runtime, and dependencies before changing settings.

## 7. How to Learn Java 15-Era Concepts on a Modern JDK

A lesson's title or the release when a concept appeared **does not require reusing an old JDK**. For example, **text blocks** became a standard feature in Java 15 and work seamlessly on modern LTS JDKs:

```java
public class TextBlockExample {
    public static void main(String[] args) {
        String message = """
                Learning Java
                with an LTS JDK
                """;
        System.out.print(message);
    }
}
```

With the file **`TextBlockExample.java`**, run:

```bash
javac -encoding UTF-8 TextBlockExample.java
java TextBlockExample
```

Stdout:

```text
Learning Java
with an LTS JDK
```

Text blocks are stable syntax that make multi-line string literals easier to read. When reading older Java 15 articles, clearly distinguish **features that became standard** from **preview/incubator features of that time**. For instance, `record` was standardized in Java 16 and sealed classes in Java 17: to learn them today, read the standard syntax and documentation of a current JDK instead of enabling preview flags from old tutorials. Also avoid learning applets, browser Java plugins, or Java Web Start as paths for new Java applications.

## 8. Common Selection and Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Installing JDK 15 solely because the lesson belongs to the "Java 15" module | Learning environment relies on a line past its regular update lifecycle | Use a maintained JDK 25/21 LTS; practice stabilized knowledge. |
| Picking Java 27 just because it has the highest version number | Feature releases have short support windows | For learning and long-term projects, prefer LTS. |
| Installing a JRE instead of a JDK | Missing the `javac` compiler | Download a JDK package, then verify `javac --version`. |
| `java` and `javac` pointing to different versions | Compiling or running on unintended versions, causing hard-to-trace errors | Inspect paths, `JAVA_HOME`, `PATH`, and IDE settings. |
| Using APIs only available in a new JDK and running on an old JDK | Compatibility errors at compile time or runtime | Clarify the target, use `--release` when appropriate, and test on the target runtime. |
| Leaving a JDK patch un-updated for too long | Missing security patches and bug fixes | Update to vendor-supported patches; re-run tests after upgrading. |
| Copying preview examples or legacy guides | Code may have changed, been removed, or no longer be good practice | Read current API/specification docs; use standardized features. |

## 9. Pre-Lesson Checklist

- [ ] I chose **Temurin JDK 25 LTS** or a **supported LTS JDK** required by my project.
- [ ] I verified the download source, OS/CPU architecture, and that I am using a maintained patch.
- [ ] `java --version` and `javac --version` both report the expected major version.
- [ ] My IDE, terminal, and build tools use the right JDK; if a project has another target, I explicitly identified it.
- [ ] `HelloJdk.java` compiles and prints `Java OK` exactly.
- [ ] I apply only currently valid Java knowledge; older material on previews or retired technologies is cross-checked against current JDK docs.

## Official References for Verification and Updates

1. [Eclipse Adoptium — Temurin Releases](https://adoptium.net/temurin/releases/): download JDK packages by LTS, OS, architecture, and patch.
2. [Eclipse Adoptium — Installation](https://adoptium.net/installation): installation instructions for Windows, macOS, and Linux.
3. [Eclipse Adoptium — Temurin Support](https://adoptium.net/support/): release schedule, support policy, and lines still receiving updates.
4. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): Java release lifecycles and Oracle JDK licensing notes.
5. [Oracle JDK 25 — `javac` documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): compilation syntax and `--release` option.

**Practical conclusion:** without specific constraints, start with **Temurin JDK 25 LTS and its latest patch**; if your project requires **JDK 21 LTS**, follow the project. Verify `java`, `javac`, and the sample program, and study maintained standard APIs/features rather than copying JDK 15-era configurations.
