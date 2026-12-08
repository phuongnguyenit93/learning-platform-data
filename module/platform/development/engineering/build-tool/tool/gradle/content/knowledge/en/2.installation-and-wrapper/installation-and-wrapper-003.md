# Checking Gradle Version, JVM, and Execution Environment

## 1. Purpose and What to Distinguish

When a Gradle project runs on one machine but fails on another, the question "which version is being used?" actually has **multiple answers**. Before changing configuration or upgrading, identify:

1. **Project Gradle**: the version selected by the Gradle Wrapper from repository configuration.
2. **Globally installed Gradle**: the version invoked when running the `gradle` command directly on the machine (if present).
3. **JVM running Gradle**: the JVM that launches the client and the JVM executing the build inside the Gradle Daemon; these two JVMs can differ.
4. **JDK for compiling/running the application**: can be selected separately by Java Toolchains and does not have to match the JVM running Gradle.
5. **Execution environment**: operating system, CPU architecture, working directory, environment variables, IDE, CI, and Gradle/JDK download caches.

An accurate diagnosis requires recording all of the above **in the exact environment where the failure occurs**. Results from a local terminal do not automatically represent IntelliJ IDEA, containers, or CI.

## 2. Start from the Right Project Directory

The Gradle Wrapper is the recommended way to run Gradle because the repository dictates the version, ensuring team members and CI use the same distribution. A Gradle project root typically contains:

~~~text
project-root/
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── settings.gradle or settings.gradle.kts
└── build.gradle or build.gradle.kts
~~~

Build files may also reside in submodules; the Wrapper command must be invoked using the right path from the current directory.

**macOS/Linux (shell):**

~~~bash
pwd
ls -l gradlew gradle/wrapper/gradle-wrapper.properties
./gradlew --version
~~~

**Windows (PowerShell):**

~~~powershell
Get-Location
Test-Path .\gradlew.bat
Test-Path .\gradle\wrapper\gradle-wrapper.properties
.\gradlew.bat --version
~~~

