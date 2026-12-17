# JAVA_HOME, PATH, JDK_JAVA_OPTIONS, and JAVA_TOOL_OPTIONS

A JVM is typically launched from a terminal, IDE, deployment script, service manager, or build tool. Before the application runs, the operating system has already decided which executable is invoked and which environment variables the new process receives. Next, the Java launcher and JVM read additional startup options to determine the Java version, classpath/module path, heap, system properties, agents, and other runtime settings.

Four names commonly appear in this process: **JAVA_HOME**, **PATH**, **JDK_JAVA_OPTIONS**, and **JAVA_TOOL_OPTIONS**. They serve different roles:

- **JAVA_HOME** typically points to the JDK installation directory that tools or scripts need to use.
- **PATH** determines where the operating system looks for executables such as java and javac.
- **JDK_JAVA_OPTIONS** appends options for the Java launcher.
- **JAVA_TOOL_OPTIONS** appends options at JVM creation time, via the VM initialization mechanism.

Understanding the exact scope of each variable helps prevent running the wrong JDK, ineffective heap settings, applications behaving differently between terminal and IDE, or an option accidentally affecting multiple Java processes.

This lesson belongs to the **Startup and Configuration** section of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management, while practicing reading GC logs, thread dumps, heap dumps, and Java Flight Recorder data to explain failures and tune runtime performance.

After this lesson, you will be able to:

- Explain the roles and scopes of JAVA_HOME, PATH, JDK_JAVA_OPTIONS, and JAVA_TOOL_OPTIONS.
- Configure a specific JDK in Windows PowerShell, Command Prompt, and Unix-like shells.
- Identify the actual Java executable selected by the operating system.
- Distinguish options handled by the Java launcher from options received by the JVM at initialization.
- Inspect the version, system properties, and flags of a running Java process.
- Diagnose issues caused by multiple JDKs, inherited environment variables, IDEs, or build daemons using different configurations.

## 1. The Startup Process and the Role of the Environment

A Java process typically goes through the following conceptual sequence:

~~~text
Terminal / IDE / Service / Build tool
              |
              | reads environment and tool-specific config
              v
        PATH locates executable
              |
              v
          java launcher
              |
              | JDK_JAVA_OPTIONS
              | command-line arguments
              v
       Create and initialize JVM
              ^
              | JAVA_TOOL_OPTIONS
              |
              v
     JVM receives VM options and agents
              |
              v
      Load classes and run application
~~~

This is a conceptual diagram. Some tools may locate a JDK via their own configuration, invoke an executable path directly, create a JVM via JNI, or reuse an existing daemon. Therefore, looking only at terminal environment variables is not enough to assert that every Java process on the machine uses the same configuration.

### Environment Variables Belong to a Process

The operating system maintains a set of environment variables for each process. When a process spawns a child process, the child typically receives a copy of the environment at creation time, which may have been modified by the parent process.

This leads to three practical consequences:

1. Changing a variable in one terminal usually affects only that terminal and child processes launched from it.
2. An already-running IDE or service does not automatically pick up new environment variables just because you changed OS settings.
3. An existing build daemon or server application can continue using the environment and JVM options from its previous launch.

When changing JAVA_HOME or PATH, open a new terminal or restart the process that needs the updated configuration. For daemons, you may need to stop the daemon before re-running the task.

## 2. JAVA_HOME: Specifying the JDK Directory

### What Is JAVA_HOME?

JAVA_HOME is a conventional environment variable name used by many Java tools to locate the Java installation directory. It typically points to the root directory of the JDK, which contains the bin directory holding executables such as java and javac.

Example JDK structure:

~~~text
C:\Program Files\Java\jdk-21
|
+-- bin
|   +-- java.exe
|   +-- javac.exe
|   +-- jcmd.exe
|   +-- jfr.exe
|
+-- conf
+-- include
+-- jmods
+-- legal
+-- lib
+-- release
~~~

On Linux, a path might look like:

~~~text
/usr/lib/jvm/temurin-21-jdk
|
+-- bin/java
+-- bin/javac
+-- conf
+-- include
+-- jmods
+-- lib
+-- release
~~~

Typically, point JAVA_HOME to the JDK root directory:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21
~~~

Do not point JAVA_HOME to the bin directory if tools expect the root path. For example, the following configuration is usually wrong:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21\bin
~~~

