# JAVA_HOME, JRE_HOME, and the Java Path Actually Used

Apache Tomcat runs inside a Java Virtual Machine (JVM) process. Therefore, when installing or troubleshooting Tomcat, you must know precisely which Java installation launches the JVM. Two environment variables commonly govern this choice—`JAVA_HOME` and `JRE_HOME`—yet the value visible in a terminal may not match what a production Tomcat process actually uses.

`JAVA_HOME` typically points to the JDK installation directory; `JRE_HOME` points to the Java runtime environment if a separate runtime is used. With standard Tomcat startup scripts, `JAVA_HOME` takes precedence; if `JAVA_HOME` is unset, scripts may use `JRE_HOME`. If both are set, `JRE_HOME` is ignored. To determine which Java is truly running, inspect the startup configuration and the JVM process itself.

## 1. Distinguishing JDK, Java Runtime, and Tomcat Directories

### 1.1. JDK and JRE

The **JDK (Java Development Kit)** is the Java development toolkit. It includes the Java launcher along with tools like the `javac` compiler, `javadoc`, `jcmd`, `jstack`, and others depending on the distribution.

The **JRE (Java Runtime Environment)** is the environment needed to run Java applications: JVM, runtime libraries, and supporting components. In older Java versions, the JRE was commonly distributed as a separate package. From Java 9 onward, runtime packaging changed; modern JDK distributions generally no longer include a separate nested JRE subdirectory in the old style. You can run Tomcat using a JDK directly without installing a separate JRE.

Tomcat requires a Java runtime compatible with the Tomcat version in use. Using a JDK as the runtime is often more convenient for operations because diagnostic tools like `jcmd` and `jstack` are readily available. Check the Java requirements of your exact Tomcat branch and application before upgrading the JDK; do not infer compatibility merely because the `java` command launches.

### 1.2. Common Variables and Directories

| Name | Role | Example Value |
|---|---|---|
| `JAVA_HOME` | Root of the JDK installation directory; Tomcat scripts use Java from here when set | `/usr/lib/jvm/temurin-21-jdk` |
| `JRE_HOME` | Root of the Java runtime directory when `JAVA_HOME` is not used | `/opt/java/jre` |
| `CATALINA_HOME` | Tomcat installation directory holding binaries and shared libraries | `/opt/apache-tomcat` |
| `CATALINA_BASE` | Configuration and data directory for a specific Tomcat instance | `/srv/tomcat/orders` |
| `PATH` | List of directories the shell searches when invoking commands by name | `/usr/local/bin:/usr/bin` |

These variables serve different purposes. `JAVA_HOME` and `JRE_HOME` locate Java; `CATALINA_HOME` and `CATALINA_BASE` locate Tomcat. `PATH` determines which `java` command the shell finds when you type `java`, whereas standard Tomcat scripts invoke the executable from the resolved `JAVA_HOME` or `JRE_HOME`.

For example, a machine might have this layout:

```text
/usr/lib/jvm/temurin-21-jdk/       # JAVA_HOME
├── bin/java
├── bin/javac
├── bin/jcmd
└── lib/

/opt/apache-tomcat/                # CATALINA_HOME
├── bin/catalina.sh
├── bin/startup.sh
└── lib/

/srv/tomcat/orders/                # CATALINA_BASE
├── bin/setenv.sh
├── conf/server.xml
├── logs/
├── temp/
├── webapps/
└── work/
```

`JAVA_HOME` must point to the root directory of the JDK, not `bin`, not the `java` binary itself, and not the Tomcat directory. A valid example is `/usr/lib/jvm/temurin-21-jdk`; an invalid example is `/usr/lib/jvm/temurin-21-jdk/bin/java`.

## 2. How Does Tomcat Select Java?

When running `startup.sh` or `startup.bat`, the script delegates to `catalina.sh` or `catalina.bat`, which sets up the classpath and Java executable before launching Tomcat's Bootstrap class. With standard startup scripts, the selection logic works as follows:

```mermaid
flowchart TD
    A[Run startup.sh / startup.bat] --> B[Read environment and setenv]
    B --> C{Is JAVA_HOME set?}
    C -->|Yes| D[Select JAVA_HOME/bin/java]
    C -->|No| E{Is JRE_HOME set?}
    E -->|Yes| F[Select JRE_HOME/bin/java]
    E -->|No| G[Cannot determine Java]
    D --> H[Launch JVM and Tomcat Bootstrap]
    F --> H
```

