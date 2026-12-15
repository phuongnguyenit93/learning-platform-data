# Configuring JAVA_HOME, PATH, and Verifying java with javac

To develop with Java 27, your machine needs **JDK 27** installed and the operating system must be able to find the commands in the JDK's tools directory. Two commonly used environment variables are **JAVA_HOME** and **PATH**:

- **JAVA_HOME** points to the root directory of the selected JDK. Build tools and development environments can read this variable to locate the JDK to use.
- **PATH** contains the list of directories the operating system searches when a user runs a command. Add the JDK's **bin** directory to PATH so you can invoke **java** and **javac** from any working directory.

When configuring, use the actual path of the JDK 27 installed on your machine. Directory names may differ depending on the vendor and update number.

## 1. Distinguishing JDK, JAVA_HOME, and PATH

**JDK (Java Development Kit)** is the toolkit used to develop Java applications. It includes:

- **java**: launches the Java Virtual Machine to run programs.
- **javac**: compiles Java source code into bytecode.
- Other development and diagnostic tools bundled with the JDK.

When programming, install JDK 27. Having only the command to run Java without the **javac** compiler is not enough for a standard compilation workflow.

| Component | Value to Configure | Role |
|---|---|---|
| **JAVA_HOME** | Path to the JDK 27 root directory | Tells development tools where the JDK is located |
| **PATH** | Path to the JDK's **bin** directory | Allows invoking **java** and **javac** from the terminal |
| **java** | Executable in **JAVA_HOME/bin** | Runs Java programs |
| **javac** | Executable in **JAVA_HOME/bin** | Compiles Java source code |

For example, if the JDK is installed at **C:\Program Files\Java\jdk-27** on Windows:

- **JAVA_HOME** is **C:\Program Files\Java\jdk-27**.
- The PATH entry to add is **%JAVA_HOME%\bin**.
- Do not set **JAVA_HOME** to **C:\Program Files\Java\jdk-27\bin**; this variable points to the JDK root directory.

On macOS and Linux, the principle is the same: **JAVA_HOME** points to the root directory, while PATH contains the **bin** directory inside that folder.

## 2. Locating the JDK 27 Installation Directory

Before editing environment variables, identify the correct JDK directory. Installation paths are not fixed across different vendors or installation methods.

### Windows

Open PowerShell and check existing Java commands:

~~~powershell
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac
~~~

If the JDK is installed but not yet in PATH, these commands may not find results. In that case, check the installation folder you chose or the JDK vendor's default folder. A valid root directory must contain a **bin** directory with **java.exe** and **javac.exe** inside.

### macOS

macOS provides the **java_home** utility to list and select installed JDKs:

~~~bash
/usr/libexec/java_home -V
/usr/libexec/java_home -v 27
~~~

The second command prints the root directory of a JDK with major version 27. If no matching result is found, check your JDK 27 installation.

### Linux

The installation path depends on the Linux distribution and how the JDK was installed. Some systems place JDKs under **/usr/lib/jvm**, though the specific folder name may vary.

If the **javac** command is already found, you can view the actual path of the compiler:

~~~bash
readlink -f "$(command -v javac)"
~~~

The output usually ends with **/bin/javac**; the parent directory of **bin** is the corresponding JDK root directory. If **javac** is not found yet, check the JDK installation location using your package manager or the vendor's guide.

## 3. Configuring on Windows

Environment variables can be configured at the user account level or system-wide. For a personal development machine, user-level configuration is usually sufficient.

### Persistent Configuration via the Windows UI

1. Open Start and search for **Edit environment variables for your account** or **Edit the system environment variables**.
2. In the Environment Variables window, create a new variable named **JAVA_HOME**.
3. Set the value of **JAVA_HOME** to the JDK 27 root directory path, for example **C:\Program Files\Java\jdk-27**.
4. Select the **Path** variable in the user scope, open **Edit**, and add a new entry: **%JAVA_HOME%\bin**.
5. Move the JDK 27 entry above older Java entries if they also appear in PATH.
6. Save the configuration windows and open a new terminal window.

Do not enter quotation marks around the path value when filling in the environment variable field. If the JDK is installed elsewhere, use the actual path instead of the example.

### Temporary Configuration in PowerShell

The following commands take effect only in the current PowerShell window:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-27'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
~~~

Verify immediately in that window:

~~~powershell
$env:JAVA_HOME
java --version
javac --version
~~~

Closing the PowerShell window ends this temporary configuration. To apply it for future sessions, configure the environment variables through the Windows UI as shown above.

### Temporary Configuration in Command Prompt

If using Command Prompt (**cmd.exe**), you can set variables for the current window:

~~~bat
set "JAVA_HOME=C:\Program Files\Java\jdk-27"
set "PATH=%JAVA_HOME%\bin;%PATH%"
~~~

Then run:

~~~bat
java --version
javac --version
where java
where javac
~~~

## 4. Configuring on macOS

On macOS, you can retrieve the JDK 27 path with **/usr/libexec/java_home** instead of memorizing the installation path.

In the active terminal, run:

~~~bash
export JAVA_HOME="$(/usr/libexec/java_home -v 27)"
export PATH="$JAVA_HOME/bin:$PATH"
~~~

These two commands apply to the current terminal session. To configure them automatically for future sessions, add them to the startup file appropriate for your shell. For zsh, this is typically **~/.zshrc**; for bash, it is typically **~/.bash_profile** or **~/.bashrc** depending on how the terminal launches the shell.