Some scripts may have their own conventions, but for most Java tools, JAVA_HOME must point to the root of the JDK.

### JAVA_HOME Does Not Automatically Determine the `java` Command

JAVA_HOME and PATH are related but not synonymous.

- JAVA_HOME provides a path that tools can read directly.
- PATH is the list of directories the OS searches when a user invokes a command like java without specifying a full path.

If JAVA_HOME points to JDK 21 while PATH still prioritizes JDK 17, the java command may run JDK 17. A build tool might read JAVA_HOME and run JDK 21, while the terminal invokes JDK 17.

To avoid inconsistent states, commonly prepend the JAVA_HOME/bin directory to PATH within the desired configuration scope.

### JAVA_HOME Differs from java.home

In Java, the system property **java.home** indicates the runtime home location that the JVM is currently using. It is a property of the running Java process.

JAVA_HOME is an external environment variable read by tools or scripts by convention. The two values may match, but they should not be treated as the same concept. JDK packaging, symbolic links, vendor, and Java version can cause the reported runtime path to differ from the path set in JAVA_HOME.

You can inspect java.home alongside runtime properties via:

~~~bash
java -XshowSettings:properties -version
~~~

In the output, pay attention to properties such as:

- java.version
- java.vendor
- java.home
- os.name
- os.arch

## 3. PATH: How the Operating System Locates Executables

When running the command:

~~~bash
java -version
~~~

the shell asks the OS to locate an executable named java in the configured locations. The search order depends on the OS and shell. If multiple directories contain java, the executable at the earliest prioritized location is executed.

For example, PATH might contain:

~~~text
C:\Program Files\Java\jdk-17\bin
C:\Program Files\Java\jdk-21\bin
C:\Windows\System32
~~~

If JDK 17 precedes JDK 21, the java command may invoke JDK 17 even if JAVA_HOME points to JDK 21.

### PATH on Windows

Windows uses a semicolon to separate directories in PATH.

~~~text
C:\Program Files\Java\jdk-21\bin;C:\Windows\System32;...
~~~

You can check which command will be invoked in PowerShell:

~~~powershell
Get-Command java -All
where.exe java
java -version
javac -version
~~~

- **Get-Command java -All** displays all commands with that name found by PowerShell.
- **where.exe java** lists java executables found along PATH.
- **java -version** displays the runtime version launched by the current java command.
- **javac -version** checks the compiler found via PATH.

To test the executable inside JAVA_HOME directly:

~~~powershell
& "$env:JAVA_HOME\bin\java.exe" -version
& "$env:JAVA_HOME\bin\javac.exe" -version
~~~

If calling directly from JAVA_HOME shows JDK 21 while **java -version** shows JDK 17, the issue lies in PATH ordering or the shell's command resolution mechanism.

### PATH on Linux and macOS

Unix-like systems typically use a colon to separate directories in PATH.

~~~bash
export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
export PATH="$JAVA_HOME/bin:$PATH"

command -v java
type -a java
java -version
javac -version
~~~

**command -v java** shows the path to which the shell resolves the java command. **type -a java** can list multiple results, including aliases or functions depending on the shell.

On macOS, JDK selection can depend on the installation method and Java management tools. If a machine has multiple JDKs, inspect the path chosen by the shell and the actual version rather than assuming JAVA_HOME has taken effect.

## 4. Configuring JAVA_HOME and PATH by Scope

### Temporary Configuration in PowerShell

The following commands change only the environment of the current PowerShell window and processes launched from it:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

Get-Command java -All
java -version
javac -version
~~~

Use this approach to test a JDK before making permanent changes. If you close the terminal, changes scoped to that session are lost.

### Temporary Configuration in Command Prompt

~~~bat
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
set "PATH=%JAVA_HOME%\bin;%PATH%"

where java
java -version
javac -version
~~~

The **set "NAME=value"** syntax helps avoid introducing trailing spaces into the variable value.

### Temporary Configuration in Unix-like Shells

~~~bash
export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
export PATH="$JAVA_HOME/bin:$PATH"

command -v java
java -version
javac -version
~~~

Double quotes around the PATH expression keep paths with spaces as valid values. The PATH directory separator remains a colon on Unix-like systems.

### Persistent Configuration

You can configure JAVA_HOME and PATH at the user or system level through the OS environment settings, or via shell configuration files such as **.bashrc** or **.zshrc** depending on the environment.

