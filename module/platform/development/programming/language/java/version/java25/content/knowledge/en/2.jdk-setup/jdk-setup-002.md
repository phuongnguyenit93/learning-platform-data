# Installing the JDK, Configuring JAVA_HOME, and Verifying java and javac Versions

> **Chapter:** JDK 25 Setup  
> **Scope:** Java 25 (JDK 25, Long-Term Support/LTS release) on Windows, macOS, and Linux.  
> **Final Outcome:** The machine has a valid JDK 25; `JAVA_HOME` points to the JDK root directory; both `java` and `javac` resolve to the intended JDK and report version 25.

## 1. Why Check Both java and javac?

To learn and use Java 25, you need a **Java Development Kit (JDK)**. The JDK contains the JVM/runtime to run programs, the `javac` compiler to compile source code, and development tools such as `jar`, `javadoc`, `jshell`, and `jfr`.

On a machine with multiple JDKs installed, opening a terminal and seeing `java --version` return 25 is **not enough**: `javac` may still point to a different JDK. Maven, Gradle, an IDE, or an existing terminal window may also use a different version. Therefore, this lesson verifies **four independent items**:

| Component | Purpose | Expected State |
|---|---|---|
| `JAVA_HOME` | Path to the **root** directory of the JDK | Points to JDK 25, containing `bin/java` and `bin/javac` |
| `PATH` | Directory search order for executables | Finds `$JAVA_HOME/bin` (Unix) or `%JAVA_HOME%\bin` (Windows) ahead of unwanted JDKs |
| `java` | Runs applications / reports runtime | `java --version` shows feature release **25** |
| `javac` | Compiles source code | `javac --version` shows feature release **25** |

**Key distinction:** `JAVA_HOME` is not the name of the Java command. When you type `java`, the shell searches `PATH`. Build tools often also read `JAVA_HOME`. If the two diverge, a project may run on one JDK while compiling with another.

Conceptual diagram:

~~~mermaid
flowchart TD
    A["JAVA_HOME = JDK 25 root directory"]
    A --> B["bin/java\nJava runtime"]
    A --> C["bin/javac\nJava compiler"]
    D["PATH prioritizes JAVA_HOME/bin"] --> B
    D --> C
    E["Maven / Gradle / IDE"] -. "May have separate JDK settings" .-> A
~~~

Java 25 is an LTS branch well suited for modern Java development. Choose the **latest security update of the 25 line** at installation time rather than pinning the initial 25.0.0 release or an outdated patch URL.

## 2. Choosing a Distribution and the Right CPU Architecture

Many JDK vendors implement the Java SE specification. Two straightforward, official sources are:

- **Eclipse Temurin 25 (OpenJDK)**: [adoptium.net/temurin/releases](https://adoptium.net/temurin/releases/) — provides installers for supported platforms.
- **Oracle JDK 25**: [oracle.com/java/technologies/downloads](https://www.oracle.com/java/technologies/downloads/) — includes guides for [Windows/macOS/Linux](https://docs.oracle.com/en/java/javase/25/install/). When choosing Oracle JDK, review the license terms applicable to your version and deployment purpose.

Throughout this lesson, installation commands use **Eclipse Temurin 25** as the primary example. You may use Oracle JDK 25 if your project requires it; the principles for setting `JAVA_HOME` and verifying `java`/`javac` remain identical.

Select the installer matching your operating system and CPU architecture:

| Operating System | Check Architecture | Example Classification |
|---|---|---|
| Windows | `$env:PROCESSOR_ARCHITECTURE` in PowerShell, or System Information | Windows x64 → x64 installer |
| macOS | `uname -m` | Apple Silicon is typically `arm64`; Intel is `x86_64` |
| Linux | `uname -m` | `x86_64` typically corresponds to x64; `aarch64` corresponds to ARM64 |

Choose a **JDK**, not a runtime-only package, when you need `javac`. On Apple Silicon or ARM64 machines, do not default to an x64 package when a native ARM64 build is available. If your platform is not listed as supported by the vendor, check the Supported Platforms page instead of assuming every Java package will run.

**Verifying the installer file:** download from the official website, check the release name, architecture, and SHA-256 hash if the vendor publishes checksums. Example once downloaded into the current directory:

~~~powershell
# Windows PowerShell; replace file-name.msi with the actual filename.
Get-FileHash -Algorithm SHA256 .\file-name.msi
~~~

~~~bash
# Linux: replace file-name.tar.gz with the actual filename.
sha256sum file-name.tar.gz

# macOS:
shasum -a 256 file-name.pkg
~~~

Compare the output against the checksum **for that exact version and architecture** on the download page. The filenames above are placeholders, not files already on your machine.

## 3. Before Installing: Recording Existing JDKs

If Java is not installed yet, the commands below may report `command not found` or fail to find the command; that is a valid starting state.

### Windows PowerShell

~~~powershell
$env:PROCESSOR_ARCHITECTURE
java --version
javac --version
$env:JAVA_HOME
Get-Command java -All -ErrorAction SilentlyContinue
Get-Command javac -All -ErrorAction SilentlyContinue
~~~

### macOS / Linux

~~~bash
uname -m
java --version
javac --version
printf '%s\n' "$JAVA_HOME"
command -v java
command -v javac
~~~

Record the locations of any existing executables. Do not uninstall older JDKs if other projects still depend on them; multiple major releases can coexist. After installing Java 25, simply **select the desired version explicitly** for your terminal and build tools.

## 4. Installing JDK 25 on Windows

### 4.1. Option 1 — WinGet (PowerShell)

If Windows Package Manager (WinGet) is available, open PowerShell and run:

~~~powershell
winget install --id EclipseAdoptium.Temurin.25.JDK --exact
~~~

Inspect package details before installing if needed:

~~~powershell
winget show --id EclipseAdoptium.Temurin.25.JDK --exact
~~~

This WinGet command is documented in the [Temurin installation guide](https://adoptium.net/installation). Windows may prompt for elevation during installation. Once complete, **close the old terminal window and open a new PowerShell session** to reload environment variables.

### 4.2. Option 2 — MSI from Adoptium

Download the **JDK 25, Windows x64, MSI** package from the [Temurin download page](https://adoptium.net/temurin/releases/) if your platform is supported.

When running the MSI, on the component selection screen:

1. Keep the JDK installation and adding `bin` to `PATH`.
2. Enable **Update JAVA_HOME variable** (`FeatureJavaHome`) if you want the installer to set it for you.
3. Complete the setup and open a new PowerShell window to verify.

Per the [Adoptium Windows MSI documentation](https://adoptium.net/installation/windows), updating `JAVA_HOME` is an **optional feature**, so do not assume it is enabled by default. The installation directory typically looks like:

~~~text
C:\Program Files\Eclipse Adoptium\jdk-25...-hotspot\
    bin\
        java.exe
        javac.exe
~~~

The `jdk-25...-hotspot` segment only illustrates the folder naming pattern; **do not paste it verbatim** into `JAVA_HOME`. Retrieve the actual path from File Explorer or the following command:

~~~powershell
Get-ChildItem 'C:\Program Files\Eclipse Adoptium' -Directory
~~~

If you install Oracle JDK, the folder is typically under `C:\Program Files\Java\...`, not the Temurin path above.

### 4.3. Permanently Configuring JAVA_HOME via Windows UI

If the MSI did not set the variable or you prefer managing versions manually:

1. Open **Start → Edit the system environment variables → Environment Variables**.
2. Under **User variables** (current user only) or **System variables** (system-wide, requires appropriate privileges), create or edit `JAVA_HOME`.
3. Set its value to the **JDK 25 root directory**, such as an actual path like `C:\Program Files\Eclipse Adoptium\jdk-25.0.x.y-hotspot`. Do not append `\bin` to `JAVA_HOME`.
4. Edit the `Path` variable in the same scope, add `%JAVA_HOME%\bin`, and move it ahead of older Java paths if you want Java 25 to be the default.
5. Confirm all dialogs, **open a new PowerShell session**, and verify.

**Important:** A machine can have both User Path and System Path with multiple Java executables. If `where.exe java` lists an older Java binary first, inspect the relevant Path entries and how Windows merges them. You do not need to remove older JDKs if other projects still use them.

### 4.4. Setting JDK 25 for the Current PowerShell Session Only

If you want to test without modifying permanent settings:

~~~powershell
# REPLACE the example path with the real JDK 25 folder on your machine.
$jdkHome = 'C:\Program Files\Eclipse Adoptium\jdk-25.0.x.y-hotspot'

if (-not (Test-Path (Join-Path $jdkHome 'bin\javac.exe'))) {
    throw 'javac.exe not found; check the JDK path.'
}

$env:JAVA_HOME = $jdkHome
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java --version
javac --version
~~~

These commands only modify the **process environment** of the current PowerShell session and its child processes; use permanent configuration if you want the setting to persist in new terminals.

### 4.5. Verification on Windows

~~~powershell
$env:JAVA_HOME
Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe')
Test-Path (Join-Path $env:JAVA_HOME 'bin\javac.exe')

java --version
javac --version

where.exe java
where.exe javac

# Invoke Java/Javac directly via JAVA_HOME, independent of PATH.
& (Join-Path $env:JAVA_HOME 'bin\java.exe') --version
& (Join-Path $env:JAVA_HOME 'bin\javac.exe') --version
~~~

Both `Test-Path` checks must return `True`. If direct invocation shows 25 while `java` or `javac` does not, the issue is in `PATH` or shell executable resolution.

## 5. Installing JDK 25 on macOS

### 5.1. Installing the Right PKG

Download **Eclipse Temurin JDK 25** for `aarch64/ARM64` or `x64` depending on `uname -m`, choosing the `.pkg` installer from [Adoptium](https://adoptium.net/temurin/releases/). Open the installer and follow the prompts. The PKG installs under a directory in:

~~~text
/Library/Java/JavaVirtualMachines/
~~~

If using Oracle JDK, you can use the DMG installer per [Oracle's JDK 25 macOS guide](https://docs.oracle.com/en/java/javase/25/install/installation-jdk-macos.html). Do not apply Windows or Linux paths to macOS.

### 5.2. Finding JDK 25 with the System Tool

macOS provides `/usr/libexec/java_home` to select a JDK path by version. Open Terminal:

~~~bash
/usr/libexec/java_home -V
/usr/libexec/java_home -v 25
~~~

`-V` lists JDKs recognized by macOS; `-v 25` returns the `Home` directory of a Java 25 JDK. For PKG-installed JDKs, the path usually looks like:

~~~text
/Library/Java/JavaVirtualMachines/temurin-25.jdk/Contents/Home
~~~

This is an example layout; **use the output of `java_home` as the authoritative value**, since folder names vary by vendor.

### 5.3. Configuring Variables for the Current Terminal

~~~bash
export JAVA_HOME="$(/usr/libexec/java_home -v 25)"
export PATH="$JAVA_HOME/bin:$PATH"

printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
java --version
javac --version
~~~

To persist this for **zsh** (the default shell on modern macOS), add those two `export` lines to `~/.zshrc`, then open a new Terminal or run `source ~/.zshrc`. For bash, add them to your shell's corresponding startup file. Avoid duplicating entries repeatedly, which clutters `PATH` with redundant JDK paths.

### 5.4. Verification on macOS

~~~bash
printf '%s\n' "$JAVA_HOME"
test -x "$JAVA_HOME/bin/java" && echo 'java exists'
test -x "$JAVA_HOME/bin/javac" && echo 'javac exists'

"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version

java --version
javac --version
command -v java
command -v javac
~~~

**Note:** `command -v java` may print `/usr/bin/java`, which is the macOS stub launcher. To verify which real JDK is active, compare `/usr/libexec/java_home -v 25`, `JAVA_HOME`, and the `--version` output. If using an IDE, check its **Project SDK/Gradle JVM** separately; IDEs may not inherit Terminal environment variables.

## 6. Installing JDK 25 on Linux

You can install a vendor DEB/RPM package, use the Adoptium repository, or extract a platform-appropriate archive. On Ubuntu/Debian with the repository configured, the Temurin package is named **`temurin-25-jdk`**; do not assume that package exists in the OS default repositories.

### 6.1. Ubuntu/Debian — Installing via Adoptium APT

The following commands apply to Ubuntu/Debian releases **supported by Adoptium**, run under an account with `sudo` privileges. Example using a dedicated keyring and `signed-by` for APT:

~~~bash
sudo apt update
sudo apt install -y ca-certificates wget gpg
sudo install -d -m 0755 /etc/apt/keyrings

wget -qO - https://packages.adoptium.net/artifactory/api/gpg/key/public \
  | sudo gpg --dearmor -o /etc/apt/keyrings/adoptium.gpg
sudo chmod 0644 /etc/apt/keyrings/adoptium.gpg

echo "deb [signed-by=/etc/apt/keyrings/adoptium.gpg] https://packages.adoptium.net/artifactory/deb $(awk -F= '/^VERSION_CODENAME/{print $2}' /etc/os-release) main" \
  | sudo tee /etc/apt/sources.list.d/adoptium.list

sudo apt update
sudo apt install -y temurin-25-jdk
~~~

If the keyring file already exists, `gpg` may prompt before overwriting; inspect the existing state rather than blindly deleting keys. For derivative distros like Linux Mint, the repository codename may require `UBUNTU_CODENAME` instead of `VERSION_CODENAME`. Cross-check supported distros and package paths in [Adoptium's Linux installation guide](https://adoptium.net/installation/linux/).

After installation:

~~~bash
java --version
javac --version
ls -d /usr/lib/jvm/temurin-25-*
~~~

Do not assume `apt` automatically sets JDK 25 as the system default if another JDK is already installed.

### 6.2. Other Linux Distros — Native Packages or Archives

For Fedora/RHEL, openSUSE/SLES, or Alpine, check the exact package names and repository setup in [Adoptium Linux Installation](https://adoptium.net/installation/linux/). Do not run APT commands on distributions with different package managers.

If downloading a `.tar.gz` archive from an official source, extract it into a user-managed or administrative directory, for example:

~~~bash
# Example: archive downloaded from vendor with checksum already verified.
mkdir -p "$HOME/jdks"
tar -xzf temurin-25-linux-archive.tar.gz -C "$HOME/jdks"
~~~

The filename `temurin-25-linux-archive.tar.gz` is a **placeholder**; replace it with the actual archive name before running. After extraction, inspect the directory and locate the **root folder containing `bin/java` and `bin/javac`**, rather than setting `$HOME/jdks` itself as `JAVA_HOME` if there is a nested subdirectory.

For Oracle JDK, refer to the [JDK 25 Linux installation guide](https://docs.oracle.com/en/java/javase/25/install/installation-jdk-linux-platforms.html). Different packages may install the JDK into different paths and symlinks.

### 6.3. Configuring JAVA_HOME on Linux

First find the installed JDK 25 path. When installing `temurin-25-jdk` via APT on Linux x64, an example path is:

~~~text
/usr/lib/jvm/temurin-25-jdk-amd64
~~~

**Do not assume this exact path on your machine**: the name varies by architecture and package version. Run `ls -d /usr/lib/jvm/temurin-25-*` and choose the path containing `bin/javac`.

Set it in the current Bash session, substituting the actual path:

~~~bash
export JAVA_HOME="/usr/lib/jvm/temurin-25-jdk-amd64"
export PATH="$JAVA_HOME/bin:$PATH"

test -x "$JAVA_HOME/bin/javac" || echo "JAVA_HOME does not point to a JDK with javac"
java --version
javac --version
~~~

To persist across terminal sessions, add those two `export` lines to `~/.bashrc` for interactive Bash, or `~/.zshrc` for zsh. Open a new shell or run `source ~/.bashrc`. When running under systemd, containers, an IDE, or CI, **that process's environment** may differ from your interactive shell.

### 6.4. Multiple Java Installations and update-alternatives

On Debian/Ubuntu, list the default alternatives:

~~~bash
update-alternatives --list java
update-alternatives --list javac
~~~

To make Java 25 the system-wide default, select each command via:

~~~bash
sudo update-alternatives --config java
sudo update-alternatives --config javac
~~~

Choose entries pointing to **the same JDK 25**. Since this changes system-wide defaults, if multiple projects require different JDKs, prefer configuring `JAVA_HOME` and `PATH` per project/shell rather than changing the machine-wide alternative.

To trace the real target behind symlinks on Linux:

~~~bash
command -v java
command -v javac
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
~~~

`readlink -f` as shown applies to Linux; do not assume the flag behaves identically on macOS.

## 7. Thoroughly Verifying Java 25 and the Compiler

After installation, open a new terminal and run:

~~~text
java --version
javac --version
~~~

Valid output looks similar to (illustrative only—vendor/build/release date vary by update):

~~~text
openjdk 25.0.x ...
OpenJDK Runtime Environment ...
OpenJDK 64-Bit Server VM ...

javac 25.0.x
~~~

**Criteria:** both `java` and `javac` report feature release **25**. The patch component (`.0.x`) varies depending on when you install; ideally runtime and compiler come from the same consistent JDK.

Beyond versions, invoke binaries directly via `JAVA_HOME` to rule out `PATH` issues:

~~~bash
# macOS / Linux
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
~~~

~~~powershell
# Windows PowerShell
$env:JAVA_HOME
& (Join-Path $env:JAVA_HOME 'bin\java.exe') --version
& (Join-Path $env:JAVA_HOME 'bin\javac.exe') --version
~~~

You can also inspect the `java.home` property used by the runtime:

~~~bash
java -XshowSettings:properties -version
~~~

Look for `java.home` in the output. If it points to another JDK, the shell is invoking a different runtime than expected. `java.home` is reported by the running JVM and may not match the `JAVA_HOME` string character-for-character (due to canonical paths/symlinks), but both should resolve to the same JDK 25.

### 7.1. Compiling and Running a Standard Java Test Program

Create `VerifyJdk.java` in a dedicated test directory:

~~~java
public class VerifyJdk {
    public static void main(String[] args) {
        System.out.println("JDK feature = " + Runtime.version().feature());
    }
}
~~~

In a terminal inside the directory containing the file:

~~~bash
javac VerifyJdk.java
java VerifyJdk
~~~

Expected output:

~~~text
JDK feature = 25
~~~

This confirms `javac` **can actually compile** and `java` executes the generated class. If you also want a Java 25 check without preview flags, try a **compact source file and instance main** (finalized in Java 25):

~~~java
// Save as Hello25.java
void main() {
    IO.println("Hello from Java " + Runtime.version().feature());
}
~~~

Run:

~~~bash
java Hello25.java
~~~

Expected output:

~~~text
Hello from Java 25
~~~

This example uses `IO.println` and Java 25's compact source syntax; **`--enable-preview` is not required**. If it fails to run, re-check `java --version` and confirm the file is actually being run by Java 25. Other Java 25 topics such as module imports, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and JFR are covered separately once the JDK baseline is verified.

## 8. Aligning IDE, Maven, Gradle, and CI on the Same JDK

Having `java` work in the terminal does not mean every tool is using Java 25:

- **IntelliJ IDEA / Eclipse / VS Code Java:** check the JDK/SDK configured at both workspace and project level; you may need to re-select the path after installation.
- **Maven:** check Maven's runtime with `mvn -version`. If builds use another compiler, inspect Maven Toolchains and compiler settings.
- **Gradle:** run `./gradlew --version` (Unix/macOS) or `.\gradlew.bat --version` (Windows) when the project uses the Gradle Wrapper. The Gradle daemon and Java toolchain can use different JDKs.
- **CI/CD:** configure JDK 25 explicitly in the job or toolchain; do not rely on a runner's default `java`.

Example setting the Java 25 target for a Maven build (when supported by the Maven Compiler Plugin and tools in use):

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
~~~

With Gradle Groovy DSL and a Gradle version supporting Java 25 toolchains:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}
~~~

Toolchains let builds intentionally select Java 25. However, a project deployed on an older runtime may require a different `--release` to maintain backward compatibility; **never raise the target release simply because you installed JDK 25**. Before upgrading, verify frameworks, build plugins, tests, libraries, and deployment environments before changing the bytecode target.

## 9. Common Troubleshooting

| Symptom | Common Cause | Verification and Fix |
|---|---|---|
| `java` is not recognized | `bin` missing from `PATH` or terminal has not reloaded environment | Check `JAVA_HOME`, update `PATH`, and open a new terminal |
| `java --version` is 25, `javac --version` is 21 | Multiple JDKs in `PATH`, resolving to different locations | Use `where.exe` (Windows) or `command -v`/`readlink -f` (Linux) and test direct binaries under `JAVA_HOME` |
| `JAVA_HOME` points to `.../bin` | Wrong directory level | Change to the **root** directory containing `bin` |
| `JAVA_HOME` is right but `java` stays on old version | Older Java appears earlier in `PATH`; terminal not restarted | Check `PATH` ordering and restart terminal/IDE |
| `JAVA_HOME` is empty, yet `java` runs | `java` resolved via `PATH`, variable not set for build tools | Set `JAVA_HOME` to the verified JDK |
| `javac` missing | Runtime-only package installed or compiler path absent from `PATH` | Install a **JDK** package and verify `bin/javac` |
| `/usr/libexec/java_home -v 25` fails on macOS | JDK not installed or not registered with macOS | Check PKG/DMG install, `java_home -V`, and architecture |
| `sudo apt install temurin-25-jdk` cannot find package | Adoptium APT repo not added or distro/codename unsupported | Verify keyring, sources list, and supported distros in Adoptium docs |
| Maven/Gradle still uses older Java | Tool or daemon selected a different JDK | Check `mvn -version`, `gradlew --version`, toolchain config, and restart daemon/IDE |
| `UnsupportedClassVersionError` running JDK 25-built classes | Runtime too old for Java 25 class files (major version 69) | Upgrade target runtime or compile with an appropriate `--release` |
| `error: release version 25 not supported` | Active `javac` belongs to a JDK older than 25 | Check `javac --version` and build toolchain |
| Java works in container differently from host | Container uses its own JDK and does not inherit host `JAVA_HOME` | Inspect inside the container and adjust base image/toolchain |
| Installed correctly, yet output differs by shell | PowerShell, CMD, zsh, bash, or IDE initializes its own environment | Verify inside the **exact process/shell** running builds or tests |

### Isolating Issues Without Breaking Existing Setups

On any operating system, follow this order:

1. Verify `bin/java` and `bin/javac` exist **inside the real JDK 25 directory**.
2. Invoke both binaries via **absolute paths** to confirm that exact JDK's version.
3. Point `JAVA_HOME` to the root directory and ensure `PATH` prioritizes its `bin` folder.
4. Open a new terminal, re-verify `java` and `javac`, then check Maven/Gradle/IDE.
5. Once the environment is stable, compile/run tests or Java 25 exercises.

This approach also helps when a machine needs Java 21 and Java 25 side by side. You do not have to remove Java 21 to use Java 25: select versions per task and keep build configurations reproducible.

## 10. Completion Criteria and Self-Check Questions

### Acceptance Checklist

- [ ] Downloaded JDK 25 from an official source matching OS/CPU; verified installer and checksum where published.
- [ ] JDK directory contains both `bin/java` and `bin/javac`.
- [ ] `JAVA_HOME` points to the **root directory** of JDK 25.
- [ ] `PATH` resolves to the selected JDK 25 binaries.
- [ ] Both `java --version` and `javac --version` report feature release **25**.
- [ ] Direct execution via `JAVA_HOME` also reports version 25.
- [ ] `VerifyJdk.java` compiles and runs, printing `JDK feature = 25`.
- [ ] Active IDE and build tools use the right JDK or toolchain for the project target.
- [ ] Can explain the difference between `JAVA_HOME`, `PATH`, `java`, and `javac`.

### Review Questions

1. Why is seeing `java --version = 25` **insufficient** to conclude the machine has JDK 25 configured properly?
2. If `JAVA_HOME` points to `.../bin`, what happens when a build tool appends `/bin/javac`?
3. Why can macOS report `command -v java = /usr/bin/java` even when running JDK 25?
4. On a machine with both Java 21 and 25, what should you check before modifying `update-alternatives` or `PATH` order?
5. When Maven reports target 25 is unsupported even though `java --version` is 25, which commands and settings should you inspect?

## 11. Official References

- [Eclipse Adoptium — Install Eclipse Temurin](https://adoptium.net/installation): JDK downloads, WinGet, and cross-platform installation options.
- [Eclipse Adoptium — Windows MSI](https://adoptium.net/installation/windows): PATH and JAVA_HOME features in the MSI installer.
- [Eclipse Adoptium — macOS PKG](https://adoptium.net/installation/macOS): installing JDK via PKG on macOS.
- [Eclipse Adoptium — Linux packages](https://adoptium.net/installation/linux/): repositories and the `temurin-25-jdk` package name.
- [Oracle — JDK 25 Installation Guide](https://docs.oracle.com/en/java/javase/25/install/): installing and verifying Oracle JDK 25 on Windows, macOS, and Linux.
- [Oracle — Java SE 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): finalized language changes in Java 25, including compact source files and instance main methods.

> **Takeaway:** What matters is not merely “Java 25 is installed,” but **a valid JDK path, matching runtime and compiler versions, and build tools using the right toolchain**. That forms the baseline for practicing current Java 25 features and safely evaluating JDK upgrade impact.