- If `JAVA_HOME` is validly set, the script uses Java from `JAVA_HOME`. In that case, `JRE_HOME` does not affect the selected executable.
- If `JAVA_HOME` is unset but `JRE_HOME` is set, the script uses Java from `JRE_HOME`.
- If neither variable is valid, standard startup scripts have no basis to resolve the runtime and will fail with an error.
- The path must contain an executable binary: `bin/java` on Linux/macOS or `bin\java.exe` on Windows.

Therefore, when both variables hold values, do not conclude Tomcat picks JRE simply because `JRE_HOME` points to another directory. With standard scripts, `JAVA_HOME` takes higher priority. To avoid operator confusion, configure only the needed variable or clearly document which variable is authoritative.

### 2.1. Environment Variables Are Inherited at Startup

A process receives its environment only at creation time. If you open a terminal, set `JAVA_HOME`, and run `startup.sh`, the child process inherits that value. Changing `JAVA_HOME` in the terminal afterward does not switch a running JVM to the new Java; Tomcat must be restarted with the new configuration.

This also explains why two terminals can launch two Tomcat instances with two different JDKs. One shell might use Java 17 and another Java 21; each process keeps the runtime loaded at launch.

### 2.2. `setenv.sh` and `setenv.bat`

Tomcat supports setting startup variables in a custom script named `setenv.sh` on Linux/macOS or `setenv.bat` on Windows. This file is normally placed in `CATALINA_BASE/bin` for an individual instance, or in `CATALINA_HOME/bin` for shared installation defaults. When present in both locations, the instance-level configuration in `CATALINA_BASE` takes precedence according to Tomcat script rules.

Linux example in `CATALINA_BASE/bin/setenv.sh`:

```bash
#!/bin/sh

export JAVA_HOME=/usr/lib/jvm/temurin-21-jdk
unset JRE_HOME

export CATALINA_OPTS="-Xms1g -Xmx2g -XX:+UseG1GC"
```

Windows example in `CATALINA_BASE\bin\setenv.bat`:

```bat
@echo off
set "JAVA_HOME=C:\Program Files\Eclipse Adoptium\jdk-21"
set "JRE_HOME="
set "CATALINA_OPTS=-Xms1024m -Xmx2048m"
```

The paths above are examples; replace them with the Java directory installed on your host. In shell scripts, use `export NAME=value`; in batch files, use `set "NAME=value"`. Do not copy Linux `export` syntax into `.bat` files.

`JAVA_OPTS` and `CATALINA_OPTS` hold JVM options, not Java installation paths. `JAVA_OPTS` applies to Java invocations made by scripts, including some non-server commands; `CATALINA_OPTS` is reserved for the Tomcat process when running or debugging. Do not put `JAVA_HOME` inside `CATALINA_OPTS` and do not confuse these option variables with executable-selection variables.

## 3. Why `java -version` Does Not Prove Tomcat Uses That Java

The command:

```bash
java -version
```

only shows the version of the `java` executable found by the shell via `PATH` at that moment. Meanwhile, Tomcat may obtain Java from `JAVA_HOME`, `JRE_HOME`, `setenv`, a systemd configuration, or a Windows Service configuration. Consequently, the results can differ.

Example:

```text
$ which java
/usr/bin/java

$ readlink -f /usr/bin/java
/usr/lib/jvm/java-17-openjdk/bin/java

$ echo "$JAVA_HOME"
/usr/lib/jvm/temurin-21-jdk
```

In this case, the shell invokes Java 17 via `PATH`, whereas the standard Tomcat script sees `JAVA_HOME` and selects Java 21. Running `java -version` does not reveal Tomcat's final choice.

Furthermore, IDEs, Maven, Gradle, cron, systemd, and Windows Services can each have isolated environments. The Java an IDE uses to run an app or Gradle uses to build it is not automatically the Java used by production Tomcat.

## 4. Verifying Java on Linux

### 4.1. Check the Current Shell Environment

