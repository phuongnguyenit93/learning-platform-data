# Configuring JAVA_HOME, PATH, and Verifying Both `java` and `javac` Belong to JDK 24

## Objectives

After this lesson, you will be able to:

1. Distinguish the JDK installation directory (`JAVA_HOME`) from the executable search list (`PATH`).
2. Configure JDK 24 for terminals on Windows, macOS, or Linux.
3. Verify that **both `java` (the launcher) and `javac` (the compiler)** are invoked from the exact same JDK 24, even when multiple Java versions are installed.
4. Resolve common errors when the terminal, IDE, and build tools select different JDK versions.

> **Version context (November 2026):** JDK 24 was released in March 2025 as a **non-LTS** release; Oracle ended regular updates for branch 24 in September 2025. This lesson uses JDK 24 for learning, experimentation, or reproducing an environment for a project that requires that specific version. For new production projects, choose a vendor-supported LTS branch such as JDK 25 and review the distribution's security update policy. The configuration and verification steps below still apply to modern JDKs; only the version number and installation path change.

## 1. Understanding `JAVA_HOME`, `PATH`, and the Two Java Commands

| Component | Role | Expected value when using JDK 24 |
|---|---|---|
| `JAVA_HOME` | Environment variable pointing to the **root directory** of the JDK; commonly read by build tools and IDEs. | E.g., `C:\Program Files\Java\jdk-24` or `/opt/jdk-24`; **do not** append `bin`. |
| `PATH` | Ordered list of directories searched by the OS or shell when a command name is entered. | Includes JDK 24's `bin` directory ahead of other Java installations when using JDK 24 in the terminal. |
| `java` | Java launcher that runs programs on the JVM. | `java --version` reports version **24**. |
| `javac` | Java source compiler, included in a full JDK. | `javac --version` reports version **24**. |

For example, if `JAVA_HOME=/opt/jdk-24`, the two executables reside at `/opt/jdk-24/bin/java` and `/opt/jdk-24/bin/javac`. On Windows, these correspond to `bin\java.exe` and `bin\javac.exe`.

