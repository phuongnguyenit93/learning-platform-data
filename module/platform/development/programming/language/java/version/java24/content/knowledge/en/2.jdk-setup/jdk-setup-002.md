# Installing JDK 24 and Managing Multiple JDK Versions Side by Side

> **Scope:** setting up an environment to learn, compile, and test Java 24 capabilities while keeping other JDKs intact for active projects. Content has been cross-checked against official documentation through **November 29, 2026**.

## 1. Why Keep Multiple JDKs on One Machine?

A development machine can serve three needs at the same time:

- **JDK 24** to verify behavior specific to that release, such as Stream Gatherers (JEP 485), the Class-File API (JEP 484), changes around virtual threads, AOT, and post-quantum cryptographic algorithms.
- **JDK 25 LTS or JDK 21 LTS** to develop and run systems that require a long-term security update stream, depending on the JDK vendor's support policy.
- **Per-project JDK requirements**: one application compiles for Java 21, a library needs testing on Java 24, and another application has moved to Java 25.

**Lifecycle note:** Java 24 was released in March 2025 as a six-month (**non-LTS**) release. According to the Eclipse Adoptium roadmap, the Temurin 24 branch **reached End of Support in September 2025**. At the time of writing, use archived JDK 24 builds for learning, bug reproduction, and compatibility testing in controlled environments; for production, choose a maintained LTS line and check the vendor's specific update policy. Do not treat an archived JDK 24 installation as a source of new security patches. Sources: [Adoptium – Temurin Support](https://adoptium.net/support/), [Oracle – Java SE 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).

### Distinguishing Four Concepts

| Component | Role | How to check |
| --- | --- | --- |
| **JDK** | Development kit containing `java`, `javac`, `jshell`, `javadoc`, `jlink`, etc. | `javac -version` |
| **`JAVA_HOME`** | Path to the **JDK root directory**, not the `bin` directory | Print the environment variable in a terminal |
| **`PATH`** | Determines which `java`/`javac` executable is found when typing the short command name | `where.exe java` (Windows) or `type -a java` (Unix) |
| **Build toolchain** | The JDK Maven/Gradle uses for compilation and test tasks; may differ from the JDK running Maven/Gradle itself | Toolchain configuration and build logs |

A very common pitfall: installing JDK 24 **does not mean** `java` automatically switches to 24. And changing `JAVA_HOME` **does not guarantee** a terminal will invoke the right `java` if another `bin` directory appears earlier in `PATH`.

## 2. Choosing a Release and Preparing Installation