When configuring persistently:

- Point JAVA_HOME to the JDK root directory.
- Place JAVA_HOME/bin in the appropriate position in PATH.
- Avoid leaving multiple older JDK paths ahead of the desired JDK.
- Open a new terminal to verify the reloaded environment.
- Restart IDEs, services, or build daemons if they need to pick up the new values.

On Windows, editing PATH persistently must preserve existing entries. Avoid replacing all of PATH with a single Java path, because system tools and other applications also rely on the existing PATH entries.

## 5. JDK_JAVA_OPTIONS: Appending Options for the Java Launcher

### How It Works

JDK_JAVA_OPTIONS is inspected by the Java launcher when launching the java command. The contents of the variable are prepended before arguments passed directly to the launcher.

This variable is supported from JDK 9 onward. Older Java launchers such as Java 8 do not have this same mechanism.

You can use the variable to pass options normally placed on the command line, such as:

- **-Xms** and **-Xmx** to configure initial and maximum heap.
- **-Dname=value** to create a system property.
- **--add-opens** to adjust reflective access permissions when needed.
- Certain other options supported by the Java launcher.

Example in PowerShell:

~~~powershell
$env:JDK_JAVA_OPTIONS = '-Xms256m -Xmx1g -Dapp.env=development'
java -version
java -jar application.jar
~~~

Example in a Unix-like shell:

~~~bash
export JDK_JAVA_OPTIONS='-Xms256m -Xmx1g -Dapp.env=development'
java -version
java -jar application.jar
~~~

When the variable is recognized, the Java launcher typically prints a notice stating it picked up JDK_JAVA_OPTIONS. Therefore, this message may appear before application output.

### Scope of Impact

JDK_JAVA_OPTIONS is processed at the Java launcher layer. It is suitable when you want to append options for runs going through the java launcher whose process environment contains this variable.

Examples:

~~~bash
java -jar application.jar
~~~

~~~bash
java -cp "app.jar:lib/*" com.example.Main
~~~

Both commands invoke the Java launcher, so the variable can be applied when the launcher reads the environment.

However, do not conclude that every JVM on the machine receives JDK_JAVA_OPTIONS. A native application embedding a JVM, a service using its own VM creation mechanism, or a process not inheriting environment variables may not be affected this way. Build tools may also have their own JVM configurations or run a daemon spawned from a different environment.

### When Should You Use It?

JDK_JAVA_OPTIONS is useful when:

- Testing a set of JVM options in a terminal without editing application launch scripts.
- Wanting to add system properties for java invocations within a terminal session.
- Wanting to configure heap or module access for several launches sharing the same environment.

Avoid setting overly broad options if the same terminal also launches multiple Java applications with different requirements. For instance, **-Xmx1g** might be inappropriate for a small utility or a service with a different memory limit.

## 6. JAVA_TOOL_OPTIONS: Appending Options When the JVM Is Created

### How It Works

JAVA_TOOL_OPTIONS is inspected by the JVM during VM initialization via the JNI invocation interface. Because it is read at the JVM creation layer, this variable can be useful when the launch command line cannot be easily modified, or when a process creates a JVM through JNI.

Examples:

~~~powershell
$env:JAVA_TOOL_OPTIONS = '-Xmx1g -Dapp.trace.enabled=true'
java -version
java -jar application.jar
~~~

~~~bash
export JAVA_TOOL_OPTIONS='-Xmx1g -Dapp.trace.enabled=true'
java -version
java -jar application.jar
~~~

When the JVM picks up this variable, a message **Picked up JAVA_TOOL_OPTIONS** typically appears in output. This is a useful indicator when checking whether a process read the variable.

### Scope of Impact

Because it is read when the JVM is created, JAVA_TOOL_OPTIONS can affect more ways of initializing a JVM than a variable handled only by the Java launcher. For example, it can affect a JVM spawned indirectly by a Java tool or an embedded JVM, provided the VM-creating process receives the environment variable and the implementation permits those options.

Values supplied must be valid JVM options. JAVA_TOOL_OPTIONS does not replace Java launcher arguments used to select the main class, classpath, or JAR file. Decisions belonging to the launcher layer must still be configured in the proper place.

### When Should You Use It?

JAVA_TOOL_OPTIONS can be useful when:

- Needing to apply VM options to an indirectly initialized JVM.
- Wanting to enable an agent or diagnostic option for a process in a controlled environment.
- Unable to easily modify the JVM creation command line, while able to control the process's environment.

Exercise caution when setting this variable at the user or system scope. An IDE, build tool, desktop application, and service can all inherit this variable, causing multiple JVMs to pick up an unintended configuration.

## 7. Comparing the Four Environment Variables

| Variable | Primary Role | Component That Reads It | Scope to Remember |
|---|---|---|---|
| JAVA_HOME | Indicates JDK installation path by convention | Build tools, scripts, IDEs, or service managers | Does not determine which executable the java command on PATH runs |
| PATH | Locates executables by command name | Operating system and shell | Path ordering can cause the wrong JDK to be selected |
| JDK_JAVA_OPTIONS | Prepends options to Java launcher arguments | Java launcher, JDK 9+ | Applies to runs going through the launcher that inherit the environment variable |
| JAVA_TOOL_OPTIONS | Adds VM options at JVM creation | JVM initialization mechanism via JNI | Can affect indirectly created or embedded JVMs more broadly |

A common point of confusion is setting JAVA_HOME to JDK 21 while PATH still prioritizes JDK 17. In that case, a tool reading JAVA_HOME may choose JDK 21 while running java in a terminal invokes JDK 17.

Another example is setting JDK_JAVA_OPTIONS in a terminal while an already-running IDE does not pick up the new variable. Opening a terminal inside the IDE also does not guarantee an identical environment to an external terminal if the IDE has its own settings.

## 8. Order and Interaction Across Option Sources

When a JVM starts, configuration can come from multiple places:

- Process environment variables.
- Command-line arguments to the Java launcher.
- Launch scripts or service configuration.
- IDE or build tool JVM configuration.
- Options supplied by a tool creating a JVM via JNI.

JDK_JAVA_OPTIONS is inserted by the Java launcher before command-line arguments. JAVA_TOOL_OPTIONS is processed at the JVM initialization stage. They are not two aliases for the same mechanism.

Avoid setting the same option with conflicting values in multiple places. For instance, if one place sets **-Xmx1g** and another sets **-Xmx4g**, guessing the final value from variable names easily causes confusion when tools also inject their own options. Inspect the actual command and the flags the JVM is using.

### JAVA_OPTS Is Not a Standard JVM Variable

Many scripts and tools use the name JAVA_OPTS to group Java options. However, this is typically a convention defined by the script or tool, not a standard environment variable automatically read by every Java launcher or JVM.

For example, a script might call:

~~~bash
java $JAVA_OPTS -jar application.jar
~~~

In that case, JAVA_OPTS works because the script itself injects its contents into the command line. Another tool may ignore this variable completely.

Similarly, build tools such as Maven and Gradle may provide their own variables or configuration files to set JVM options for the build process or daemon. Check the configuration mechanism of the tool you are using rather than assuming every variable containing JAVA in its name is recognized by the JVM.

## 9. Scenario-Based Configuration Examples

### Scenario A: Running an Application with a Specific JDK

PowerShell:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
java -jar application.jar
~~~

Unix-like shell:

~~~bash
export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
java -jar application.jar
~~~

The goal is to make both JAVA_HOME and the executable found via PATH point to the desired JDK.

### Scenario B: Adding Heap and System Properties for java Commands in a Terminal Session

PowerShell:

~~~powershell
$env:JDK_JAVA_OPTIONS = '-Xms512m -Xmx2g -Dapp.env=staging'
java -jar application.jar
~~~

Unix-like shell:

~~~bash
export JDK_JAVA_OPTIONS='-Xms512m -Xmx2g -Dapp.env=staging'
java -jar application.jar
~~~

The goal is to add launcher-layer options for subsequent java invocations in this environment.

### Scenario C: Testing VM Options for an Indirectly Created JVM

~~~bash
export JAVA_TOOL_OPTIONS='-Ddiagnostic.mode=true'
./run-build-or-service.sh
~~~

If the process inside the script creates a JVM and inherits environment variables, the JVM can receive this system property. Check for the **Picked up JAVA_TOOL_OPTIONS** message and verify the property inside the target process.

Do not set diagnostic variables system-wide if you only need to test a single application. Once finished, remove the variable from the terminal session or environment configuration used.

## 10. Verifying the Effective Java Configuration

Do not inspect only variable values. Verify the executable, version, and state of the running JVM.

