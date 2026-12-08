# Installing Apache Maven and Configuring JAVA_HOME and PATH on Windows, Linux, and macOS

## 1. Objectives and Principles

After this article, you can install Apache Maven, configure the JDK and environment variables across all three operating systems, and verify that the `mvn` command runs with the right Java version.

**Maven** is a Java project management and build tool driven by `pom.xml`. The `mvn` command requires Java to run; when compiling Java programs, projects usually require a **JDK** (with `javac`), not just a Java Runtime.

Three paths to distinguish:

| Component | Where does it point? | Example |
| --- | --- | --- |
| `JAVA_HOME` | The **root directory of the JDK**, containing the `bin` subdirectory | `C:\Program Files\Java\jdk-21` or `/usr/lib/jvm/java-21-openjdk-amd64` |
| `MAVEN_HOME` | The **root directory of the extracted Maven distribution**; optional, used for convenient path management | `C:\tools\apache-maven-3.10.0` or `/opt/maven/apache-maven-3.10.0` |
| `PATH` | List of directories containing programs searched when running commands | Includes `JAVA_HOME/bin` and `MAVEN_HOME/bin` (Windows uses `\`) |

`JAVA_HOME` must **not** point to `bin`, `java.exe`, a JRE directory, or an installer file. `PATH`, on the other hand, contains the `bin` directories. On Windows, `Path` entries are separated by semicolons (`;`); Linux/macOS use colons (`:`). The OS resolves commands in `PATH` order, so older Java/Maven installations may be picked up before newer ones.

At the time of writing (11/2026), examples in this article use **Apache Maven 3.10.0** and **JDK 21**. Maven 3.10.0 requires at least JDK 8 to run; however, the JDK used to build must meet the project's and plugins' requirements. If a project specifies another Maven/JDK version, prefer the version verified by the project.

## 2. Common Preparation Before Installing Maven

1. Install a **JDK** matching your OS and CPU architecture (x64 or ARM64). You can obtain a JDK from a reputable provider such as Eclipse Temurin/Adoptium or your OS's official packages. Note the actual JDK directory after installation.
2. Open a **new terminal** and check:

~~~text
java -version
javac -version
~~~

Both commands should run. `java -version` can succeed with a JRE alone; `javac -version` confirms the JDK compiler is present. The printed version depends on the JDK you installed.

3. From https://maven.apache.org/download.cgi, download the Maven **Binary** (`apache-maven-3.10.0-bin.zip` or `apache-maven-3.10.0-bin.tar.gz`); do not choose the `-src` package if you only need to use Maven. The release page provides SHA-512 checksums/signatures to verify integrity. The version name below is a consistent example; when using a newer version, substitute the corresponding file and directory names.
4. Extract into a stable directory outside your project source tree. The extracted directory must contain `bin/mvn` (Unix) or `bin/mvn.cmd` (Windows), along with `conf` and `lib`. You do **not** need to compile Maven from source.

## 3. Windows 10/11

### Step 1 — Install JDK and extract Maven

Install JDK 21 using the Windows installer. For example, if the JDK is actually installed at `C:\Program Files\Java\jdk-21`, the file `C:\Program Files\Java\jdk-21\bin\javac.exe` must exist. Other JDK vendors may create different paths: always use the path on your machine.

Extract `apache-maven-3.10.0-bin.zip` to:

~~~text
C:\tools\apache-maven-3.10.0\
  bin\
    mvn.cmd
  conf\
  lib\
~~~

Avoid accidentally creating double-nested paths such as `C:\tools\apache-maven-3.10.0\apache-maven-3.10.0\bin`, unless you intentionally use that exact path.

To verify SHA-512 before extracting, open PowerShell in the folder containing the downloaded file:

~~~powershell
Get-FileHash .\apache-maven-3.10.0-bin.zip -Algorithm SHA512
~~~

Compare the value against the SHA-512 checksum file linked from the Maven download page; use the archive only if it matches.

### Step 2 — Configure persistent environment variables via the Windows UI

Open **Start → Edit the system environment variables → Environment Variables**. Choose **User variables** if using only the current account, or **System variables** when needed for all users and you have administrator privileges.

Create or edit:

- `JAVA_HOME` = `C:\Program Files\Java\jdk-21` (replace with the **actual JDK path**).
- `MAVEN_HOME` = `C:\tools\apache-maven-3.10.0`.
- In `Path`, add **two separate entries**: `%JAVA_HOME%\bin` and `%MAVEN_HOME%\bin`.

Do not delete existing `Path` entries. If multiple JDK/Maven versions appear, adjust the order of entries so the desired version takes precedence. Click OK to save all dialogs and **close and reopen** PowerShell, Command Prompt, and IDE terminals.

### Step 3 — Verify with the terminal's exact syntax

In **PowerShell**:

~~~powershell
$env:JAVA_HOME
$env:MAVEN_HOME
where.exe java
where.exe javac
where.exe mvn
java -version
javac -version
mvn -version
~~~

In **Command Prompt (cmd.exe)**, the variable-printing syntax differs from PowerShell:

~~~bat
echo %JAVA_HOME%
echo %MAVEN_HOME%
where java
where javac
where mvn
java -version
javac -version
mvn -version
~~~

`mvn -version` should display the Maven version, `Maven home`, and the Java used by Maven. Check that the `Java home` path and Java version number match the intended JDK.

To **test temporarily in a single PowerShell window** without writing to system environment variables:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:MAVEN_HOME = 'C:\tools\apache-maven-3.10.0'
$env:Path = "$env:JAVA_HOME\bin;$env:MAVEN_HOME\bin;$env:Path"
mvn -version
~~~

This applies only to the current PowerShell session and its child processes; replace the JDK path if yours differs. Do not use `setx PATH` carelessly, as it can easily overwrite or corrupt the existing `Path`.

## 4. Linux (Ubuntu/Debian, Fedora/RHEL, and other distributions)

### Step 1 — Install JDK and determine JAVA_HOME

Example on Ubuntu/Debian with an OpenJDK 21 package:

~~~bash
sudo apt update
sudo apt install openjdk-21-jdk
java -version
javac -version
readlink -f "$(command -v javac)"
~~~

Example on Fedora or a `dnf`-based distribution with the corresponding package:

~~~bash
sudo dnf install java-21-openjdk-devel
java -version
javac -version
readlink -f "$(command -v javac)"
~~~

Package names and JDK locations vary by distribution release; if the package above is unavailable, choose a JDK package supported by your distribution. `readlink -f "$(command -v javac)"` returns the absolute path to the real `javac`, for example `/usr/lib/jvm/java-21-openjdk-amd64/bin/javac`. Strip `/bin/javac` to obtain `JAVA_HOME`; that example gives `/usr/lib/jvm/java-21-openjdk-amd64`.

### Step 2 — Install Maven using the official binary archive

Assuming the downloaded archive is in `~/Downloads`:

~~~bash
cd "$HOME/Downloads"
sha512sum apache-maven-3.10.0-bin.tar.gz
sudo mkdir -p /opt/maven
sudo tar -xzf apache-maven-3.10.0-bin.tar.gz -C /opt/maven
ls /opt/maven/apache-maven-3.10.0/bin/mvn
~~~

Compare the printed SHA-512 against the official checksum before trusting the archive. When extracted this way, `MAVEN_HOME` is `/opt/maven/apache-maven-3.10.0`. `sudo` is used only for installing into `/opt`; you **do not need** `sudo mvn` when building projects.

### Step 3 — Add variables to your shell profile

If using **Bash**, open `~/.bashrc` and add (the JDK path is an Ubuntu example; replace it according to your `readlink` output):

~~~bash
export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
export MAVEN_HOME=/opt/maven/apache-maven-3.10.0
export PATH="$JAVA_HOME/bin:$MAVEN_HOME/bin:$PATH"
~~~

Load the configuration in the current Bash session and verify:

~~~bash
source ~/.bashrc
printf '%s\n' "$JAVA_HOME"
command -v java
command -v javac
command -v mvn
java -version
javac -version
mvn -version
~~~

If using **Zsh** on Linux, put the `export` lines in `~/.zshrc` and run `source ~/.zshrc`. For a Bash login shell, configuration may belong in `~/.profile` or `~/.bash_profile` depending on the distribution; check your shell and where profiles are sourced. Avoid appending the same `PATH` entries multiple times across profile files, as this creates duplicate entries.

**Option via package manager:** `sudo apt install maven` (Debian/Ubuntu) or `sudo dnf install maven` (Fedora/RHEL if provided by the repo) installs Maven into a system-managed location; the version may differ from the one on the Apache site. When choosing this approach, there is no need to also extract the tarball into `/opt` or manually add `MAVEN_HOME/bin`. Still run `mvn -version` to see the actual version.

## 5. macOS (Apple Silicon and Intel)

### Step 1 — Install JDK and obtain the exact JDK path

Install JDK 21 for your machine's architecture using the `.pkg` installer from your JDK vendor. macOS provides the `/usr/libexec/java_home` utility to list and select JDKs:

~~~bash
/usr/libexec/java_home -V
/usr/libexec/java_home -v 21
java -version
javac -version
~~~

`/usr/libexec/java_home -v 21` should return the matching JDK directory, typically inside `/Library/Java/JavaVirtualMachines/.../Contents/Home`. If it reports that Java 21 was not found, install the proper JDK before setting `JAVA_HOME`.

### Step 2 — Extract Maven into a user directory

For example, when the downloaded archive is in `~/Downloads`:

~~~bash
shasum -a 512 "$HOME/Downloads/apache-maven-3.10.0-bin.tar.gz"
mkdir -p "$HOME/tools"
tar -xzf "$HOME/Downloads/apache-maven-3.10.0-bin.tar.gz" -C "$HOME/tools"
ls "$HOME/tools/apache-maven-3.10.0/bin/mvn"
~~~

Verify the checksum against the Apache page. With this method, `sudo` is not required and `MAVEN_HOME` will be `$HOME/tools/apache-maven-3.10.0`.

### Step 3 — Configure Zsh (default shell on modern macOS)

Open `~/.zshrc` and add:

~~~zsh
export JAVA_HOME="$(/usr/libexec/java_home -v 21)"
export MAVEN_HOME="$HOME/tools/apache-maven-3.10.0"
export PATH="$JAVA_HOME/bin:$MAVEN_HOME/bin:$PATH"
~~~

Then open a new terminal or reload the configuration:

~~~zsh
source ~/.zshrc
printf '%s\n' "$JAVA_HOME"
command -v mvn
java -version
javac -version
mvn -version
~~~

If you use Bash instead of Zsh, put the configuration in the profile Bash actually reads (usually `~/.bash_profile` for login shells), then source that file.

**Homebrew option:** If Homebrew is installed and `brew shellenv` is configured, you can run `brew install maven`. `brew` then manages the Maven version and `mvn` path; you do not need to extract the tarball manually or add `MAVEN_HOME/bin`. Install/select a JDK matching the project's requirements separately and verify with `mvn -version`.

## 6. Verifying Results and Separating Environment Errors from Project Errors

**Minimum check on any OS** after opening a new terminal:

~~~text
java -version
javac -version
mvn -version
~~~

Use the paths printed by `mvn -version` to verify **Maven home**, **Java version**, and **Java home**. Specific output varies by machine, so do not copy a sample output verbatim and treat it as the sole standard.

Check which command is running when multiple installations exist:

| Windows PowerShell / cmd | Linux / macOS |
| --- | --- |
| `where.exe java`, `where.exe javac`, `where.exe mvn` (in cmd use `where`) | `command -v java`, `command -v javac`, `command -v mvn`; `type -a mvn` to find duplicates |
| PowerShell: `$env:JAVA_HOME`, `$env:Path`; cmd: `echo %JAVA_HOME%`, `echo %PATH%` | `printf '%s\n' "$JAVA_HOME"` and `printf '%s\n' "$PATH"` |

If you are in a directory **that already has a `pom.xml`**, try running `mvn validate` so Maven reads and validates the project model. The first build may require Internet access to download plugins/dependencies. A successful `mvn -version` only proves Maven can launch; a failed `mvn validate` may indicate issues with `pom.xml`, plugin versions, proxies, or artifact repositories.

### Common Errors

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| `mvn: command not found` / `'mvn' is not recognized` | Maven's `bin` is not in the current terminal's `PATH` | Verify the exact directory containing `mvn`/`mvn.cmd`, fix `PATH`, open a new terminal, and run `command -v mvn` or `where.exe mvn` |
| `JAVA_HOME is not defined correctly` | `JAVA_HOME` points to `bin`, a JRE, a non-existent path, or a moved JDK | Point it to the **JDK root**; ensure `bin/java` and `bin/javac` (`.exe` on Windows) exist |
| `java -version` works, but `javac` does not run | Only a JRE is installed, or `PATH` points to an installation without a compiler | Install a full JDK; check `JAVA_HOME/bin/javac` and `PATH` ordering |
| `mvn -version` uses a different Java than expected | `JAVA_HOME`, profile, terminal, or IDE uses an older Java; multiple JDKs present | Compare `JAVA_HOME`, `where.exe java`/`command -v java`, and Maven's `Java home` line; fix variables and reopen IDE/terminal |
| Multiple Maven installs and `mvn` runs the wrong version | An older Maven comes earlier in `PATH`, or a package manager provides another version | Use `where.exe mvn` / `type -a mvn`; reorder `PATH` or use the project's Maven Wrapper |
| `Permission denied` on Linux/macOS | Executable lacks execute permission, often due to improper copying | Check permissions with `ls -l "$MAVEN_HOME/bin/mvn"`; official tarballs normally preserve permissions, so apply `chmod +x` only when actually missing |
| Errors downloading dependencies/plugins or SSL/proxy issues | Maven started successfully, but cannot reach artifact repositories | Check network, proxy, mirror/`settings.xml`, and JDK CAs; do not mistake this for a `mvn` installation error |
| Installed on Windows, but `mvn` does not work in WSL (or vice versa) | Windows and WSL are two separate environments | Install/configure JDK, Maven, and `PATH` separately inside WSL Linux, or run in a Windows terminal |

### Notes When Working with Multiple JDKs, IDEs, or CI

- Terminal, VS Code, IntelliJ IDEA, and CI environments may pick different JDKs. Beyond `java -version`, always check `mvn -version` **inside the environment actually running the build**. IDEs may have separate settings for Maven runner and Project SDK.
- If a project needs to compile with a JDK different from the one running Maven, see **Maven Toolchains**; changing `JAVA_HOME` only changes the Java running Maven and does not automatically satisfy every `release` level and plugin.
- `MAVEN_HOME` is optional for manually installed Maven. Only Maven's `bin` directory needs to be in `PATH`; avoid setting legacy `M2_HOME` unless a tool explicitly requires it. Do not mix multiple Maven versions in `PATH`.
- For projects with **Maven Wrapper**, prefer the scripts committed with the project: Windows `.\mvnw.cmd -version`; Linux/macOS `./mvnw -version`. The Wrapper manages the Maven version per project and may download the distribution at runtime; a suitable JDK is still required. Do not generate a wrapper if an exercise specifically asks to install system Maven.

## 7. Self-Check List

- Installed a **complete JDK**, and both `java -version` and `javac -version` run.
- `JAVA_HOME` is the **root directory** of the right JDK, without a trailing `bin`.
- `mvn`/`mvn.cmd` exists in the `bin` directory of the chosen Maven installation; `PATH` points to this directory.
- Opened a new terminal after changing environment variables; `mvn -version` shows the expected Maven and JDK.
- If `mvn` runs but the build fails, checked `pom.xml`, network settings, and **project** Java requirements before reinstalling Maven.

**Official documentation:** [Maven Installation](https://maven.apache.org/install.html) · [Maven Downloads](https://maven.apache.org/download.cgi) · [Maven Release History](https://maven.apache.org/docs/history) · [Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html) · [Temurin JDK](https://adoptium.net/temurin/releases/).
