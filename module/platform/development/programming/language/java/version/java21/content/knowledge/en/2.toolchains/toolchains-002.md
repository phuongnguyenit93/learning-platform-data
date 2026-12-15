# Checking `java`, `javac`, `JAVA_HOME`, and the Active JVM Version

## Objective

When working with Java 21, you need to identify clearly which `java` and `javac` executables the machine is invoking, which JDK those two commands belong to, where `JAVA_HOME` points, and which version the JVM is actually running. These checks help catch configuration issues early—such as having multiple JDKs installed while `PATH` picks the wrong one, `JAVA_HOME` pointing to the wrong directory, or a program running on a different JVM than the JDK used to compile it.

This article focuses on how to perform these checks on current operating systems. The examples use Java 21; the version-check commands also apply to other modern JDK releases.

## 1. Distinguishing `java`, `javac`, JDK, and JVM

- **JDK (Java Development Kit)** is the development kit. JDK 21 includes the `javac` compiler, the `java` launcher, and other development tools.
- **`javac`** compiles `.java` source code into bytecode, typically stored in `.class` files.
- **`java`** launches an application and creates a JVM to execute bytecode.
- **JVM (Java Virtual Machine)** is the bytecode execution environment. The running JVM version is determined by the actual runtime that launched the process.
- **`JAVA_HOME`** is an environment variable commonly used by development and build tools to locate the JDK. Typically, this variable points to the JDK root directory, not the `bin` directory and not the path to the `java` executable.
- **`PATH`** is the list of directories the operating system searches when the user runs a command. The invoked `java` or `javac` command is usually the first matching executable found according to the order in `PATH`.

A machine can have multiple JDKs installed at the same time. Therefore, having `JAVA_HOME` point to JDK 21 does not automatically guarantee that the `java` and `javac` commands being executed also belong to JDK 21. You must check both the environment variable and the actual path resolved by the shell.

## 2. Checking `java` and `javac` Versions

Open a new terminal after configuring the environment, then run:

```bash
java --version
javac --version
```

With JDK 21, the output typically looks similar to:

```text
openjdk 21.0.x 20xx-xx-xx
OpenJDK Runtime Environment ...
OpenJDK 64-Bit Server VM ...

javac 21.0.x
```

Specific details such as update number, release date, vendor name, and VM details may vary across JDK distributions. What needs to be confirmed is that the major version shown is `21` when the project requires Java 21.

`java --version` shows the version of the launcher/runtime invoked through the `java` command. `javac --version` shows the version of the compiler invoked through the `javac` command. Both outputs should belong to the same JDK line required by the project. If one command reports version 21 while the other reports a different version, check `PATH` and `JAVA_HOME` in the following steps.

> Note: `java` and `javac` are two independent commands. Checking only one command is not enough to conclude that the entire toolchain uses the correct JDK.

## 3. Identifying the Executable Selected by the Shell

When multiple JDKs are installed, you need to know the exact path the operating system selects for each command.

### Windows PowerShell

```powershell
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac
```

`Get-Command -All` displays the commands PowerShell can resolve, while `where.exe` searches for executables along `PATH`. Look at the first result used and verify whether that path resides in the intended JDK directory. If multiple results appear, other JDKs are present at later positions in `PATH`.

### Linux

```bash
command -v java
command -v javac
```

On systems with the `readlink` utility, you can also inspect the target path of symbolic links:

```bash
readlink -f "$(command -v java)"
readlink -f "$(command -v javac)"
```

`command -v` tells you where the shell will invoke the command from. `readlink -f` follows symbolic links, which is often useful when Java installations are managed through a package manager or version manager.

### macOS

```bash
command -v java
command -v javac
/usr/libexec/java_home -V
```

The `java_home -V` command lists the JDKs recognized by macOS. You can use this output to cross-check the desired JDK against the path your shell is using. `command -v` is still necessary to see where the current shell resolves the commands from.

## 4. Checking the `JAVA_HOME` Variable

`JAVA_HOME` generally needs to point to the root directory of a JDK installation. For example, an installation layout may look like this:

```text
/opt/jdk-21/
├── bin/
│   ├── java
│   └── javac
└── ...
```

In this example, the correct value is `/opt/jdk-21`, not `/opt/jdk-21/bin` and not `/opt/jdk-21/bin/java`.

### Windows PowerShell

```powershell
$env:JAVA_HOME
Test-Path "$env:JAVA_HOME\bin\java.exe"
Test-Path "$env:JAVA_HOME\bin\javac.exe"
```

Both `Test-Path` commands should return `True` if `JAVA_HOME` points to a JDK containing the corresponding executables. If the variable is not set, the check expression will not find a valid path.

### Linux and macOS

```bash
printf '%s\n' "$JAVA_HOME"
test -x "$JAVA_HOME/bin/java" && echo "java: OK" || echo "java: NOT FOUND"
test -x "$JAVA_HOME/bin/javac" && echo "javac: OK" || echo "javac: NOT FOUND"
```