### Step 1: Check Environment Variable Values

PowerShell:

~~~powershell
$env:JAVA_HOME
$env:Path
$env:JDK_JAVA_OPTIONS
$env:JAVA_TOOL_OPTIONS
~~~

Unix-like shell:

~~~bash
printf '%s\n' "$JAVA_HOME"
printf '%s\n' "$PATH"
printf '%s\n' "$JDK_JAVA_OPTIONS"
printf '%s\n' "$JAVA_TOOL_OPTIONS"
~~~

These commands show the current shell's environment. They do not prove that another IDE or service receives the same values.

### Step 2: Identify the Executable

Windows:

~~~powershell
Get-Command java -All
where.exe java
Get-Command javac -All
where.exe javac
~~~

Linux or macOS:

~~~bash
command -v java
type -a java
command -v javac
type -a javac
~~~

If multiple results appear, check their priority order and actual paths.

### Step 3: Check Runtime and Compiler Versions

~~~bash
java -version
javac -version
~~~

If the runtime and compiler have different versions, check PATH and build-tool-specific settings. An application might run under the runtime yet fail to build if the compiler is picked up from a different JDK.

### Step 4: Inspect System Properties and Runtime Flags

~~~bash
java -XshowSettings:properties -version
java -XX:+PrintFlagsFinal -version
~~~

The first command displays system properties and runtime details. On HotSpot, the second prints the final VM flags reported by the JVM for that launch. This is useful for confirming values such as heap size and VM settings.

### Step 5: Inspect a Running JVM

If you have process access permissions and a JDK with the corresponding diagnostic tool:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
~~~

- **VM.command_line** displays the launch command line information recorded by the JVM.
- **VM.flags** displays the active VM flags.
- **VM.system_properties** displays the process's system properties.

These commands are not tools for listing all OS environment variables. To verify JAVA_HOME or process environment variables, use an OS tool appropriate for your access permissions.

Combining jcmd with GC logs, thread dumps, heap dumps, or JFR places startup flags in real runtime context. For example, when investigating unexpected heap behavior, confirm effective **-Xms** and **-Xmx** values before changing GC strategy or analyzing allocations.

## 11. Common Errors and Diagnosis

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| JAVA_HOME is right but java runs wrong version | PATH prioritizes another JDK | Use where.exe java or type -a java; put the right bin earlier in PATH |
| Tool reports JDK not found | JAVA_HOME points to wrong folder or points to bin | Verify root folder contains bin/java and bin/javac |
| java works but javac is missing | PATH points to a runtime or installation without a compiler | Check full JDK and where.exe javac or command -v javac |
| Terminal uses new JDK but IDE uses old JDK | IDE has its own JDK setting or started before environment changed | Check Project SDK, Gradle/Maven JVM settings, and restart IDE if needed |
| Changed JAVA_HOME but service did not change | Service manager keeps its own environment or service was not restarted | Check service configuration and restart process per operational procedure |
| JDK_JAVA_OPTIONS has no effect | Java launcher is too old, process does not inherit variable, or launch does not go through that launcher | Verify executable version, process environment, and launcher message |
| JAVA_TOOL_OPTIONS affects unintended tools | Variable is inherited by multiple JVM-spawning processes | Scope variable to one session or service; unset after diagnosis |
| JVM reports invalid option | Option unsupported by version/implementation or placed at wrong layer | Check docs for running JDK and remove incompatible option |
| Actual heap differs from expectation | Multiple sources supply -Xms or -Xmx | Use jcmd <pid> VM.flags and inspect actual launch configuration |
| Build still uses old JDK after changing variables | Old build daemon is still alive or tool picks its own JVM | Stop daemon per tool's command, check configured build JVM, then re-run |

### Error: JAVA_HOME Pointing to bin

Suppose the configuration is:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21\bin
~~~

A tool may append bin/java to this value and look up the wrong path:

~~~text
C:\Program Files\Java\jdk-21\bin\bin\java
~~~

Fix JAVA_HOME to point to the root directory:

~~~text
JAVA_HOME=C:\Program Files\Java\jdk-21
~~~

Then verify:

~~~powershell
Test-Path "$env:JAVA_HOME\bin\java.exe"
Test-Path "$env:JAVA_HOME\bin\javac.exe"
~~~

### Error: PATH Containing Multiple JDKs