```bash
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
printf 'JRE_HOME=%s\n' "$JRE_HOME"
printf 'CATALINA_HOME=%s\n' "$CATALINA_HOME"
printf 'CATALINA_BASE=%s\n' "$CATALINA_BASE"

command -v java
readlink -f "$(command -v java)"

"$JAVA_HOME/bin/java" -version
```

These commands inspect the shell environment and the Java specified directly by `JAVA_HOME`. If `JAVA_HOME` is empty, do not run the last line verbatim; check `JRE_HOME` and use `"$JRE_HOME/bin/java" -version` if that is the intended runtime.

You can also view runtime properties:

```bash
"$JAVA_HOME/bin/java" -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.home|java.version|java.vendor|java.vm.name|os.arch'
```

The `java.version`, `java.vendor`, `java.vm.name`, and `os.arch` properties confirm version, vendor, VM type, and architecture. `java.home` shows the runtime directory reported by the JVM; it is not always identical to the path of the initial executable file.

### 4.2. Verify the Running Tomcat Process

First find the PID of the Tomcat process. You can use `ps` to locate Bootstrap:

```bash
ps -eo pid,user,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
```

Assuming the PID is `24680`, inspect the executable linked by the kernel:

```bash
readlink -f /proc/24680/exe
```

This is the most direct evidence of the running process's executable on Linux. If Java was upgraded or replaced on disk while the old JVM was still running, output may show a `(deleted)` suffix or point to the old inode; the process continues executing the binary loaded at startup.

Inspect the command line and JVM properties:

```bash
tr '\0' ' ' < /proc/24680/cmdline
printf '\n'

jcmd 24680 VM.version
jcmd 24680 VM.command_line
jcmd 24680 VM.system_properties
```

`jcmd` should be run under the same OS account as Tomcat or an account with attach permissions. Use the tool from a compatible JDK; if attach fails, check user, system permissions, container boundaries, and JVM policies. `VM.version` confirms runtime version/vendor; `VM.command_line` shows startup flags; `VM.system_properties` shows system properties of the running JVM.

### 4.3. When Tomcat Runs Under systemd

A systemd service normally does not read interactive user profile files like `.bashrc`. Java may be configured in the unit file, a drop-in, an `EnvironmentFile`, or the `ExecStart` script.

```bash
systemctl cat tomcat.service
systemctl show tomcat.service \
  -p User -p Environment -p EnvironmentFiles -p ExecStart
```

Inspect the following places:

- `Environment=JAVA_HOME=...` in the unit or drop-in.
- Files declared via `EnvironmentFile=`.
- Whether the `ExecStart` script sets or overrides `JAVA_HOME`, `JRE_HOME`, or `CATALINA_BASE`.
- Whether `CATALINA_BASE`'s `setenv.sh` alters Java variables after the service starts the script.

Then cross-check the systemd-managed PID against `/proc/<PID>/exe` and `jcmd`. Service configuration describes how the process is configured; `/proc/<PID>/exe` and JVM diagnostics reveal what is actually running.

## 5. Verifying Java on Windows

### 5.1. Check Shell and Environment Variables

In Command Prompt:

```bat
echo %JAVA_HOME%
echo %JRE_HOME%
where java
"%JAVA_HOME%\bin\java.exe" -version
```

In PowerShell:

```powershell
$env:JAVA_HOME
$env:JRE_HOME
Get-Command java -All
where.exe java
& "$env:JAVA_HOME\bin\java.exe" -version
```

`where.exe java` and `Get-Command java -All` show `java` binaries discoverable in the shell. They do not prove which executable a Windows Service uses.

### 5.2. Inspect the Process Executable

You can retrieve the Java process PID and inspect its executable path using PowerShell with appropriate privileges:

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Select-Object ProcessId, ExecutablePath, CommandLine
```

If multiple Java applications run on the host, filter further by PID or command line containing `org.apache.catalina.startup.Bootstrap` to isolate the Tomcat process. For example:

```powershell
$tomcat = Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Where-Object { $_.CommandLine -match 'org\.apache\.catalina\.startup\.Bootstrap' }