**Common pitfall:** setting `JAVA_HOME` **does not automatically** force the terminal to use that JDK. `java` and `javac` are resolved via `PATH` (or a Java version manager's shims). You must verify the variable value, the reported versions, **and** the actual executable paths.

Before configuring, install a **full JDK 24** matching your OS and CPU architecture. Verify the installation directory contains both `bin/java` and `bin/javac` (Windows: `.exe`). A minimal runtime built with `jlink` can run applications but does not include the compiler.

## 2. Windows 10/11: Persistent Setup via Environment Variables

The example below assumes the JDK is installed in `C:\Program Files\Java\jdk-24`. **This is an illustrative path for one distribution**, not a mandatory location: directories for Eclipse Temurin, Microsoft OpenJDK, or other vendors may differ. Open File Explorer to confirm the exact installation directory.

1. Verify that `C:\Program Files\Java\jdk-24\bin\java.exe` and `C:\Program Files\Java\jdk-24\bin\javac.exe` exist.
2. Open Start and search for **Edit environment variables for your account** (or open **System Properties → Advanced → Environment Variables**).
3. Under **User variables** (current account only), create or edit `JAVA_HOME` to the **JDK root directory path**, such as `C:\Program Files\Java\jdk-24`. To apply machine-wide, an administrator can configure it under **System variables**.
4. Select the matching `Path` variable → **Edit** → add an entry `%JAVA_HOME%\bin`. If older Java entries—such as another JDK or `Oracle\Java\javapath`—are found earlier, adjust their priority order appropriately in `Path`. Note that Windows merges System `Path` and User `Path`, so the order within a single list may not determine the overall search order.
5. Click **OK** to save all dialogs, and **open a new PowerShell/CMD window** before testing. Terminals opened prior to the change may still hold the old environment.

In the new **PowerShell** window, run:

```powershell
# Configured JDK path and presence of both executables
$env:JAVA_HOME
Test-Path "$env:JAVA_HOME\bin\java.exe"
Test-Path "$env:JAVA_HOME\bin\javac.exe"

# Verify the exact JDK inside JAVA_HOME
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version

# Inspect paths resolved via PATH (first line has highest priority)
where.exe java
where.exe javac

# Verify the commands the terminal actually invokes
java --version
javac --version
```

Both `Test-Path` calls must return `True`. When targeting JDK 24 in the terminal, the first line of `where.exe java` and `where.exe javac` should point to the `bin` folder of the same JDK 24, and both `--version` commands must report branch 24. If they do not match, see the troubleshooting section at the end.

In **CMD**, the corresponding verification commands are:

```bat
echo %JAVA_HOME%
where java
where javac
java --version
javac --version
```

If you only want to test a setup in **a single PowerShell session** without making permanent changes, run:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-24'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
java --version
javac --version
```

These `$env:` assignments affect only the current PowerShell process and its child processes. For persistent settings, use the Environment Variables UI as shown above.

## 3. macOS: Selecting the Right JDK with `/usr/libexec/java_home`

For JDKs recognized by macOS, `/usr/libexec/java_home` finds the right root directory without guessing vendor-specific paths.

First, list the available JDKs:

```bash
/usr/libexec/java_home -V
```

Locate JDK 24 in the list, then configure the current terminal session (macOS typically uses `zsh`):

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"

printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
test -x "$JAVA_HOME/bin/java" && echo "java found"
test -x "$JAVA_HOME/bin/javac" && echo "javac found"

command -v java
command -v javac
java --version
javac --version
```

If `/usr/libexec/java_home -v 24` fails to find a matching installation, install a JDK 24 build for the right architecture, re-check the `-V` output, and **do not proceed with an unverified `JAVA_HOME` value**.

To apply this configuration automatically to new **interactive zsh** sessions, add the two `export` lines to `~/.zshrc`:

```bash
export JAVA_HOME="$(/usr/libexec/java_home -v 24)"
export PATH="$JAVA_HOME/bin:$PATH"
```

Open a new terminal (or run `source ~/.zshrc`) and check again. If you use bash or a JDK version manager, place the configuration in the startup file appropriate for that shell or tool.

**Why check the resolved paths?** macOS can provide `/usr/bin/java` as a forwarding shim to an installed JDK. When you want the terminal session to prioritize JDK 24 via `PATH`, `command -v java` and `command -v javac` should resolve to the files inside `$JAVA_HOME/bin`. Running `"$JAVA_HOME/bin/java" --version` and `"$JAVA_HOME/bin/javac" --version` directly helps compare against any wrapper shim.

## 4. Linux: Specifying the JDK Directory and Checking Symbolic Links

On Linux, a JDK may live under `/usr/lib/jvm/...` if installed via a package manager, or `/opt/jdk-24` if you extracted an archive manually. **Replace the illustrative path below with the actual root directory of JDK 24 on your machine.**

In bash/zsh, configure the current shell session:

```bash
export JAVA_HOME="/opt/jdk-24"
export PATH="$JAVA_HOME/bin:$PATH"

test -x "$JAVA_HOME/bin/java" && echo "java found"
test -x "$JAVA_HOME/bin/javac" && echo "javac found"

command -v java
command -v javac
java --version
javac --version
```

To apply to new interactive shell sessions, add the two `export` lines to `~/.bashrc` for bash (or `~/.zshrc` for zsh), then open a new terminal. Login shells, CI environments, or system services may load different startup files; in those contexts, declare the variables in the corresponding launch configuration.

Many distributions use symbolic links or `alternatives` to pick the default Java. Inspect the resolved target paths:

```bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
```

The `readlink -f` command above works on Linux systems with GNU coreutils. If `java` and `javac` both report version 24 yet resolve to two different JDK directories, fix the configuration; matching **version numbers** alone do not guarantee they belong to **the same installation**. To change the system-wide default Java, check `update-alternatives` (Debian/Ubuntu) or `alternatives` (some other distributions); that is separate from a user's `JAVA_HOME`.

## 5. Consistent Verification Procedure

Run all **three verification layers** after each installation, JDK switch, or `PATH` change:

| Verification layer | What to confirm | Why it matters |
|---|---|---|
| 1. Environment variable | `JAVA_HOME` points to the **JDK 24 root directory**; `bin` contains both `java` and `javac`. | Prevents build tools from failing to locate the JDK or mistakenly pointing to `bin`. |
| 2. Versions | Both `java --version` **and** `javac --version` report `24` or `24.0.x`. | Avoids running a 24 runtime with a compiler from another version (or vice versa). |
| 3. Executable provenance | Resolved commands point to `bin` of the **same JDK 24 installation**, accounting for symlinks on Linux. | Catches cases where two different distributions both carry version 24. |

Example valid version output (illustrative only; vendor name, patch, and build date may differ):

```text
$ java --version
openjdk 24.0.2 2025-07-15
...

$ javac --version
javac 24.0.2
```

On macOS/Linux, you can invoke the two binaries inside `JAVA_HOME` explicitly to compare against those found on `PATH`:

```bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
java --version
javac --version
```

On Windows PowerShell, use the call operator `&` with the `.exe` paths as in Section 2. If the two pairs differ, the cause is usually `PATH` order, a forwarding shim, or a JDK version manager.

### Additional Check Using an Actual Program

Create `VerifyJdk24.java`:

```java
public class VerifyJdk24 {
    public static void main(String[] args) {
        System.out.println("java.version = " + System.getProperty("java.version"));
        System.out.println("java.home    = " + System.getProperty("java.home"));
    }
}
```

In the directory containing that file, run:

```bash
javac --release 24 VerifyJdk24.java
java VerifyJdk24
```

`java.version` should start with `24`, and `java.home` shows the actual runtime directory used. The JDK 24 compiler supports `--release 24` to target Java 24 APIs and language features. If `java` runs but `javac` does not, the environment lacks the full Java development toolkit.

> **Verification scope:** These commands prove that the current terminal session uses JDK 24. IDEs, Maven, Gradle, CI, or container shells may each have their own JDK settings. Inspect **Project SDK**, **Gradle JVM**, **Maven toolchain**, **Gradle Java toolchain**, or container/runner configuration whenever those environments give different results.

## 6. Diagnosing Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `java --version` is 24, `javac --version` is 21/25 or not found | `PATH` picks up another JDK's compiler, or the runtime lacks a compiler. | Verify both binaries exist in `$JAVA_HOME/bin` (Windows: `%JAVA_HOME%\bin`), inspect resolved paths for both commands, and fix `PATH` ordering. |
| `JAVA_HOME` is set to `...\jdk-24\bin` | Variable points one directory level too deep. | Change it to the **root** directory `...\jdk-24`; add `bin` only in `PATH`. |
| `java` / `javac` not found despite having a JDK | Shell hasn't loaded the new `PATH`, or the configured path does not exist. | Verify the binaries on disk, open a new terminal, and inspect variable values and command resolution. |
| Windows still uses an older Java | Another `Path` entry has higher priority, including entries in `System Path` or `Oracle\Java\javapath`. | Run `where.exe java` and `where.exe javac`; reorder the relevant entries in the active environment configuration. |
| macOS does not recognize JDK 24 | JDK is not installed or does not appear in `java_home`'s list. | Run `/usr/libexec/java_home -V`; install a compatible distribution and re-query with `-v 24`. |
| Linux uses another version via `/usr/bin/java` | A symlink, `alternatives`, or a JDK manager controls the selection. | Trace the target with `readlink -f`; reconfigure `PATH` or the default version using whichever mechanism is active. |
| Terminal reports 24, but IDE/Gradle/Maven reports another JDK | The tool has its own JDK/toolchain config or a daemon holds old environment variables. | Check the tool's JDK setting, restart the IDE/terminal/daemon if needed, and re-run verification inside that environment. |

Avoid fixing `PATH` by deleting unrelated entries wholesale or overwriting the entire variable. When a system needs multiple Java versions, select the JDK at the project or shell-session level so other projects remain unaffected.

## 7. Completion Checklist

- [ ] A **full JDK 24** is installed and its exact root directory is known.
- [ ] `JAVA_HOME` points to the root directory, **not** the `bin` directory.
- [ ] `PATH` prioritizes JDK 24's `bin` directory in the environment where it is needed.
- [ ] Both `java --version` and `javac --version` report **24**.
- [ ] Executable paths have been checked and confirmed to belong to the same JDK 24 installation.
- [ ] (Optional) `VerifyJdk24.java` compiled and ran successfully.

## Official References

- [Oracle — JDK 24 Installation Guide](https://docs.oracle.com/en/java/javase/24/install/): installation steps on Windows, macOS, and Linux.
- [Oracle — Installation of the JDK on macOS](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-macos.html): using `/usr/libexec/java_home` to locate JDK versions.
- [Oracle — Installation of the JDK on Linux](https://docs.oracle.com/en/java/javase/24/install/installation-jdk-linux-platforms.html): installation directories, symbolic links, and `alternatives`.
- [Microsoft Learn — Get started with Java on Windows](https://learn.microsoft.com/en-us/windows/dev-environment/java): configuring `JAVA_HOME`, `Path`, and verifying `java`/`javac`.
- [Inside Java — The Arrival of Java 24](https://inside.java/2025/03/18/the-arrival-of-java-24/): six-month release cadence and end-of-regular-updates milestone for JDK 24.