If where.exe java returns multiple paths, Windows may be prioritizing the first executable. On Linux or macOS, type -a java may reveal multiple executables or an alias.

You do not need to uninstall all other JDKs to resolve this. Identify the desired JDK, adjust PATH order within the appropriate scope, and verify again with java -version.

### Error: Environment Variables in IDEs or Build Daemons

An IDE often lets you configure separate JDKs for the project, integrated terminal, and build tool. Therefore, a situation like this can occur:

- External terminal runs JDK 21.
- Project SDK is set to JDK 17.
- Gradle daemon still uses the JDK selected on an earlier run.

When investigating, record the IDE runtime, project compiler, and build daemon JVM separately. Do not infer that all three use the same JDK from a single java -version command.

## 12. Scope, Security, and Operations

### Avoid Setting Options Too Broadly

JAVA_TOOL_OPTIONS and JDK_JAVA_OPTIONS can affect many applications if set broadly and inherited by those processes.

A heap option suitable for one service may be unsuitable for a build tool. A profiling agent can alter behavior or add overhead across multiple JVMs. Therefore, prefer setting options in scripts, service configurations, IDE configurations, or a clearly scoped terminal session.

### Do Not Put Secrets in Option Variables

Do not put passwords, tokens, or credentials in system properties or startup option strings. Configuration values can appear in logs, process listings, diagnostic reports, or administrative tools. Use a secret management mechanism appropriate for your deployment environment.

### Choose Consistent JDKs Across the Deployment Environment

An application may be built with one JDK and run on another runtime. Clearly identify:

- The JDK used to compile.
- The JDK used to run the application.
- The JDK used by build tools or daemons.
- The JDK used by service managers or container runtimes.

Version differences can change available APIs, bytecode target, launcher behavior, VM options, or agent compatibility.

## 13. Self-Check Exercises

### Exercise 1: JAVA_HOME and PATH Differ

A machine has JDK 17 and JDK 21. JAVA_HOME points to JDK 21, yet java -version displays Java 17.

**Question:** Why can this happen? Which commands would you use to identify the invoked executable and fix the PATH order?

**Hint:** Check where.exe java on Windows or type -a java on Linux/macOS.

### Exercise 2: Choosing the Variable for Each Goal

You want to add **-Dapp.env=staging** for java invocations in a terminal. Another application creates a JVM via JNI and you do not directly control the VM creation command line.

**Question:** Which case fits JDK_JAVA_OPTIONS and which can use JAVA_TOOL_OPTIONS? Explain the scope of each variable.

### Exercise 3: Why Does the IDE Still Use the Old JDK?

You changed JAVA_HOME and opened a new terminal. The terminal outside the IDE runs JDK 21, yet builds inside the IDE still run JDK 17.

**Question:** List the configurations to check and explain why a running daemon can continue using the old environment.

### Exercise 4: Checking Heap Size

An application is expected to run with **-Xmx2g**, but the process heap chart does not look as expected.

**Question:** Which tools would you use to inspect environment variables, command line, VM flags, and system properties? Why shouldn't you inspect only the value of JAVA_TOOL_OPTIONS?

### Exercise 5: Global Variable Causing Unintended Impact

A build machine sets JAVA_TOOL_OPTIONS system-wide to enable a profiling agent. Afterward, the IDE and another Java service also pick up this agent.

**Question:** Why are these processes affected as well? Propose a way to limit the configuration strictly to the target process needing profiling.

## 14. Key Takeaways When Configuring the Java Environment

When an application launches with the wrong JDK or receives the wrong JVM options, trace the process from the outside in:

1. Identify whether the launching process is a terminal, IDE, service manager, or build tool.
2. Check the environment that the launching process itself received.
3. Check PATH to see which executable is invoked.
4. Check JAVA_HOME to see which tools might be picking up a JDK from it.
5. Determine whether JDK_JAVA_OPTIONS and JAVA_TOOL_OPTIONS are inherited and read.
6. Verify the version, system properties, and VM flags of the actual JVM.
7. Check old daemons or services if new configurations have not taken effect.

JAVA_HOME helps tools locate the JDK, PATH helps the OS locate executables, JDK_JAVA_OPTIONS appends options at the Java launcher layer, and JAVA_TOOL_OPTIONS appends options when the JVM is created. Identifying the exact component that reads each variable is the first step toward consistent runtime configuration and accurate troubleshooting of Java startup discrepancies.