If you are inside a subdirectory, move back to the project root or use a relative path to the Wrapper, such as `../../gradlew` on macOS/Linux. In PowerShell, the `.\` prefix explicitly runs a file in the current directory.

On the first run, the Wrapper may download the Gradle distribution over the network and cache it. Therefore, ZIP download, proxy, or DNS failures are environment setup issues—not sufficient evidence that project source code is broken.

## 3. Inspecting the Gradle Version Actually Invoked

### 3.1. Project Version: Wrapper

~~~bash
./gradlew --version
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat --version
~~~

This command prints the actual Gradle version executed along with environment information such as Groovy/Kotlin components, JVM, and OS; it does not run build tasks. In newer Gradle versions, the JVM section may separate **Launcher JVM** and **Daemon JVM**; older versions may display a single **JVM** label. Do not rely on fixed line positions in the output across all versions.

Inspect the configuration the Wrapper uses to download Gradle:

~~~bash
grep '^distributionUrl=' gradle/wrapper/gradle-wrapper.properties
~~~

~~~powershell
Select-String -Path .\gradle\wrapper\gradle-wrapper.properties -Pattern '^distributionUrl='
~~~

For example, the following line specifies the Gradle 8.5 distribution:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.5-bin.zip
~~~

The properties file describes the configured distribution; **the `./gradlew --version` output is direct evidence of the current run**. Check both if you suspect Wrapper files or cache anomalies. Do not edit `distributionUrl` just to "test" another version during diagnosis, as that change affects the entire project.

### 3.2. System-Installed Gradle Version

~~~bash
gradle --version
~~~

~~~powershell
gradle --version
~~~

This command works only if Gradle is installed separately and `gradle` is on `PATH`. If the command is not found while `./gradlew` or `.\gradlew.bat` works, the project is **not missing Gradle**: the Wrapper handles selecting and providing the distribution.

The output of `gradle --version` **may differ from** `./gradlew --version`. For projects with a Wrapper, prefer the Wrapper for builds, tests, CI, and documentation to avoid discrepancies from different global Gradle installations across machines.

## 4. Checking Java, JDK, and Environment Variables

### 4.1. Checking Java/Javac in the Terminal

**macOS/Linux:**

~~~bash
java -version
javac -version
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
command -v java
command -v javac
command -v gradle
~~~

**Windows PowerShell:**

~~~powershell
java -version
javac -version
$env:JAVA_HOME
Get-Command java
Get-Command javac
where.exe java
where.exe javac
~~~

How to interpret:

- **java -version** shows the `java` command resolved in the current shell environment, usually via `PATH`; version output may be written to standard error (stderr) even when the command succeeds.
- **javac -version** checks the Java compiler. If `java` runs but `javac` is missing, verify a full JDK and `PATH` instead of relying only on a Java Runtime.
- **JAVA_HOME** should point to the root directory of a valid JDK installation—for example, the folder containing `bin/java` and `bin/javac`—**not** the `bin` folder itself or the `java` binary.
- **command -v** and **Get-Command/where.exe** locate the actual executable being invoked. Checking only versions without checking paths can miss conflicts among multiple installed JDKs.

If `JAVA_HOME` and `PATH` point to two different JDKs, `java -version` does not necessarily reflect the JDK the Wrapper will choose. Combine these checks with output from Gradle itself.

### 4.2. Distinguishing Launcher JVM, Daemon JVM, and Toolchain

The **Launcher/Client JVM** starts the Gradle command. In a normal terminal, the Wrapper prefers a valid `JAVA_HOME`; if absent, it searches `java` on `PATH`. The **Gradle Daemon JVM** executes the build and can be chosen independently by Gradle, the IDE, or project configuration.

Configuration sources to know:

- **JAVA_HOME**: chooses the JDK for the shell-launched process; usually also the Daemon default when no other config is set.
- **org.gradle.java.home** in `gradle.properties`: can specify Java home for the Gradle build/Daemon process; does not change the JVM that already launched the client.
- **gradle/gradle-daemon-jvm.properties**: when a project uses *Daemon JVM criteria*, the Daemon JVM selection criteria take precedence over `JAVA_HOME` and `org.gradle.java.home`.
- **IDE Gradle JVM**: IntelliJ IDEA/Eclipse have their own JDK setting for running Gradle; IDE results may differ from the shell.
- **Java Toolchain**: selects the JDK for compiling, testing, or running toolchain-aware Java tasks; does not inherently determine the JVM running Gradle.

The following Groovy DSL configuration example selects Java 17 to run toolchain-aware Java tools:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This is a **syntactically standalone `build.gradle` example for a project applying the Java plugin**, not a terminal command. A project may run the Gradle Daemon on Java 21 while compiling source code with a Java 17 toolchain. Do not conclude a machine is using the wrong JDK simply because `java -version` and the toolchain version differ.

### 4.3. Viewing JDKs Discovered by Gradle

**macOS/Linux:**

~~~bash
./gradlew -q javaToolchains
./gradlew help --info
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat -q javaToolchains
.\gradlew.bat help --info
~~~

The `javaToolchains` task lists Java installations discovered by Gradle, including version, path, and vendor info (capabilities and detail depend on Gradle version/configuration). `help --info` provides more detailed logs on Daemon startup/selection and build configuration. These are deeper checks when `--version` output and shell environment alone do not explain a failure.

Note: **`--version` does not prove which JDK is used to compile**, and **`javaToolchains` does not mean every task uses the same JDK**. To verify for a specific task, inspect that task's toolchain configuration and relevant execution logs.

## 5. Checking Gradle and Java Compatibility

Gradle must run on a JVM supported by that Gradle version. Newer Java versions are **not automatically** compatible with older Gradle releases. Practical milestones:

| Case | Conclusion |
| --- | --- |
| Gradle 8.5 running on Java 21 | Supported according to Gradle's compatibility matrix. |
| Gradle 8.5 running on Java 22 | Not within the supported range for running Gradle on Java 22; support started in Gradle 8.8. |
| Gradle 9.x running Daemon on Java 8 or 11 | Incompatible: from Gradle 9.0, the JVM running the Gradle Daemon must be Java 17 or higher. |
| Build running Gradle on Java 21 while compiling code for Java 17 | Can be valid when using a Java Toolchain and compatible plugins/tasks. |

Check exact pairs in the official compatibility matrix: https://docs.gradle.org/current/userguide/compatibility.html. For projects with multiple plugins (Android Gradle Plugin, Kotlin, Spring Boot, etc.), also check **each plugin's compatibility matrix**, not just Gradle's.

If you encounter errors related to bytecode, plugins, or Java versions, record **the Gradle version, Daemon JVM, Java toolchain, and relevant plugin versions** before making adjustments.

## 6. Checking Execution Environment Beyond Versions

Compatible versions can still fail if the surrounding environment differs:

| Component | How to check | Significance |
| --- | --- | --- |
| OS and architecture | OS section in `--version`; machine/container system info | Distinguishes Windows, Linux, macOS, x64, ARM64; critical for native tools. |
| Working directory | `pwd` or `Get-Location` | Confirms the right Wrapper and project root; avoids calling the wrong script. |
| JAVA_HOME and PATH | Commands in section 4.1 | Detects multiple JDKs and inconsistent paths. |
| Gradle User Home | `GRADLE_USER_HOME` if set; default is typically `~/.gradle` | Stores Wrapper distributions, caches, and Daemon logs. |
| Network and proxy | Logs from the first Wrapper run | Identifies Gradle/JDK download or repository access failures as environment issues. |
| IDE | IDE Gradle JVM setting and project config | May use a different JDK than the terminal. |
| CI/container | Re-run inspection commands directly inside the job/container | Never guess versions from a developer workstation. |

Example to inspect Gradle User Home location (an empty value means the variable is not set to override the default):

~~~bash
printf 'GRADLE_USER_HOME=%s\n' "$GRADLE_USER_HOME"
~~~

~~~powershell
$env:GRADLE_USER_HOME
~~~

You can check Daemons of the same Gradle version currently managed by Gradle:

~~~bash
./gradlew --status
~~~

~~~powershell
.\gradlew.bat --status
~~~

**`--status`** lists running or recently stopped Daemons of the **same Gradle version**; it is not a tool to prove the JDK of every build or list Daemons across all versions. When determining the actual build JDK, prioritize Daemon JVM information and `--info` logs.

## 7. Common Failure Scenarios and How to Handle Them

### 7.1. `gradle` Fails but Wrapper Works

**Symptom:** `gradle: command not found` or `gradle` is not recognized as a command. **Common cause:** Gradle is not installed globally or `PATH` does not include it. **Resolution:** use `./gradlew` (macOS/Linux) or `.\gradlew.bat` (Windows) in projects with a Wrapper. Do not install global Gradle solely because of this error.

### 7.2. Wrapper Reports Java Not Found or Invalid JAVA_HOME

**Symptom:** `java` not found or message stating `JAVA_HOME` points to an invalid directory. **Check:** `java -version`, `javac -version`, `JAVA_HOME`, and actual `java` path. **Resolution:** install/select a compatible JDK; set `JAVA_HOME` to the JDK root, ensure `PATH` finds `java` when needed; open a new terminal to pick up updated environment variables. Then re-run Wrapper `--version`.

### 7.3. Incompatible Gradle and JDK

**Symptom:** build rejects Java version, JVM too old/new, or plugin errors when using a newer JDK. **Check:** Wrapper `--version`, Daemon JVM, compatibility matrix, and plugin versions. **Resolution:** choose a JDK supported by the current Gradle version, or plan a tested upgrade of the Wrapper/plugins. Do not arbitrarily change the team's Gradle version during diagnosis.

### 7.4. Terminal Works but IDE or CI Fails

**Symptom:** same repository, but IDE/CI reports different Java or Gradle. **Check:** run Wrapper `--version` and `java -version` in both environments, compare `JAVA_HOME`, IDE Gradle JVM, CI image/container/JDK setup, and Java Toolchains. **Resolution:** configure the proper JDK for each role; prefer consistent Wrapper usage locally and in CI.

### 7.5. Wrapper Missing Files or Cannot Download Distribution

**Symptom:** missing `gradle-wrapper.jar`, `GradleWrapperMain` not found, distribution download failure, or certificate/proxy errors. **Check:** complete set of Wrapper files, `distributionUrl`, and connection logs. **Resolution:** restore the standard Wrapper from version control or an approved project procedure; verify network/proxy/checksums. Never download random JARs from unverified sources.

### 7.6. Script Lacks Execute Permission on Unix

**Symptom:** `permission denied` when running `./gradlew`. Check file permissions with `ls -l gradlew`. If the file is legitimately the project's Wrapper and lacks the execute bit, run `chmod +x gradlew` per repository workflow and retry. Windows uses `gradlew.bat`, so this Unix permission fix does not apply there.

## 8. Quick Diagnostic Checklist Before Reporting a Bug

Follow sequentially in the **exact environment where the failure occurs**:

1. Verify the repository root and presence of Wrapper files.
2. Run Wrapper `--version` and record the Gradle version, JVM section, and OS.
3. Inspect `distributionUrl` and match it against the running Wrapper version; only use `gradle --version` when comparing against global Gradle.
4. Run `java -version` and `javac -version`; inspect `JAVA_HOME`, `PATH`, and the actual JDK.
5. If still unclear, run Wrapper `-q javaToolchains` and Wrapper `help --info` to locate relevant JDK/toolchain/Daemon details.
6. Check Gradle–JVM and plugin versions against compatibility docs; re-run the failing build command and keep the verbatim error log.

**Analysis example:** a machine has global Gradle 9.x, while the repository uses Wrapper 8.5. `gradle --version` may report 9.x while `./gradlew --version` reports 8.5; standard repository builds must still use Wrapper 8.5. If the terminal uses Java 21 and the build selects a Java 17 toolchain, this can be a valid setup: Java 21 runs Gradle, while Java 17 compiles code. Treat it as an error only when versions, plugins, or actual task requirements specify otherwise.

When reporting an issue to teammates, provide the command run, working directory, OS, Wrapper version, Launcher/Daemon JVM, `JAVA_HOME`, relevant toolchains, and the first log snippet pointing to the cause. Avoid sending just a single line saying "Gradle build failed", as it lacks the information needed to reproduce.

## 9. Official Reference Sources

- Gradle Wrapper: https://docs.gradle.org/current/userguide/gradle_wrapper.html
- Gradle Daemon and JVM selection: https://docs.gradle.org/current/userguide/gradle_daemon.html
- Java Toolchains: https://docs.gradle.org/current/userguide/toolchains.html
- Build environment and `org.gradle.java.home`: https://docs.gradle.org/current/userguide/build_environment.html
- Java/Gradle compatibility matrix: https://docs.gradle.org/current/userguide/compatibility.html

These pages point to the current documentation branch; for projects running older Gradle versions, open the **documentation matching the exact Wrapper version** to verify release-specific behavior.