$tomcat | Select-Object ProcessId, ExecutablePath, CommandLine
```

`ExecutablePath` reveals the executable used by the process; `CommandLine` distinguishes multiple JVMs. This query applies to Tomcat running as a `java.exe` process in console mode. For a Windows Service running via Procrun JVM mode, the process may be `tomcat10.exe` with the JVM loaded inside the process as `jvm.dll`; in that case, inspect the service PID and loaded modules as shown in the next section. If path fields appear empty, try an elevated PowerShell prompt or Process Explorer to inspect Image Path and command line.

### 5.3. When Tomcat Runs as a Windows Service

Tomcat installed as a Windows Service normally uses Apache Commons Daemon Procrun. The service maintains its own Java configuration in service management settings, so terminal environment variables do not necessarily determine the running JVM.

Verification steps:

1. Identify the exact service name in Services or via `Get-CimInstance Win32_Service`.
2. Open the corresponding service configuration tool, typically `tomcatXXw.exe` in Tomcat's `bin` directory; the exact filename depends on version and service name.
3. Under the Java tab, inspect `Java Virtual Machine` (the path to `jvm.dll` when running in JVM mode), `Java Home`, and Java options.
4. Cross-check with the process `ExecutablePath` and Tomcat startup logs.

Procrun can host the JVM according to the service's configured mode. Therefore, never assume a service always launches the same `java.exe` returned by `where java`. In JVM mode, the service process is usually a Procrun executable such as `tomcat10.exe`, while the JVM loads as `jvm.dll`. You can inspect the service PID and process executable using PowerShell:

```powershell
$serviceName = 'Tomcat10'
$service = Get-CimInstance Win32_Service -Filter "Name = '$serviceName'"
$service | Select-Object Name, State, StartName, ProcessId, PathName

if ($service.ProcessId -ne 0) {
    Get-CimInstance Win32_Process -Filter "ProcessId = $($service.ProcessId)" |
        Select-Object Name, ProcessId, ExecutablePath, CommandLine

    Get-Process -Id $service.ProcessId -Module |
        Where-Object { $_.ModuleName -ieq 'jvm.dll' } |
        Select-Object ModuleName, FileName
}
```

Replace `Tomcat10` with the actual service name on the machine. Enumerating modules may require an elevated PowerShell session matching the process's 32/64-bit architecture. The `jvm.dll` path identifies the loaded JVM library; Procrun's Java tab provides `Java Home` and related settings. If changing Java, update the service configuration and restart the service so the new process loads the updated runtime.

## 6. What Do Tomcat Logs Confirm?

At startup, Tomcat typically logs details such as:

```text
Server version name: Apache Tomcat/...
JVM Version: ...
JVM Vendor: ...
OS Name: ...
OS Version: ...
Architecture: ...
```

These lines are useful for confirming the version, vendor, and architecture of the JVM that launched Tomcat. They do not necessarily print the absolute path to the Java executable. Therefore, when you need the exact Java file of a running process, cross-check the PID against `/proc/<PID>/exe` on Linux or `ExecutablePath` on Windows.

Logs also help spot when a service restarted under a different runtime. Record restart timestamps, JVM version, vendor, Tomcat version, and node name in operational records to compare across hosts.

## 7. Java Configuration Sources That Can Cause Confusion

| Configuration Source | Effect | How to Check |
|---|---|---|
| `JAVA_HOME` | Selects JDK for standard Tomcat scripts | Print variable in the exact startup environment; read `setenv` |
| `JRE_HOME` | Selects runtime when `JAVA_HOME` is unset | Print variable and verify executable in `bin` |
| `PATH` | Selects `java` when invoked by name in shell | `command -v java`, `where.exe java` |
| `setenv.sh` / `.bat` | Can override variables before Tomcat starts | Inspect files in `CATALINA_BASE/bin` and `CATALINA_HOME/bin` |
| systemd unit/drop-in | Supplies environment to Linux service | `systemctl cat`, `systemctl show` |
| Windows Service / Procrun | Stores standalone Java config for service | Java tab in service monitor and active process |
| Container entrypoint | Picks Java from image or container startup script | Inspect image, entrypoint, and container environment |
| `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS` | Can inject options into JVM/launcher | Inspect process environment and command line |

Variables such as `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, or `_JAVA_OPTIONS` can alter loaded JVM flags, such as agents or system properties. They do not replace `JAVA_HOME`/`JRE_HOME` executable selection, but they can cause two JVMs of the same version to behave differently. When comparing environments, check both the Java path and all JVM flags.