If `JAVA_HOME` is unset or points to the wrong location, the checks will report `NOT FOUND`. Fix the configuration where environment variables are managed, then open a new terminal or reload your shell configuration to re-check.

### Comparing `JAVA_HOME` with `PATH`

You can invoke the executables inside `JAVA_HOME` directly to check the version of the exact JDK referenced by that variable:

PowerShell:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\javac.exe" --version
```

Linux or macOS:

```bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/javac" --version
```

Compare these results with `java --version` and `javac --version`. If the outputs differ, `PATH` is resolving to a different installation than the one specified by `JAVA_HOME`.

Not every Java application requires `JAVA_HOME` to run `java` from `PATH`. However, many IDEs, build tools, and scripts use this variable to locate the JDK, so configuring it properly ensures that tools use the expected toolset consistently.

## 5. Verifying the Actual Executing JVM

The version of the `java` command indicates the runtime that will be launched when invoking it. To inspect the runtime and JVM details of the spawned process, use:

```bash
java -XshowSettings:properties -version
```

In the system properties section, pay attention to these keys:

| Property | Meaning |
|---|---|
| `java.version` | Java version of the running runtime, e.g., `21.0.x` |
| `java.vendor` | Vendor of the runtime build |
| `java.home` | Runtime directory used by the process |
| `os.arch` | Operating system architecture reported by the runtime |

This command prints version details and properties of the newly launched runtime. `java.home` describes the process's runtime location; do not assume this value must match the `JAVA_HOME` string verbatim, because JDK/runtime packaging layouts can make the two paths differ.

To verify from inside a Java application, create a `RuntimeInfo.java` file:

```java
public class RuntimeInfo {
    public static void main(String[] args) {
        System.out.println("Java version: "
                + System.getProperty("java.version"));
        System.out.println("Java vendor: "
                + System.getProperty("java.vendor"));
        System.out.println("Java home: "
                + System.getProperty("java.home"));
        System.out.println("JVM name: "
                + System.getProperty("java.vm.name"));
        System.out.println("JVM version: "
                + System.getProperty("java.vm.version"));
    }
}
```

Compile and run the program:

```bash
javac RuntimeInfo.java
java RuntimeInfo
```

The printed values come directly from the JVM process executing the program. This is a useful check when you need to confirm the runtime of a specific application, especially when the application is launched by an IDE, a script, or a build tool.

## 6. Quick End-to-End Toolchain Check with a Program

Run the following steps in the same terminal:

```bash
java --version
javac --version
java -XshowSettings:properties -version
javac RuntimeInfo.java
java RuntimeInfo
```

Then verify:

1. `java --version` reports a Java 21 runtime.
2. `javac --version` reports a Java 21 compiler.
3. The `java` and `javac` paths resolved by the shell belong to the expected JDK installation.
4. `JAVA_HOME` points to the JDK root directory and contains `bin/java` and `bin/javac`.
5. The `RuntimeInfo` program prints `java.version` with major version `21`.

If these steps are run in the same terminal and yield consistent results, the basic Java 21 configuration is ready for compiling and running programs with those commands.

## 7. Handling Common Configuration Scenarios

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| `java --version` does not run | JDK is not installed, or the `bin` directory is not in `PATH` | Confirm JDK installation; check `PATH` and open a new terminal after updating |
| `java` exists, but `javac` does not | The `java` command comes from a runtime without a compiler, or `PATH` does not point to an appropriate JDK | Check paths with `where.exe`, `Get-Command`, or `command -v`; configure `PATH` to the JDK's `bin` directory |
| `java` and `javac` report different versions | The two commands resolve from different installations | Check all discovered paths; adjust the order of `PATH` and `JAVA_HOME` |
| `JAVA_HOME` is set, but `bin/java` is not found | The variable points to `bin`, a parent directory, or a path that no longer exists | Reset the variable to the root directory of an installed JDK |
| A new terminal still uses the old version | `PATH` has an older path earlier in the list, or the shell/IDE retains an old environment | Check the order of `PATH`, reopen the terminal/IDE, and re-check command paths |
| Terminal uses Java 21, but IDE or application uses another version | The IDE, service, or build tool has its own JDK configuration | Check the JDK configured inside the IDE/tool itself and inspect `java.version` inside the application process |

When editing `PATH`, place the `bin` directory of the desired JDK at the appropriate position in the search list. When editing `JAVA_HOME`, use the JDK root directory. After changing environment variables at the OS or user-account level, restart the terminal and any applications that need to pick up the new configuration.

## Conclusion

To verify a Java 21 environment, check the `java` version, `javac` version, the executable paths chosen by the shell, and the `JAVA_HOME` value together. When you need to know the JVM of a specific program, read the `java.version`, `java.home`, and `java.vm.version` properties directly inside that process. These checks clearly show which toolset is compiling the source code and which runtime is executing the application.