After saving the file, open a new terminal or reload the configuration file. For example, with zsh:

~~~bash
source ~/.zshrc
~~~

Verify the JDK path and tool versions:

~~~bash
printf '%s\n' "$JAVA_HOME"
java --version
javac --version
command -v java
command -v javac
~~~

If **java_home -v 27** does not return a path, confirm that JDK 27 is installed and recognized by macOS.

## 5. Configuring on Linux

On Linux, set **JAVA_HOME** to the actual JDK directory. The example below assumes the JDK is located in **/usr/lib/jvm/jdk-27**; replace this with the actual directory name on your machine:

~~~bash
export JAVA_HOME="/usr/lib/jvm/jdk-27"
export PATH="$JAVA_HOME/bin:$PATH"
~~~

To retain the configuration after logging out or opening a new terminal, add these two lines to your shell startup file:

- Interactive Bash typically reads **~/.bashrc**.
- Interactive Zsh typically reads **~/.zshrc**.
- For login shells, you may need the corresponding login startup file, depending on system configuration.

Reload the configuration file or open a new terminal. For example, with Bash:

~~~bash
source ~/.bashrc
~~~

Then verify:

~~~bash
printf '%s\n' "$JAVA_HOME"
command -v java
command -v javac
java --version
javac --version
~~~

The path printed by **command -v** shows where the terminal resolves the command from. If multiple JDKs exist, make sure **$JAVA_HOME/bin** comes before older Java directories in PATH.

## 6. Verifying Java and the Compiler

After configuring, check the environment variables, command locations, and tool versions.

### Checking Versions

Run both commands:

~~~bash
java --version
javac --version
~~~

The output must show major version **27** for both runtime and compiler. The detailed display string may vary by JDK vendor and update release.

On Windows PowerShell, you can also check:

~~~powershell
$env:JAVA_HOME
Get-Command java, javac | Select-Object Name, Source
where.exe java
where.exe javac
~~~

On macOS and Linux, use:

~~~bash
printf '%s\n' "$JAVA_HOME"
command -v java
command -v javac
type -a java
type -a javac
~~~

**command -v** shows the first command selected. **type -a** lists all locations the shell can find, which is useful when the machine has multiple Java versions.

### Compiling and Running a Test Program

Create a file **Java27Check.java** with the following content:

~~~java
public class Java27Check {
    public static void main(String[] args) {
        System.out.println(
            "Java feature version: " + Runtime.version().feature()
        );
    }
}
~~~

In the directory containing the file, run:

~~~bash
javac Java27Check.java
java Java27Check
~~~

If configured properly with JDK 27, the program compiles successfully and prints:

~~~text
Java feature version: 27
~~~

This test confirms that the terminal can invoke the compiler and the runtime can execute the compiled program. If you want to verify the exact path being used, compare the output of **command -v** or **where.exe** against the JDK directory set in **JAVA_HOME**.

## 7. Common Configuration Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| **java** is not recognized | PATH does not contain the JDK's **bin** directory, or the terminal has not picked up the new configuration | Check PATH, add the JDK 27 entry, and open a new terminal |
| **javac** is not recognized but **java** runs | PATH points to a runtime without a compiler or points to the wrong folder | Install JDK 27 and put the proper **JAVA_HOME/bin** in PATH |
| **JAVA_HOME** ends with **/bin** or **\bin** | Variable was set to the tools folder instead of the JDK root folder | Remove the **bin** part from the **JAVA_HOME** value |
| **java --version** shows an older version | An older Java directory precedes JDK 27 in PATH | Check PATH order and move JDK 27 ahead |
| **java** and **javac** show two different versions | The two commands resolve from different installation directories | Check the locations of both commands and adjust PATH |
| Terminal recognizes JDK 27, but the IDE or build tool uses a different version | The IDE or build tool has its own JDK setting | Select JDK 27 in the SDK/JDK or JVM configuration of that tool |

Key points to keep in mind when troubleshooting:

- **JAVA_HOME** and PATH have related but distinct roles. Setting **JAVA_HOME** alone does not guarantee **java** and **javac** will be found; the **bin** folder still needs to be in PATH.
- **JAVA_HOME** must point to the JDK root directory, not to the **bin** directory, an executable file, or a runtime-only directory.
- The order of entries in PATH determines which program is invoked when multiple Java installations coexist.
- Terminals opened before changing environment variables may still hold old values. Open a new terminal session to test persistent configurations.
- IDEs, Maven, Gradle, and build tools may have their own JDK selection. When the terminal result is correct but a project still uses another version, check the JDK configuration of that specific tool.

## 8. Quick Verification Checklist

When setting up a new development machine, you can proceed step by step:

1. Install a JDK 27 matching your operating system and machine architecture.
2. Locate the JDK 27 root directory.
3. Set **JAVA_HOME** to that root directory.
4. Prepend **JAVA_HOME/bin** to PATH (on Windows, use **%JAVA_HOME%\bin**).
5. Open a new terminal.
6. Run **java --version** and **javac --version**; confirm both show major version 27.
7. Check command locations if multiple JDKs are present.
8. Compile and run a test program to confirm the full workflow.

Once both **java** and **javac** resolve from JDK 27, the commands report version 27, and the test program runs successfully, your command-line environment is ready for Java 27 development.