1. Check your OS and CPU architecture: Windows x64; Linux x64 or AArch64; macOS Intel (`x86_64`) or Apple Silicon (`arm64`). Choose the right **OS + architecture + JDK**, and do not pick a JRE by mistake.
2. Pick a trusted JDK distribution, such as **Eclipse Temurin** or **Oracle JDK**, and review the corresponding license terms. Distributions may differ in update schedules, packaging, and terms of use, even at the same Java language level.
3. Because JDK 24 has reached end of life, go to official archives instead of assuming package managers still offer version 24:
   - [Oracle JDK 24 Archive](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html) — provides **24.0.2** for listed platforms along with SHA-256 links.
   - [Eclipse Temurin – Releases](https://adoptium.net/temurin/releases/?version=24) and [archive installation guide](https://adoptium.net/installation/archives) — locate version 24 using version/platform filters if still listed.
4. Verify the downloaded file's SHA-256 against the value **published by the vendor for that exact file**. Extract or install only after it matches.

The manual installation commands below use **Oracle JDK 24.0.2** from the archive page above and assume the file was downloaded into `Downloads`. If you use Temurin or another distribution, substitute the appropriate filename, extracted directory path, and license; do not assume all packages share identical directory names.

## 3. Windows: Installing the ZIP Separately from Other JDKs

Download the **Windows x64 Compressed Archive** (`jdk-24.0.2_windows-x64_bin.zip`) from Oracle's page. Using a ZIP archive lets you place multiple JDKs in separate directories without altering system-wide configuration.

Open **PowerShell** and run:

```powershell
# Compare the printed SHA-256 hash with the hash on the official download page.
Get-FileHash -Algorithm SHA256 "$HOME\Downloads\jdk-24.0.2_windows-x64_bin.zip"

# Extract; the Oracle 24.0.2 ZIP contains the jdk-24.0.2 directory.
New-Item -ItemType Directory -Force "$HOME\jdks" | Out-Null
Expand-Archive -LiteralPath "$HOME\Downloads\jdk-24.0.2_windows-x64_bin.zip" -DestinationPath "$HOME\jdks"

# Invoke JDK 24 directly without changing the system PATH.
& "$HOME\jdks\jdk-24.0.2\bin\java.exe" --version
& "$HOME\jdks\jdk-24.0.2\bin\javac.exe" -version
```

To make **only the currently open PowerShell terminal** use JDK 24:

```powershell
$env:JAVA24_HOME = "$HOME\jdks\jdk-24.0.2"
$env:JAVA_HOME = $env:JAVA24_HOME
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
Get-Command java -All
where.exe java
```

At this point `java` and `javac` must both report **24.0.2**, while `Get-Command`/`where.exe` helps spot any other Java installations on the path. These `$env:` changes take effect only for the current PowerShell process and its child processes; opening a new terminal reverts to the original setup.

If you use an MSI/EXE installer, open a new terminal afterward and re-verify `JAVA_HOME` and `PATH` ordering. With multiple JDKs, keep paths separate and switch per terminal or per project. **Do not overwrite `PATH` in bulk or use `setx PATH` as a JDK-switching mechanism**: doing so can introduce conflicts or drop existing `PATH` entries.

## 4. Linux: Extracting into a User Directory

For **Linux x64**, download `jdk-24.0.2_linux-x64_bin.tar.gz` from the Oracle Archive. For ARM64/AArch64, choose the matching ARM64 file and adjust the filenames below.

```bash
# Verify architecture and SHA-256 before extracting.
uname -m
sha256sum "$HOME/Downloads/jdk-24.0.2_linux-x64_bin.tar.gz"

mkdir -p "$HOME/jdks"
tar -xzf "$HOME/Downloads/jdk-24.0.2_linux-x64_bin.tar.gz" -C "$HOME/jdks"

# Verify JDK 24 directly.
"$HOME/jdks/jdk-24.0.2/bin/java" --version
"$HOME/jdks/jdk-24.0.2/bin/javac" -version
```

To switch to JDK 24 in the **current shell**:

```bash
export JAVA24_HOME="$HOME/jdks/jdk-24.0.2"
export JAVA_HOME="$JAVA24_HOME"
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
type -a java
readlink -f "$(command -v java)"
```

On Linux, `readlink -f` resolves the actual target of the `java` link (if that utility is available). If you use `update-alternatives` or DEB/RPM packages, the system may manage Java commands machine-wide; you still need to check which JDK is used by your terminal, IDE, and build tools. You do not need to change the machine-wide default Java just to try Java 24.

## 5. macOS: Using the Built-In JDK Selector

Check `uname -m`: `arm64` corresponds to Apple Silicon, and `x86_64` corresponds to Intel. Download the matching **macOS DMG** package for JDK 24 from the archive page and install it per the vendor's instructions. For JDKs registered with the system, macOS provides `/usr/libexec/java_home` to list and select versions.

```bash
# List JDKs recognized by macOS.
/usr/libexec/java_home -V

# Switch to Java 24 for the current terminal.
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
echo "$JAVA_HOME"
type -a java
```

If `/usr/libexec/java_home -v 24` reports no matching runtime found, verify that you installed a JDK (not a JRE) with the right architecture and that it appears in the `-V` list. If you only **extract an archive** instead of running an installer, the JDK path may need to point directly to the `Contents/Home` directory inside the macOS bundle structure; see [Adoptium's archive guide](https://adoptium.net/installation/archives).

## 6. Switching Between JDKs as Needed

### 6.1. Simplest Method: Keep Separate Directories and Invoke Exact Paths

For example, on Windows you might have `~/jdks/jdk-24.0.2` alongside an LTS build in its own directory. Run each JDK's executable directly to stay independent of the default Java:

```powershell
& "$HOME\jdks\jdk-24.0.2\bin\java.exe" --version
# Replace the path below with the actual path of your installed LTS JDK.
& "$HOME\jdks\jdk-25\bin\java.exe" --version
```

The same applies on Linux:

```bash
"$HOME/jdks/jdk-24.0.2/bin/java" --version
# Replace the LTS JDK path with the actual path on your machine.
"$HOME/jdks/jdk-25/bin/java" --version
```

This is useful for testing a single command, especially when JDK 24 is kept only for bug reproduction. To switch a complete project, use a version manager or Java toolchains as shown next.

### 6.2. SDKMAN! on Linux, macOS, and WSL

[SDKMAN!](https://sdkman.io/usage/) lets you install and select multiple JDKs in a compatible shell environment. After setting up SDKMAN! according to its official instructions:

```bash
sdk list java        # View currently offered distributions and IDs.
sdk current java     # View the active version.
sdk use java 25.0.5-tem  # Example ID; use an ID actually present in sdk list.
sdk default java 25.0.5-tem
```

- `sdk use java <ID>` switches the version only in the current terminal.
- `sdk default java <ID>` sets the default version for new terminals.
- `sdk install java <ID>` can only install IDs that SDKMAN! currently lists or supports downloading.

Because **JDK 24 is EOSL**, IDs for this branch may no longer appear in `sdk list java` when you run it. **Do not assume** `sdk install java 24.0.2-tem` will always work; when version 24 is unavailable, download an official archive as described in Sections 3–5.

Once SDKMAN! manages the JDK required by a project, you can record the configuration inside the project directory:

```bash
sdk env init          # Create .sdkmanrc from the current environment.
cat .sdkmanrc         # Check the recorded JDK ID, edit if needed.
sdk env               # Apply the version from .sdkmanrc.
sdk env clear         # Return to the default version when leaving the project.
```

Example `.sdkmanrc` for a JDK available in SDKMAN!:

```properties
# Example ID; replace with an ID available on your team's machines.
java=25.0.5-tem
```

You can commit `.sdkmanrc` to Git so the team shares the same version, provided all members can install the pinned ID. SDKMAN! also supports `sdk env install` to install SDKs that still have a download source.

### 6.3. jEnv on macOS/Linux

[jEnv](https://github.com/jenv/jenv) fits well when JDKs are already installed separately and you want per-directory selection. **jEnv does not download JDKs itself**: install your JDKs first, configure `jenv init` in your shell startup file, and register the paths:

```bash
# Example for macOS, after installing JDK 24 and JDK 25.
jenv add "$(/usr/libexec/java_home -v 24)"
jenv add "$(/usr/libexec/java_home -v 25)"
jenv enable-plugin export    # Keep JAVA_HOME synchronized with jEnv's selected version.
jenv versions               # Inspect the actual version aliases.

# Use an exact alias from your machine's `jenv versions`; 24.0.2 is an example.
jenv local 24.0.2
java -version
```

`jenv local` creates a `.java-version` file in the project; `jenv global` sets the user default, and `jenv shell` sets it for the current terminal. Enabling `export` is necessary if other tools rely on `JAVA_HOME`. On Linux, replace `/usr/libexec/java_home` with the root path of each installed JDK.

| Need | What to use | Limitation to remember |
| --- | --- | --- |
| Run a single command on JDK 24 | Call `.../jdk-24.../bin/java` directly | Does not change the JDK for Maven/IDE |
| Switch terminal JDK quickly | `JAVA_HOME` + `PATH`, `sdk use`, `jenv shell` | Affects only matching environments; verify afterward |
| Pin JDK per project directory | `.sdkmanrc`, `.java-version` | ID/alias must exist on each teammate's machine |
| Pin JDK for consistent builds | Gradle/Maven toolchains | Requires compatible JDK, plugins, and tooling |

## 7. Pinning the JDK Version at the Project Level with Gradle and Maven

Running `java -version` in a terminal only tells you **which Java the terminal invokes**. Gradle can run on one JVM while using a different Java toolchain to compile and test; Maven can likewise select another JDK via the Toolchains Plugin. Therefore, if you want your team and CI to use the right JDK, declare the requirement in the build configuration itself.

### 7.1. Gradle with Kotlin DSL

In `build.gradle.kts` for a project that needs to **compile and test with JDK 24**:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(24)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24)
}
```

`languageVersion = 24` selects the JDK for Java tasks that support toolchains; `options.release = 24` instructs `javac` to compile against Java 24 APIs and class format. When you want the application to **run on Java 21**, set `release` to `21` and avoid using APIs introduced in Java 22–24; better yet, verify with a test suite on an actual JDK 21.

Per the [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), **Gradle 8.14 and later** support Java 24 both as a toolchain and as the JVM running Gradle. Inspect the project's Gradle Wrapper (`./gradlew --version` or `gradlew.bat --version` on Windows) rather than relying on a globally installed Gradle. Gradle discovers installed JDKs; automatic toolchain downloading depends on configured JDK provisioning repositories, and you cannot assume an end-of-support JDK 24 build will be auto-downloaded.

```bash
./gradlew --version      # JVM actually running Gradle.
./gradlew javaToolchains # Toolchains discovered by Gradle.
./gradlew test           # Run tests per project configuration.
```

### 7.2. Maven: Combining `--release` with Toolchains

In `pom.xml`, you can declare the **compilation target** and **JDK selection requirement** separately. The snippets below are child elements of `<project>`:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
    <toolchain.jdk.version>[24,25)</toolchain.jdk.version>
</properties>

<build>
    <plugins>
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
                        <goal>select-jdk-toolchain</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The range `[24,25)` selects versions from 24 (inclusive) up to below 25—that is, the JDK 24 line. Toolchains Plugin 3.2.0+ includes JDK discovery for installed JDKs; if JDK 24 is not found, point to its location via `JAVA24_HOME` or declare `~/.m2/toolchains.xml` per the official documentation. You can inspect what Maven discovers:

```bash
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
mvn -version
mvn test
```

`mvn -version` shows the JDK **running Maven**, which is not enough to prove which JDK the plugin chose for compilation. Check the toolchain selection output in the build log and your test results. The `maven.compiler.release` property uses `javac --release`, controlling language version, bytecode, and **callable Java SE APIs**; it does not install or select a JDK on its own. See [Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/), [JDK discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html), and [Compiler Plugin – `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html).

### 7.3. IDE and CI

In IntelliJ IDEA, Eclipse, or other IDEs, verify the **Project SDK**, module SDKs, Gradle JVM / Maven Runner settings, and test runners. These can all be independent of your terminal's `JAVA_HOME`. When the IDE and command line produce different results, compare each process's `java.home` path instead of looking only at a "Java 24" label.

On CI, declare the JDK explicitly for each job, use the repository's `mvnw`/`gradlew`, and run the matrix on **actively supported versions**. For Java 24 regression tests, use a dedicated job and provision a temporary environment from a checksum-verified archive; do not use an EOSL Java 24 build as a runtime serving real users.

## 8. Hands-On Exercise: Verifying JDK 24 and Its APIs

After switching your terminal to JDK 24, verify both the **runtime** and the **compiler**:

```bash
java -version
javac -version
jshell --version
```

Create `Check24.java` (inside a practice directory, not inside the JDK installation directory):

```java
import java.util.List;
import java.util.stream.Gatherers;

public class Check24 {
    public static void main(String[] args) {
        var groups = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(groups);
    }
}
```

```bash
javac --release 24 Check24.java
java Check24
```

Expected output:

```text
[[1, 2], [3, 4], [5]]
```

`Stream.gather` and `Gatherers.windowFixed` are **standardized APIs in Java 24** (JEP 485), so `--enable-preview` is not needed for this example. This test confirms the compiling JDK provides Java 24 APIs. If you run the resulting `.class` file on JDK 21, the older JVM will throw `UnsupportedClassVersionError` because it does not support the Java 24 bytecode format. For Java 24 features that **remain in preview**, both compile-time and runtime flags (`--enable-preview`) are needed; check each feature's status rather than enabling preview for every program.

## 9. Troubleshooting Installation and Version Conflicts

| Symptom | Common cause | How to verify / fix |
| --- | --- | --- |
| `java -version` prints 21/25 right after installing 24 | `PATH` prioritizes another JDK or terminal hasn't picked up changes | Run `<JDK24>/bin/java` directly; inspect `Get-Command java -All`, `where.exe java`, or `type -a java` and fix `PATH` order in the **exact terminal**. |
| `java` is 24 but `javac` is another version | Runtime and compiler come from two different directories | Compare executable paths and put `<JDK24>/bin` first in `PATH`. |
| `JAVA_HOME` points to `.../bin` | Set one directory level too deep | Point to the **JDK root** (the directory containing `bin`). |
| `javac: command not found` / `javac` not recognized | JRE only, wrong `PATH`, or incomplete JDK extraction | Check `<JDK>/bin/javac` exists and install a full **JDK**. |
| macOS cannot find JDK 24 via `java_home` | Installed package not registered, wrong architecture, or archive extracted manually | Run `/usr/libexec/java_home -V`, or check the JDK's `Contents/Home` path. |
| Gradle reports Java 24 toolchain not found | Gradle did not detect the JDK or lacks toolchain provisioning | Run `./gradlew javaToolchains`, configure JDK detection/provisioning, and verify Gradle Wrapper **>= 8.14**. |
| Maven reports JDK toolchain mismatch | Missing JDK 24 or misconfigured metadata/version range | Check `display-discovered-jdk-toolchains`; verify `JAVA24_HOME`, `toolchains.xml`, and version range. |
| `UnsupportedClassVersionError` | Running newer bytecode on an older JVM | Use a sufficiently new runtime or compile with the appropriate `--release` and test on the target runtime. |
| IDE gives different results from terminal | IDE has its own Project SDK or Runner JVM | Inspect all IDE SDK/JVM settings and restart processes as needed. |

To identify the exact runtime inside a running Java application, print `System.getProperty("java.home")` and `Runtime.version()`; this is more reliable when multiple JDKs appear in `PATH` or in CI.

## 10. Recommended Workflow for Real-World Projects

1. **Define the target runtime** for the product and its security update policy; prefer an LTS release supported by your vendor, such as JDK 25 LTS or JDK 21 LTS where appropriate.
2. **Keep JDK 24 isolated** in its own directory for labs and regression testing. Record vendor, patch (`24.0.2`), OS, architecture, and checksum; never use downloads from unverified sources.
3. **Standardize versions per project** using `.sdkmanrc`/`.java-version` if the team uses a version manager, and configure Gradle/Maven toolchains in the build files. For apps targeting Java 21, enforce `--release 21` and run tests on an actual Java 21 runtime.
4. **Cross-check all three layers**: terminal `java`/`javac`, the JDK selected by Maven/Gradle, and the JDK running the process/tests. Avoid confusing the Java running the build tool with the Java compiling the code.
5. **Upgrade deliberately**: run builds and tests on the target LTS line, re-measure scenarios involving virtual threads, AOT, native calls, security, and performance if your app uses them; verify enablement flags for each capability in the documentation of the exact JDK version.

**Lesson takeaway:** you should be able to install and invoke **JDK 24** independently; switch back to an **LTS JDK** without removing JDK 24; understand why your terminal, IDE, and build tools can run different JDKs; use project configuration to reproduce environments accurately; and avoid deploying an end-of-support JDK 24 build to production.

## References

- [Eclipse Adoptium – Temurin Support / Java release lifecycles](https://adoptium.net/support/).
- [Oracle – Java SE 24 Archive Downloads](https://www.oracle.com/java/technologies/javase/jdk24-archive-downloads.html).
- [Oracle – JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/).
- [Adoptium – Archive Installation and SHA-256 verification](https://adoptium.net/installation/archives).
- [SDKMAN! – Usage / managing multiple SDKs and `.sdkmanrc`](https://sdkman.io/usage/).
- [jEnv – README / `local`, `global`, `export`](https://github.com/jenv/jenv).
- [Gradle – Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) and [Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html).
- [Apache Maven – Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/) and [Compiler `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html).
- [OpenJDK JEP 485 – Stream Gatherers](https://openjdk.org/jeps/485).