## 8. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Invalid `JAVA_HOME` or Java not found | Mispointed to `bin/java`, nonexistent path, or missing executable | Point to JDK root directory; verify `bin/java` or `bin\java.exe` |
| `java -version` looks right but Tomcat uses another version | `JAVA_HOME`, `JRE_HOME`, `setenv`, or service config differs from `PATH` | Inspect actual running process and service environment |
| Tomcat runs from terminal but service fails | Service lacks read/execute rights to JDK or lacks interactive environment | Check service user, unit/service config, and directory permissions |
| `UnsupportedClassVersionError` | App bytecode is newer than running Java runtime | Identify actual process JVM, then upgrade runtime or compatible build target |
| `NoClassDefFoundError` or module error after changing JDK | Different runtime, dependencies, or module access flags | Verify version/vendor, classpath/module path, and JVM options |
| `javac` or `jcmd` not found | `JAVA_HOME` points to a minimal runtime or old JRE | Install full JDK and use JDK tools for diagnostics |
| `Permission denied` when running Java | Service user lacks traverse/execute rights on JDK | Check permissions across entire JDK path and executable |
| JVM starts but native library fails | Wrong architecture, native library, or native environment variables | Check `os.arch`, JDK architecture, and native libraries |
| Changed `JAVA_HOME` but Tomcat still runs old version | Old JVM not restarted or service uses separate config | Check PID and restart the right service after updating config |

`UnsupportedClassVersionError` is a key signal: the active runtime does not support the bytecode version required by the class. First determine the Tomcat process's actual Java, then compare it with the Java compiler or build tool that produced the artifact. Do not just update `JAVA_HOME` in a terminal and assume the production service picked up the change.

## 9. Procedure to Standardize Java for a Tomcat Instance

A deployment workflow can follow these steps:

1. Choose a JDK version compatible with the Tomcat branch, frameworks, and application.
2. Install the JDK at a stable path that is straightforward to permission and patch.
3. Point `JAVA_HOME` to the JDK root directory; omit `JRE_HOME` if no separate runtime is needed.
4. Configure variables in `setenv.sh`/`.bat` or the service manager matching real operational practice.
5. Verify the executable exists and runs under the account that will run Tomcat.
6. Start or restart the exact instance/service.
7. Check startup logs to confirm JVM version/vendor.
8. Verify the running PID via `/proc/<PID>/exe`, `jcmd`, or `ExecutablePath` on Windows.
9. Record Java version, vendor, install path, Tomcat version, and deployment timestamp for audit and rollback.

With multiple Tomcat instances on one host, you can set `JAVA_HOME` individually in each instance's `CATALINA_BASE/bin/setenv.sh` or `.bat`. This enables per-instance runtime transitions, though compatibility and patching must be managed consistently. If instances run different JDKs, document this clearly in operational docs and monitor each process.

## 10. Checklist to Verify Which Java Tomcat Actually Uses

- [ ] Identified the exact PID or Windows Service of the Tomcat instance under inspection.
- [ ] Identified launch method: interactive script, systemd, Windows Service, container, or other wrapper.
- [ ] Checked `JAVA_HOME` and `JRE_HOME` in the service's actual environment.
- [ ] Inspected `setenv.sh`/`.bat` and unit/service configs for overrides.
- [ ] Verified Java executable exists in `bin` and service account has execute rights.
- [ ] Checked version/vendor in logs or via `jcmd`.
- [ ] Verified executable path from the running process: `/proc/<PID>/exe` on Linux or `ExecutablePath` on Windows.
- [ ] Cross-checked JVM version against Tomcat requirements and application bytecode.
- [ ] After config changes, restarted the exact service and re-verified the new PID.

## Conclusion

`JAVA_HOME` and `JRE_HOME` serve as inputs for standard Tomcat scripts to pick a Java runtime; `JAVA_HOME` takes precedence when both exist. `PATH` only reveals which `java` binary a shell invokes by name, whereas systemd and Windows Services may use independent environments or configurations. To know which Java Tomcat actually runs, combine startup configurations, JVM logs, and executable evidence from the running process itself. This provides reliable verification before troubleshooting compatibility errors, upgrading Java, or standardizing multiple Tomcat instances.
