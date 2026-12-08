# Windows Services and Java Configuration of the Service Process

Apache Tomcat can run on Windows as a Java program launched from a Command Prompt, or be registered as a **Windows Service** so the Service Control Manager (SCM) handles starting, stopping, and automatic startup on boot. In the service model, JVM parameters **do not necessarily come from the same source** as when running `catalina.bat run`: Java home, `jvm.dll` path, heap, garbage collector, system properties, and log output are typically configured through the **service wrapper** (Apache Commons Daemon **Procrun**) and settings stored when the service was installed.

This is a critical operational boundary in Tomcat. An engineer may edit `setenv.bat`, open a terminal showing the new `JAVA_HOME`, run `java -version` successfully, and assume the Tomcat service picked up that configuration too. In reality, the service may still be running the **old JVM**, with the old `-Xmx` and a different Windows account. Consequences include TLS/truststore failures, insufficient permission to write logs, missing JDBC drivers or native libraries, `OutOfMemoryError`, start timeouts, or breakage only after a reboot.

This lesson belongs to the **Services and Containers** chapter of the Apache Tomcat module; it focuses on **Windows services and Java configuration of the service process**, from SCM/Procrun mechanics to Java Virtual Machine options, service accounts, JVM diagnostics, logging, hardening, monitoring, backup/rollout, and production troubleshooting.

> **Version scope:** Examples use naming conventions `tomcat10.exe`, `tomcat10w.exe`, and `Tomcat10` to illustrate a Tomcat 10.x build on Windows. For Tomcat 9/11 or other installer packages, executable names, default service names, GUI tabs, options, and Java baselines may differ. Always verify against the **actual installed runtime/service wrapper**; do not copy example names as mandatory defaults.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Tomcat run via `startup.bat`/`catalina.bat` from Tomcat run as a Windows Service.
2. Explain the roles of Windows SCM, the service executable, and Apache Commons Daemon Procrun.
3. Identify a service name, service account, binary path, startup type, and running PID.
4. Manage services using Services MMC, PowerShell, and `sc.exe` within granted permissions.
5. Understand the purposes of `service.bat`, `tomcat10.exe`, and `tomcat10w.exe` by version.
6. Properly configure `Java Virtual Machine`, `Java Home`, Java Options, heap, stack, and GC logs.
7. Distinguish `JAVA_HOME`, `JRE_HOME`, `JAVA_OPTS`, `CATALINA_OPTS`, and `setenv.bat` from stored Procrun configuration.
8. Separate `CATALINA_HOME` and `CATALINA_BASE` when operating multiple instances.
9. Verify effective JVM flags, system properties, and file paths on the **actual service process**.
10. Set up least-privilege service identities, log/diagnostic paths, TLS secrets, and restart policies.
11. Isolate common errors such as 1067/1053, JVM mismatches, port collisions, and missing permissions.
12. Conduct staging tests, safe changes, rollbacks, and post-reboot verification.

## 2. Two Ways of Running Tomcat on Windows

| Criterion | Command-line Tomcat | Tomcat Windows Service |
|---|---|---|
| Common launch method | `catalina.bat run`, `startup.bat` | SCM, Services MMC, `Start-Service` |
| Managing process | Terminal/shell/script | SCM and service wrapper |
| JVM options | Usually from `setenv.bat`/`JAVA_OPTS`/`CATALINA_OPTS` via scripts | Procrun service configuration saved at install/update |
| Java runtime | Selected by scripts and env at launch | JVM path/Java Home/auto-detection configured in wrapper |
| Account | User running the terminal | Service logon account |
| Working directory | Depends on script/terminal location | Depends on service wrapper and runtime config |
| Output | Console or file per script | Wrapper stdout/stderr, JULI, Windows events per settings |
| Auto-start on boot | Needs external scheduler/service manager | SCM startup type/recovery |
| Stop/shutdown | Script or terminal signal | SCM passes stop to wrapper |
| Long-term operation | Suitable for debug/lab | Suitable for Windows Server lifecycle integration |

**Having the same Tomcat directory does not mean the same launch mode.** Before editing parameters, identify whether the instance serving HTTP was started by a terminal or by a service. Running both on the same Connector port usually causes a bind conflict.

## 3. Startup Chain Diagram of a Windows Service

```mermaid
flowchart TD
    A[Windows Service Control Manager] --> B[Service executable: Procrun]
    B --> C[Service parameters + account + environment]
    C --> D[JVM / jvm.dll or Java start mode per wrapper]
    D --> E[Tomcat Bootstrap]
    E --> F[Server - Service - Connector - Engine - Host]
    F --> G[Web applications / Servlet / Filter]
    G --> H[HTTP requests]
    B --> L[Wrapper logs and Event Log]
    E --> J[JULI / application logs]
```

Typical startup flow:

1. SCM runs the registered service binary under a security identity.
2. Procrun reads the corresponding service configuration, determining Java runtime, mode, and parameters.
3. The wrapper initializes the JVM or Java process according to the start mode.
4. Tomcat Bootstrap resolves `catalina.home`/`catalina.base`, server configs, and logging.
5. Tomcat starts Connectors, Contexts, listeners, and applications.
6. The node should enter the load balancer only when its readiness/health endpoint genuinely passes.
7. On stop, SCM tells the service to stop; the wrapper forwards the command to the configured stop mechanism.

Exact steps depend on the Tomcat package, Procrun release, and `StartMode/StopMode`. Do not assume every service has a process named `java.exe`; in some modes, the JVM is loaded directly into the service executable.

## 4. What Does Windows SCM Manage?

SCM manages **Windows Service registration and state**, including:

- Service name and display name.
- Binary path and account used on startup.
- Startup type: Automatic, Automatic (Delayed Start), Manual, Disabled.
- Service dependencies.
- Running/Stopped/Pending status and PID per OS/provider capability.
- Recovery actions on service failure.
- Permissions to start, stop, and update service configuration.

SCM **does not understand** Java heap, classloaders, WARs, JDBC pools, or Tomcat Connectors. Those belong to Procrun/JVM/Tomcat. When a Tomcat service reports **Running**, it only means SCM sees the service running; **it does not prove Servlet apps are ready** or all URLs return HTTP 200.

An HA proxy should use dedicated health/readiness checks rather than relying solely on service state.

## 5. Distinguishing Service Name and Display Name

Windows has two names that are easily confused:

| Attribute | Meaning | Example |
|---|---|---|
| **Service name** | Internal identifier for `sc.exe`, PowerShell, and Procrun | `OrdersTomcat` |
| **Display name** | Friendly label in Services MMC | `Apache Tomcat - Orders` |
| Executable name | Wrapper filename on disk | `tomcat10.exe` |
| Instance directories | `CATALINA_BASE` and config/logs directories | `C:\TomcatInstances\orders` |

Commands like `Start-Service`, `sc.exe qc`, and `tomcat10w.exe //ES//...` require the **actual service name**, never arbitrarily substituted with the display name or binary filename.

Check in Services MMC or via PowerShell rather than guessing the service has the default name `Tomcat10`.

## 6. Inspecting Services and Binary Paths with PowerShell

Open PowerShell in an environment with permission to read service configurations:

```powershell
# Replace OrdersTomcat with the actual Service name.
Get-Service -Name 'OrdersTomcat' |
    Select-Object Name, DisplayName, Status, StartType

Get-CimInstance Win32_Service -Filter "Name='OrdersTomcat'" |
    Select-Object Name, DisplayName, State, StartMode,
                  StartName, PathName, ProcessId
```

Information to note:

- `StartName`: account running the service.
- `PathName`: executable and arguments used by SCM.
- `ProcessId`: current PID if the service is running.
- `StartMode`: automatic or manual.
- `State`: OS-level status.

You can also use:

```powershell
sc.exe qc OrdersTomcat
sc.exe queryex OrdersTomcat
```

**PowerShell aliases `sc` in some environments**; explicitly invoke `sc.exe` to avoid ambiguity. Never paste `PathName` or registry settings publicly if they contain credentials or sensitive paths.

## 7. What Is Apache Commons Daemon Procrun?

**Procrun** is a service wrapper from Apache Commons Daemon, typically used by Tomcat Windows distributions to bridge Java application lifecycles with the Windows Service API. For Tomcat 10.x, distributions may include files such as:

- `tomcat10.exe`: wrapper/service executable.
- `tomcat10w.exe`: GUI tool for managing service configuration.
- `service.bat`: helper script to install/remove and configure parameters when using the corresponding Windows zip distribution.

Filenames vary by Tomcat major version/packaging. Installers or vendor-customized distributions may name the service executable/GUI differently. Do not assume embedded Spring Boot executable JARs also run via Procrun; many Boot apps use NSSM, WinSW, Task Scheduler, or custom service wrappers.

Procrun stores many service-specific settings separately, so **JVM configs of a Windows service are not necessarily reflected in `setenv.bat`**.

## 8. A Service Can Start the JVM in Different Modes

Common relevant Procrun modes include:

| Concept | Description |
|---|---|
| `StartMode=jvm` | Wrapper loads the JVM via `jvm.dll` to invoke a configured Java class |
| `StartMode=Java` | Wrapper launches the Java executable in the way supported by that mode |
| `StartMode=exe` | Runs an executable per wrapper configuration |
| `StopMode` | Defines how stop logic is invoked; usually matches start mode |
| `StartClass`/`StopClass` | Entry points invoked for lifecycle in Java/JVM modes |
| `StartParams`/`StopParams` | Arguments passed to entry points |

Do not change a production service's active mode without understanding packaging and stop behavior. For Tomcat services installed by `service.bat`, the wrapper normally sets Apache Catalina Bootstrap as the entry point per that Tomcat version's contract.

Switching from `jvm` to `Java` merely to "see `java.exe` easily" can alter process layout, classpath, and stop semantics, breaking service restarts or SCM recovery.

## 9. When to Use `service.bat`?

Matching Tomcat Windows zip distributions typically provide `service.bat` to install or remove services. Operations are run from the `bin` folder of the **exact Tomcat installation**:

```bat
REM Lab/authorized VM example only; do not run against a production service.
cd /d C:\Apps\Tomcat10\bin

service.bat install OrdersTomcat

REM Remove a LAB service once stopped and exact service name is verified:
REM service.bat remove OrdersTomcat
```

Requirements:

1. Windows administrative rights when installing a service if required by policy/OS.
2. Tomcat package contains valid `service.bat` and wrapper binaries.
3. Java runtime/version compatible with the Tomcat version.
4. `CATALINA_HOME`/`CATALINA_BASE` and instance directories defined.
5. Service name not already used by another application.
6. Understanding of service account policies and runtime, logs, and temp paths.

**Do not run `service.bat install` on production with an existing service name to "re-apply config"**; reinstalling can overwrite custom owner/account/startup properties. To adjust JVM flags of an existing service, use the GUI or a verified Procrun update mechanism.

## 10. Configuration Tool `tomcat10w.exe`

For a Tomcat 10.x Windows service using Procrun, open the GUI editor from the installation directory:

```bat
cd /d C:\Apps\Tomcat10\bin
tomcat10w.exe //ES//OrdersTomcat
```

`//ES//` is commonly used to **edit service configuration**. The service name must match accurately. When the GUI opens, typical tab groups include:

- General: service information.
- Log On: service account and logon rights.
- Logging: wrapper logs, stdout/stderr.
- Java: JVM path, Java options, Initial/Maximum memory pool, thread stack.
- Startup: startup mode/class/parameters.
- Shutdown: stop mode/class/parameters.

Tabs/labels may differ by Procrun/Tomcat version. Changes in the GUI are typically saved for the **next startup**. Do not treat clicking **Apply** as proof that a running JVM immediately changed `-Xmx` or `jvm.dll`.

## 11. Related Procrun Command-Line Tools

Common command-line modes:

| Command/mode group | Conceptual purpose |
|---|---|
| `//IS//ServiceName` | Install a service |
| `//US//ServiceName` | Update an installed service |
| `//DS//ServiceName` | Delete a service |
| `//ES//ServiceName` | Edit via corresponding wrapper GUI |
| `//PS//ServiceName` | Print service configuration |
| `//TS//ServiceName` | Run in console/test mode via wrapper |
| `//SS//ServiceName` | Request service stop via wrapper command |

Exact syntax and supported switches must be verified against the Procrun version in use. Example of inspecting config (if supported by the wrapper release):

```bat
cd /d C:\Apps\Tomcat10\bin
tomcat10.exe //PS//OrdersTomcat
```

**Security warning:** wrapper configuration output can contain JVM system properties and secret-bearing options. Never attach verbatim output to public tickets or CI logs. Also never run `//TS` on a live production box because it can spawn a competing Tomcat contending for ports/resources.

## 12. `JAVA_HOME`, `JRE_HOME`, and `jvm.dll`

These three concepts are related but distinct:

- `JAVA_HOME`: Java installation path used by scripts or tools.
- `JRE_HOME`: variable historically used commonly for Java runtimes in scripts/distributions.
- `jvm.dll`: native VM library that Procrun can load when using `jvm` mode.

In the service editor, **Java Virtual Machine** can be set to an absolute path to `jvm.dll` or an auto-detection mode supported by the wrapper. **Changing `JAVA_HOME` in an interactive terminal does not guarantee changing an installed Windows service's JVM**.

Example `jvm.dll` location on Windows x64 JDK:

```text
C:\Program Files\Java\jdk-17\bin\server\jvm.dll
```

Directory names are not fixed standards, and this example does not prove JDK 17 is installed on your machine. Select the runtime based on the **Tomcat release's Java baseline and compatibility**. Never pair a 32-bit wrapper with a 64-bit JVM DLL.

## 13. Distinguishing Java "in Terminal" from Java "in Service"

```powershell
# Reflects only the current PowerShell environment:
java -version
$env:JAVA_HOME

# Reflects the service managed by SCM:
Get-CimInstance Win32_Service -Filter "Name='OrdersTomcat'" |
    Select-Object Name, StartName, PathName, ProcessId
```

When `java -version` returns Java 21 while the Tomcat service uses a `jvm.dll` from JDK 17, **there is no contradiction**: two launch mechanisms can pick different Java installations.

To determine the **actual** JVM, combine evidence from:

1. Java tab/service configuration.
2. Tomcat/Procrun startup logs if runtime info is logged.
3. JMX `RuntimeMXBean`/VM info when permitted.
4. JDK tools attached to the right PID if attachable.
5. Compatibility/memory metrics from the live JVM serving requests.

Do not change system-wide `PATH` just to guess that every service will automatically switch to a new JDK.

## 14. Do Windows Services Use `JAVA_OPTS` and `CATALINA_OPTS`?

When Tomcat starts via `catalina.bat`, scripts normally process:

- `JAVA_OPTS`: JVM options used across multiple script actions.
- `CATALINA_OPTS`: options targeted at starting/running Tomcat per script convention.
- `setenv.bat`: location where scripts can read custom environment options if present.

**Procrun Windows services usually do not run `catalina.bat` to start**, so editing `setenv.bat` or `CATALINA_OPTS` **does not automatically apply** to an installed service.

Anti-pattern example:

```bat
REM Editing this file and restarting Services MMC won't necessarily change the service JVM:
set "CATALINA_OPTS=-Xms512m -Xmx2048m"
```

The solution is to check the Java tab or Procrun update mechanism and **verify effective JVM flags after restarting the service**. Some installation scripts may read environment variables at **install/update** time to build wrapper configs; that does not mean the scripts run again on every SCM start.

## 15. Service Accounts Have Their Own Environment

A Windows service can run under:

- `LocalSystem`.
- `NetworkService`.
- `LocalService`.
- A restricted local user/service account.
- A domain account or managed service account per organizational policy.

Each identity has different rights regarding:

- File system: `conf`, `logs`, `temp`, `webapps`, certificates, diagnostics.
- Network shares and SMB authentication.
- Registry/Windows certificate store.
- Database integrated authentication or domain resources.
- Environment variables scoped to machine/user/service.
- Private keys, truststores, and secret providers.

**The logged-in user's environment/working directory must not be assumed to match the service's environment.** In particular, mapped drives like `Z:\` usually belong to an interactive logon session and may **not exist** for a service account.

## 16. `CATALINA_HOME` and `CATALINA_BASE` When Running as a Service

Tomcat distinguishes:

| Value | Role | Illustrative example |
|---|---|---|
| `CATALINA_HOME` | Shared binaries/libraries directory of Tomcat installation | `C:\Apps\Tomcat10` |
| `CATALINA_BASE` | Instance-specific config/logs/temp/webapps/work directory | `C:\TomcatInstances\orders` |
| `catalina.home` | Corresponding Java system property for home | Usually set by launcher/wrapper |
| `catalina.base` | Corresponding Java system property for base | Usually set by launcher/wrapper |

Two instances can **share one installation home** but should have separate base directories, service names, ports, and permissions.

Do not create two services with the **same `CATALINA_BASE`** writing to shared `logs`, `work`, and `temp` simultaneously unless the architecture is specifically designed and proven safe. Contexts, Connectors, JMX ObjectNames, and classloader/resource paths can also collide.

When editing `CATALINA_BASE`, verify classpath, logging config, temp dir, `conf/server.xml`, and actual deploy directory. A service does not automatically read configs from whichever folder you currently have open in Explorer.

## 17. Multi-Instance Model on One Windows Host

```mermaid
flowchart TB
    SCM[Windows SCM] --> S1[Service: OrdersTomcat]
    SCM --> S2[Service: CatalogTomcat]
    S1 --> J1[JVM 1 - Catalina Base A]
    S2 --> J2[JVM 2 - Catalina Base B]
    J1 --> H[Shared Tomcat installation HOME if version compatible]
    J2 --> H
    J1 --> P1[Connector 8081 / logs A / work A]
    J2 --> P2[Connector 8082 / logs B / work B]
```

Per-instance checklist:

1. Unique service name/display name.
2. Unique Connector port (and shutdown/JMX ports if enabled).
3. Unique `CATALINA_BASE`.
4. Independent `logs`/`temp`/`work` paths.
5. JVM memory budget accounting for total JVMs and physical RAM.
6. Verified service account/file permissions.
7. Log/metrics labels distinguishing service and PID.
8. Database pool connections summed across instances.

Two JVMs on one Windows host increase process isolation, **without removing the host failure domain**.

## 18. Java Tab: Fields Commonly Misunderstood

A Java configuration page in the wrapper GUI usually includes fields with the following meanings:

| Field/concept | Role |
|---|---|
| Java Virtual Machine | Path to `jvm.dll` or corresponding auto mode |
| Java Classpath | JARs/classes for bootstrap when wrapper uses JVM mode |
| Java Options | JVM flags/system properties passed to the JVM |
| Java 9 Options | Options specifically for Java 9+ when supported by GUI/wrapper |
| Initial memory pool | Initial heap per wrapper option |
| Maximum memory pool | Maximum heap per wrapper option |
| Thread stack size | Java thread stack size per wrapper/JVM semantics |

These fields typically map to options like `--Jvm`, `--Classpath`, `--JvmOptions`, `--JvmOptions9`, `--JvmMs`, `--JvmMx`, and `--JvmSs`. **Not every GUI version uses identical labels/units**; verify against the bundled Procrun version and effective runtime flags before calculating budgets.

## 19. `--JvmMs`, `--JvmMx`, and `--JvmSs`

Common Procrun parameters:

- `--JvmMs`: initial heap, typically entered in **MB** in the wrapper.
- `--JvmMx`: maximum heap, typically entered in **MB**.
- `--JvmSs`: thread stack size, units defined by wrapper version (many implementations use KB).
- `--JvmOptions`: list of JVM options.
- `--JvmOptions9`: options applied to Java 9+ as supported by the wrapper.

Do not confuse `--JvmMx=2048` with `-Xmx2048m` in **syntax**. Both target the heap limit, but one is a Procrun parameter stored for the service while the other is a Java VM option.

**Avoid configuring two conflicting sources**: for instance, setting Maximum memory pool to 2,048 MB in the Java tab while also putting `-Xmx4096m` in Java Options. The JVM may resolve duplicate options by order or the wrapper may normalize them; never guess the outcome from the GUI. Pick **one owner for the heap limit** and verify it on the PID.

## 20. Why `-Xmx` Does Not Equal the Service's RAM Limit

A Tomcat JVM uses several areas outside the Java heap:

- Metaspace/class metadata.
- NIO/TLS direct/native buffers.
- Platform thread stacks.
- JIT Code Cache.
- GC bookkeeping and JVM internal allocations.
- JNI/native libraries, mapped files, and file buffers.
- Network socket/OS buffers and related memory.

For example, a Windows VM allocated 4 GiB of RAM for a Tomcat workload should not default to `-Xmx4g` expecting enough memory left for native memory and Windows services.

A rough budget looks like:

```text
Total process memory / headroom >=
    expected Java heap high-water mark
  + Metaspace and class metadata
  + direct buffers and native TLS
  + platform thread stacks
  + Code Cache / GC / JNI
  + safe margin for workload bursts
```

Monitor **process working set/private bytes, JVM memory pools, and total host memory**. Windows Working Set, Commit Size, and JVM committed/used are distinct concepts; do not sum every number from a dashboard as if they represent the same resource.

## 21. Choosing the Right JVM Version and Architecture for Tomcat

Before changing the Java Virtual Machine path:

1. Identify the installed Tomcat release and its Java baseline requirements.
2. Identify whether the wrapper binary is x64 or x86, matching the JVM architecture.
3. Choose an organization-approved JDK/JRE runtime.
4. Verify `jvm.dll` exists and the service account has read permissions.
5. Check whether existing Java options/GC flags are still supported in the new Java version.
6. Check JDBC drivers, TLS providers, JNDI, and Servlet/Jakarta API compatibility.
7. Test startup/HTTP/HTTPS/stop on staging using the exact service wrapper.
8. Prepare a rollback JVM path and options before moving to production.

When upgrading from Java 8 to Java 17/21, some logging/GC options changed or were removed. **An invalid JVM flag can cause the service to fail before Tomcat writes any catalina log.**

## 22. Incompatible 32-bit Wrapper and 64-bit JVM

A classic error after a JDK upgrade:

```text
Procrun service executable: 32-bit
JVM DLL selected:          64-bit
Result: JVM cannot be loaded into the wrapper process
```

In `jvm` mode, the native DLL must match the wrapper process architecture. This is not a Servlet bug or `server.xml` misconfiguration.

Steps:

- Check the actual Windows wrapper build.
- Check the JDK/JVM DLL architecture.
- Inspect Procrun wrapper stderr/logs if loading the JVM fails.
- Reinstall/replace the wrapper with the matching build via your deployment process.
- Never "fix" it by copying `jvm.dll` from another machine into random folders.

If using Java executable mode, child process constraints differ, though JDK version, executable path, and classpath must still be valid.

## 23. Common Java Options in a Tomcat Service

Typical system properties (verify against actual installation):

```text
-Dcatalina.home=C:\Apps\Tomcat10
-Dcatalina.base=C:\TomcatInstances\orders
-Djava.io.tmpdir=C:\TomcatInstances\orders\temp
-Djava.util.logging.config.file=C:\TomcatInstances\orders\conf\logging.properties
-Djava.util.logging.manager=org.apache.juli.ClassLoaderLogManager
-Duser.timezone=UTC
```

Explanation:

| Property | Effect |
|---|---|
| `catalina.home` | Points to Tomcat libraries/binaries |
| `catalina.base` | Defines instance config/webapps/work/logs |
| `java.io.tmpdir` | Java temporary file location, affecting uploads/multipart/JVM tools |
| `java.util.logging.config.file` | JULI/JUL logging config at runtime |
| `java.util.logging.manager` | Specifies Tomcat JULI LogManager when properly set up |
| `user.timezone` | Default JVM timezone, affecting date/time logic |
| `javax.net.ssl.trustStore` | JVM truststore for certain TLS clients |
| `javax.net.ssl.trustStoreType` | Corresponding truststore type |

Never include `-Djavax.net.ssl.trustStorePassword=...` containing real passwords in tickets or public CLI samples. Many Java system properties can be read via runtime management APIs; treat them as sensitive data if they hold secrets.

For installer-created services, **do not wipe out the existing Java Options list and paste an example block**: you might accidentally drop `catalina.base` or the logging manager and break startup.

## 24. Setting Java Options in the GUI vs. Editing Shell Files

In the Procrun GUI, Java Options is typically a list with one option per line, e.g.:

```text
-Duser.timezone=UTC
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=C:\TomcatInstances\orders\diagnostics
```

These are **additional** service-specific options. Do not blindly replace all existing options.

Controlled workflow:

1. Open the exact service name in the editor.
2. Back up/record the effective configuration before changes, protecting secrets.
3. Add a small, syntactically valid group of options.
4. Apply/save, noting the revision or change ticket.
5. Restart the service during a maintenance window or via HA node drain.
6. Read effective VM flags/JMX and verify app health.
7. Roll back if Java exceptions, GC/latency, or resource pressure degrade.

**Changing the GUI alone does not hot-reconfigure a running JVM.** Flags such as heap, GC, or Java home generally take effect only when the process is recreated.

## 25. JVM Flags Depend on JDK Version

Example groups:

| Group | Example | Notes |
|---|---|---|
| Heap | `-Xms512m`, `-Xmx2048m` | Interacts with wrapper memory fields |
| Stack | `-Xss1m` | Check thread counts/`StackOverflowError` |
| Direct memory | `-XX:MaxDirectMemorySize=384m` | Does not cap all native allocations |
| Heap dump | `-XX:+HeapDumpOnOutOfMemoryError` | May create large/sensitive files |
| Heap dump path | `-XX:HeapDumpPath=...` | Folder must be writable with sufficient space |
| JDK 9+ GC logging | `-Xlog:gc*:file=...` | Unified logging syntax; not usable verbatim on Java 8 |
| JMX RMI | `-Dcom.sun.management.jmxremote...` | Requires auth/TLS/ACL if remote |
| System properties | `-Duser.timezone=UTC` | Affects runtime application |

**Do not force a set of Java 8 GC flags onto Java 17 without testing.** Options like `-XX:+UseConcMarkSweepGC` are no longer valid on modern JDKs. An unsupported flag can cause the JVM to exit immediately on start; the first trace appears in wrapper stderr rather than Tomcat logs.

## 26. GC Logs on Windows Need a Writable Path

Java 17+ example:

```text
-Xlog:gc*:file=C:\TomcatInstances\orders\logs\gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Before enabling:

1. Verify `-Xlog` syntax against the JDK version.
2. Confirm the service account has permission to create/write files in `logs`.
3. Ensure the directory exists when the JVM starts, not just when an admin logs in.
4. Configure GC logging with rotation, quota/retention, and a compatible collector.
5. Ensure log-monitoring agents do not accidentally ingest sensitive data.
6. Verify the disk/volume has enough space during traffic bursts.
7. After restarting, confirm the file is created and contains GC records as expected.

If the path is invalid or unwritable, the JVM may fail initializing logging. Do not confuse a native `-Xlog` failure with Tomcat's `logging.properties`/JULI.

## 27. Heap Dumps and the Diagnostics Directory

Example:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=C:\TomcatInstances\orders\diagnostics
-XX:ErrorFile=C:\TomcatInstances\orders\diagnostics\hs_err_pid%p.log
```

**Do not enable these options without a disk budget and ACLs.**

- Heap dumps can approach live heap size or grow larger depending on tools/JVM.
- Heap dumps contain requests, sessions, users, tokens, and sensitive Java objects.
- Fatal JVM logs like `hs_err_pid...` are not guaranteed on every `OutOfMemoryError`.
- The Windows service account needs write permissions on the folder.
- Dump files can impact shared disks, antivirus scans, or backup retention.

Choose storage with quotas, restricted read access, and a post-analysis deletion workflow. Heap dumps only help investigate **heap objects**, not all direct/native memory of Tomcat/JVM.

## 28. Logging in Procrun vs. JULI Are Two Different Layers

A Tomcat service can produce several log sources:

| Source | Typical content |
|---|---|
| **Windows SCM/Event Viewer** | Service start/stop/failure, wrapper/OS events |
| **Procrun wrapper log** | JVM load, wrapper start/stop, service initialization errors |
| **Procrun stdout/stderr** | JVM/Bootstrap output and some exceptions per config |
| **Tomcat JULI logs** | Catalina/Host/Context lifecycle, container messages |
| **Application logs** | Business errors, framework startup, request correlation |
| **Access logs** | HTTP access/status/latency when Valve/config is enabled |
| **GC logs** | GC phases/pauses per JVM flags |
| **JFR/heap dump** | Deep diagnostics when proactively configured/collected |

A service may have no terminal console. Seeing nothing in `logs/catalina.yyyy-mm-dd.log` is insufficient to conclude the JVM started: it may have failed **before the Tomcat logging stage**.

Procrun file paths/names vary by wrapper configuration, service name, and version. Check the **Logging** tab instead of guessing filenames.

## 29. Log Lifecycle Pattern When the JVM Fails to Start

```mermaid
flowchart TD
    S[SCM starts service] --> W[Procrun begins]
    W --> J{JVM DLL and Java options valid?}
    J -->|No| E[Wrapper stderr/Event Viewer; no Catalina log yet]
    J -->|Yes| B[Tomcat Bootstrap]
    B --> C{Configuration and permissions valid?}
    C -->|No| L[JULI/Bootstrap or wrapper error]
    C -->|Yes| H[HTTP Connector starts]
    H --> R[Readiness and application logs]
```

Timeline-oriented investigation:

1. If **the JVM fails to load**, check binary architecture, DLL path, and JDK flags.
2. If **Tomcat Bootstrap runs then fails**, check `CATALINA_BASE`, `server.xml`, JULI config, and classpath.
3. If **Context deployment fails**, check the WAR, Servlet/Jakarta version, JDBC/JNDI, and permissions.
4. If **the service is Running but HTTP fails**, check Listener/Connector, port, firewall, and app readiness.
5. If **it fails only in production or after reboot**, verify service identity, env, network shares, dependencies, and startup ordering.

## 30. Windows Event Viewer and Service Control Manager Events

Inspect service events via Event Viewer: **Windows Logs → System**, filtered by Service Control Manager sources. Events may describe start/stop, crashes, or timeouts, though **they do not necessarily include Java stack traces**.

Bounded PowerShell observation example:

```powershell
Get-WinEvent -FilterHashtable @{
    LogName = 'System'
    ProviderName = 'Service Control Manager'
    StartTime = (Get-Date).AddHours(-2)
} -MaxEvents 50 |
    Select-Object TimeCreated, Id, LevelDisplayName, Message
```

Notes:

- Requires Event Log read permissions per policy.
- Provider names and event IDs vary by error and Windows version.
- Keep the time window narrow to avoid oversized output.
- Messages can contain sensitive paths/service identities.
- Correlate timestamps with Procrun/JULI logs; do not conclude from a single event alone.

If the service wrapper fails to start the JVM, Event Viewer/Procrun logging often holds the first useful clues.

## 31. Windows Service Errors 1053 and 1067

Two common error messages when starting a service:

**Error 1053:** The service did not respond to the start or control request in a timely fashion per SCM expectations. This may relate to overly slow startup, hanging, process initialization, or the wrapper failing to respond according to protocol.

**Error 1067:** The process/service terminated unexpectedly; this may stem from a JVM crash, classpath/options error, port bind failure, Tomcat misconfiguration, native library failure, or fatal exception.

These are **service-layer Windows error codes**, not exact Java root causes.

Procedure:

1. Read SCM events and timestamps.
2. Read Procrun wrapper logs/stdout/stderr.
3. Verify JVM path/architecture/flags.
4. Verify classpath, `catalina.base`, Tomcat conf paths, and permissions.
5. Read JULI/App logs if Bootstrap ran.
6. Check port/HTTP readiness if the service stays alive.
7. Change only one evidenced cause and retest on staging.

Do not simply raise the global Windows service timeout to mask a JVM failing to start due to an invalid flag.

## 32. Service Account and Least-Privilege Principle

Do not default to Administrator/LocalSystem for every Tomcat service unless required. An appropriate operational account typically needs:

- **Log on as a service** right.
- Read/execute on Tomcat `bin`/`lib`, JDK `bin`, and the application.
- Read on the specific `conf`, keystores/truststores, and secrets.
- Write **only** to folders requiring writes: `logs`, `temp`, `work`, diagnostics, and upload paths.
- Network access to approved DBs/downstreams/proxies.
- Permissions on Windows certificates/private keys when TLS uses the Windows key store.
- No permission to modify registry/system folders out of scope.

A low-privilege account can surface bugs hidden when running as admin in a terminal, such as `AccessDeniedException` on `temp` or unreadable keystores. **Do not fix this by granting Everyone Full Control** on the entire installation directory.

## 33. NTFS Permissions by Directory

A reference layout:

```text
C:\Apps\Tomcat10\
    bin\
    lib\

C:\TomcatInstances\orders\
    conf\
    logs\
    temp\
    work\
    webapps\
    diagnostics\
```

ACL guidance:

| Location | Typical service account permissions |
|---|---|
| `bin`, `lib` | Read/Execute, no write |
| `conf` | Read, restrict modifications |
| Keystores/secrets | Read only required files, restrict access |
| `webapps` | Read/Execute; write only if deployment mechanism requires |
| `logs` | Append/Create/Write per logging setup |
| `temp`, `work` | Modify per temp/JSP compilation policy |
| `diagnostics` | Write when dumps needed; restrict read/retention |
| Upload location | Write per app design, with size/cleanup quotas |

Do not disable inheritance or mass-alter ACLs on production without backup/change review. A root directory writable by the service lets an attacker exploiting an application vulnerability alter `lib`/`conf` or binaries, increasing security impact.

## 34. Working Directory and Relative Paths Are a Common Source of Errors

When running in a terminal:

```text
Current directory = C:\Apps\Tomcat10\bin
App reads .\config\settings.yml
=> C:\Apps\Tomcat10\bin\config\settings.yml
```

When running as a service, the working directory may differ—such as a folder set by the service wrapper, a Windows system location, or a deployment-specific value.

Therefore:

- Do not rely on `.\config\...` paths in production apps.
- Use `catalina.base` or a well-defined application config directory.
- Use absolute paths for truststores, logs, heap dumps, and certs.
- Verify file permissions under the service identity.
- Avoid depending on the logged-in administrator's user profile.
- Never use a mapped drive `Z:\` unless the service has an appropriate logon session/mapping.

Business data should never be written into `CATALINA_HOME\bin` simply because that happened to be the current directory during a debug session.

## 35. Windows Paths with Spaces and Semicolons

Example Java home:

```text
C:\Program Files\Eclipse Adoptium\jdk-17.0.x\bin\server\jvm.dll
```

When passed through Windows Command Prompt, PowerShell, Procrun, or registry-backed configs, quoting/escaping rules can differ. Distinguish:

- Shell quoting for spaces.
- How Procrun parses option lists/values.
- `;` commonly appearing in Java classpaths.
- `\` in Windows paths.
- `:` in URLs or `-Xlog` output specifications.
- CMD `%NAME%` vs. PowerShell `$env:NAME` environment variables.

**Do not copy `++JvmOptions` concatenation syntax with separators from an arbitrary version's example without testing on your exact wrapper release.** With many options, the GUI Java tab is easier to review; if using CLI/IaC, test round-trip/readback to ensure nothing splits incorrectly.

## 36. Java Classpath of a Windows Service

When using Procrun JVM mode, Tomcat Bootstrap must find the right JARs. Tomcat service setups normally populate the appropriate classpath, potentially involving `bootstrap.jar` and `tomcat-juli.jar` depending on packaging/version.

Do not delete or replace the classpath just because a WAR app wants to add a JDBC library. Tomcat's classloading boundaries still apply:

- Tomcat common/container libraries.
- Webapp libraries in `WEB-INF/lib`.
- JNDI resource factories and JDBC drivers in the proper classloader.
- Java modules/native libraries/JNI potentially depending on JDK properties.

A `ClassNotFoundException` in Bootstrap differs from a Servlet class missing a library inside the WAR. Identify which class is loading, which classloader is responsible, and the dependency scope.

## 37. How Does the Service Relate to `server.xml`?

Procrun manages the **process/JVM**. Tomcat reads configuration from `catalina.base` (such as `conf/server.xml`) to determine:

- HTTP/HTTPS Connector ports, bind address, and protocol.
- Executor thread pool, limits, and timeouts.
- Engine/Host, webapp deployment behavior.
- JNDI Global Resources.
- Tomcat-level TLS Connector/keystore.
- Relevant Session/cluster/Valve configurations.

Distinguish:

| What to change | Where it is normally changed |
|---|---|
| `-Xmx`, `-Xms`, GC flags | Procrun Java tab/service JVM settings |
| JDK/JVM used | Procrun Java Virtual Machine/Java Home |
| HTTP/HTTPS port | `conf/server.xml` or matching Tomcat config mechanism |
| Connector `maxThreads` | `server.xml` Connector or shared Executor |
| App DataSource | Context/JNDI resource or application config |
| Service start type/account | Windows SCM/Services/Procrun log-on |
| Windows firewall | Firewall/OS/network policy |
| WAR business property | App config/secret provider |

Setting Spring Boot-style `-Dserver.port=9090` **does not by default change the port of an external Tomcat**. External Tomcat Connectors rely on container configuration.

## 38. JVM System Properties Affect TLS Without Replacing Connector TLS Config

Example JVM options that can affect outbound HTTPS trust:

```text
-Djavax.net.ssl.trustStore=C:\TomcatInstances\orders\conf\client-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

These pertain to JVM TLS client/JSSE trust behavior per implementation; they do not enable an inbound TLS listener on 8443 for Tomcat.

Conversely, to serve **inbound** HTTPS on Tomcat, configure a Connector/`SSLHostConfig`/Certificate per Tomcat version, or terminate TLS at a reverse proxy.

Common pitfalls:

- Selecting a different JDK on the Java tab changes the default truststore.
- The service account lacks read access to the private key/truststore.
- Relative paths work in the console but fail in the service.
- Passwords get stored in Java Options/process inspection.
- Proxies send forwarded headers not properly trusted by Tomcat at the boundary.

Verify handshakes and certificate chains on staging before rollout.

## 39. Choosing Timezone, Encoding, and Locale for the Service

JVM/app settings affecting data:

- `-Duser.timezone=UTC` or the appropriate business timezone.
- Java default locale and date/number formatting.
- Encoding of logs/files and console output.
- Charset configuration on Servlet requests/responses.
- Database/JDBC timezone/session settings.

A service running under a different service account may receive a different OS locale and environment than a developer's account.

However, do not assume `-Dfile.encoding=UTF-8` behaves identically or is supported uniformly across every JDK. Java 18+ defaults to UTF-8 in many scenarios under JEP 400, yet native integrations/console encoding still have nuances. Prefer **explicit UTF-8** when reading/writing files and design time handling using `java.time`.

Changing timezone or encoding is a business-level change that can affect persisted data; run regression tests.

## 40. JMX and Monitoring the Service Process JVM

A Tomcat Windows service can publish JMX MBeans:

- `java.lang:type=Runtime`: runtime and uptime.
- `java.lang:type=Memory`: heap/non-heap.
- `java.lang:type=Threading`: thread counts.
- `java.lang:type=GarbageCollector,name=*`: GC metrics.
- `Catalina:type=ThreadPool,*`: busy/current threads.
- `Catalina:type=GlobalRequestProcessor,*`: request/error/bytes totals.
- `Catalina:type=Manager,*`: session metrics.

Match the **service PID** with the JMX target; one host may run multiple JVMs.

Remote JMX RMI exposes an administrative surface, not just read-only metrics. To collect Prometheus metrics, consider a local exporter/agent or secured collector instead of enabling unauthenticated/non-TLS JMX RMI outside management networks.

**Each service/JVM is a separate monitoring target**; never scrape through a random load balancer.

## 41. Checking PID and Effective JVM Flags

If JDK tools and attach permissions are available:

```bat
REM PID 12345 is only an example. Obtain the actual service PID first.
jcmd 12345 VM.flags
jcmd 12345 VM.command_line
jcmd 12345 GC.heap_info
```

Limitations and notes:

- If the wrapper hosts the JVM inside `tomcat10.exe`, the process name is not necessarily `java.exe`.
- Attach capability depends on JDK/runtime, security policy, and Windows identity/privileges.
- `VM.command_line` and `VM.system_properties` may include paths and secrets; redact them.
- Java launcher flags can be passed via wrapper options, so do not use `java -version` in a terminal as proof instead of inspecting the PID.
- If `jcmd` cannot attach, use JMX runtime metadata, service configuration, startup logs, and appropriate OS process info.

To verify heap: compare Java tab memory fields against actual `MaxHeapSize`/`HeapMemoryUsage.max`. Do not read one `-Xmx` line in the registry and assume that was the final value applied by the JVM.

## 42. When `jcmd` Is Missing or JVM Attach Is Denied

A Windows service may run with a JRE/runtime image lacking full JDK CLI tools, or the user running `jcmd` may lack privileges to attach to the service process.

Approach:

1. Choose an organization-approved diagnostics JDK compatible with the process.
2. Identify the PID running Tomcat.
3. Check OS user/group policies/privileges.
4. Check JVM flags/security restrictions on attach.
5. Use JMX/metrics or startup logs as safe observation alternatives.
6. Do not make the service account an Administrator just to run routine diagnostics.
7. Do not enable insecure remote JMX to "work around" missing local attach.

When multiple instances run on a host, be careful because targeting the wrong PID can dump/trace a different application.

## 43. Service Lifecycle When Upgrading Java or Changing Heap Size

A change like moving JDK 17 → 21 or increasing heap:

```mermaid
flowchart LR
    A[Inventory service and runtime] --> B[Backup current config]
    B --> C[Validate compatibility and resources]
    C --> D[Apply wrapper Java options]
    D --> E[Drain node / maintenance]
    E --> F[Stop and start service]
    F --> G[Verify PID, JVM and HTTP readiness]
    G --> H[Observe GC / p95 / errors]
    H --> I[Keep change or rollback]
```

Do not change JVM versions across all Windows nodes simultaneously. With multiple Tomcat servers behind a proxy:

1. Remove one node from the load balancer.
2. Wait for in-flight requests to finish within deadline.
3. Stop the service.
4. Update JVM path/options.
5. Start the service.
6. Verify Servlet/Context/readiness and JVM flags.
7. Return the node to the pool.
8. Repeat on the next node if canary passes.

For a standalone single-instance service, plan a maintenance/downtime window. **SCM Running is insufficient to put a node back into the LB.**

## 44. Starting and Stopping Services with PowerShell

With appropriate permissions:

```powershell
# Example only; use after confirming service name and change window.
Get-Service -Name 'OrdersTomcat'

Start-Service -Name 'OrdersTomcat'

# Stop only after draining traffic/assessing impact:
# Stop-Service -Name 'OrdersTomcat'
```

Or:

```bat
sc.exe query OrdersTomcat
REM sc.exe start OrdersTomcat
REM sc.exe stop OrdersTomcat
```

`start`/`stop` commands do not guarantee HTTP in-flight requests finish cleanly. Verify exit/stop timings and Tomcat/app behavior.

Never use `taskkill /F` instead of a graceful stop unless following a clear **recovery procedure** and accepting loss of active requests/data.

## 45. SCM Automatic, Delayed Start, and Dependencies

A service can be configured as:

- Automatic: starts when the system boots.
- Automatic (Delayed Start): deferred briefly relative to automatic services.
- Manual: starts only when invoked or via dependency.
- Disabled: SCM prevents startup per config.
- Dependencies: SCM can require specific services to start first.

**SCM service dependencies do not replace application readiness/dependency retries.** For instance, SQL Server or a network interface reporting Running does not prove the database is ready for queries or DNS resolves. Applications need timeouts, backoff, and fail-fast/degraded modes per policy.

Automatic Delayed Start can help spread out startup surges, but it will not fix a wrong JDBC URL or expired certificate. Adding a delay may simply mask an issue across some reboots.

## 46. Recovery Options: Restarting Does Not Fix Root Causes

Windows SCM supports recovery policies when a service fails, such as scheduled restarts or administrative actions. Design carefully:

1. When automatic restart is permitted, and whether backoff or frequency limits exist.
2. Whether the service loses in-RAM `HttpSession` state on restart.
3. Whether startup runs migrations/jobs or acquires database locks.
4. Whether a JVM crash could create a crash-loop if config is broken.
5. Whether the app exposes readiness so the proxy skips the restarting node.
6. Whether logs/metrics suffice to investigate root cause.
7. Whether repeated start failures require alerting/human intervention.

Certain exit types may be classified differently by the wrapper/SCM; **Recovery configuration does not guarantee every Java failure triggers identical behavior**. Test in staging with controlled faults and observe Windows events.

## 47. Windows Services and Session Continuity

When Tomcat runs as a Windows Service, restarting stops the entire JVM. Depending on the Session Manager and configuration:

- In-memory `HttpSession`s may be lost.
- Persistent session serialization/restore may work per config, but is not guaranteed in every deployment.
- WebSocket connections close, requiring clients to reconnect.
- Background jobs and in-flight requests need clean stop/recovery.
- JDBC pools must shut down without leaving open network connections.

When deploying multiple Windows service instances behind a load balancer, choose sticky sessions, replication, an external session store, or a stateless architecture. Some Tomcat cluster features support replication, but require setup, networking, serialization, and version compatibility; they do not work automatically just because both run under SCM.

## 48. JVM Options When Running Multiple Windows Services on One Host

Suppose there are two instances:

```text
OrdersTomcat: max heap 2048 MB
CatalogTomcat: max heap 2048 MB

Nominal heap caps sum: 4096 MB
Actual host memory needed: > 4096 MB when
  native, Metaspace, direct buffers, thread stacks,
  Windows OS, filesystem cache and agents are included.
```

Therefore:

- Track working set/private bytes for **each service process**.
- Sum native/heap budgets plus OS headroom.
- Monitor Tomcat worker threads/active connections.
- Watch commit charge, paging/pagefile pressure, and disk I/O.
- Never size RAM by summing max heaps alone.
- Isolate resource bottlenecks between service A and B.
- Remember a Windows host failure still takes down both services.

With multiple JVMs and WARs on one node, a memory leak in JVM A can cause paging that degrades JVM B even when B still has free heap.

## 49. File Locks, Antivirus, and Windows-Specific I/O

On Windows, files/JARs can be locked during runtime or while scanned by antivirus/backup software. During upgrades:

- Stop the service and confirm the old process exited before replacing binaries.
- Never overwrite live `tomcat10.exe`/JARs if an installer/AV still holds handles.
- Ensure `logs`/`work`/`temp` have sufficient space and permissions.
- Evaluate antivirus scanning exclusions **only per security policy**, without disabling protection recklessly.
- Check path length/encoding/case sensitivity behavior with third-party libraries.
- Clean stale temporary files per runbook; never delete the entire `work` directory while the service is serving traffic.

A post-reboot startup failure due to `AccessDenied` differs from a Java heap error. Read wrapper/OS logs and NTFS ACLs before raising JVM memory.

## 50. Environment Passed to Procrun and `PR_*` Variables

Apache Commons Daemon Procrun has a mechanism using `PR_`-prefixed environment variables to influence certain command parameters when invoking the wrapper, depending on supported version and options. Conceptually, `PR_JVM` can control JVM parameters during a Procrun invocation.

Distinguish:

1. **Shell environment at wrapper install/update** time.
2. **Saved registry-backed service configuration**.
3. **Environment provided by SCM when the service process starts**.
4. **JVM system properties** passed to Catalina.
5. **Application-level environment/config** read by the WAR.

Do not assume setting `PR_*` in your current PowerShell session updates a running or previously registered Windows Service. Use proper tooling/version contracts, update the stored configuration, and re-verify.

Avoid using `PR_*` to pass secrets into commands that could be logged or saved in command history without approved protections.

## 51. Registry-Backed Service Settings: Inspect, Do Not Hand-Edit Carelessly

Procrun normally stores service configuration in Windows Registry areas associated with the service wrapper. Exact locations vary by distribution/architecture, such as keys under **Apache Software Foundation / Procrun** matching the service name.

Recommendations:

- Use `tomcat10w.exe` or Procrun update commands rather than editing raw Registry values.
- Back up configs accurately before changing them.
- Restrict read/write permissions, especially when Java options hold sensitive data.
- Watch for 32-bit/64-bit registry view differences if encountering mismatches.
- Never modify service settings via a non-idempotent deployment script.
- Review sanitized output from the wrapper or GUI; after restarting, still inspect **effective JVM state**.

The Registry can hold passwords/secrets or service environment settings. Never export raw Registry branches into tickets or chats outside authorized channels.

## 52. Securing Remote JMX in a Windows Service

If enabling remote JMX:

- Both the RMI registry port and RMI server port may need separate firewall rules.
- `java.rmi.server.hostname` must be reachable and trusted by clients.
- Enable authentication, least privilege, and TLS per policy.
- Never open a public JMX listener with `authenticate=false`/`ssl=false`.
- Protect password/access files with filesystem ACLs.
- Store credentials in a secret provider/rotation workflow instead of public docs.
- Disallow remote lifecycle-mutating operations if monitoring only needs read access.

JMX is not just metrics: MBeans can expose administrative **operations**. For Prometheus needs, a network-protected local JMX exporter/collector or alternative mechanism reduces the need to expose RMI.

Changing JVM JMX options in Procrun requires restarting the service; an RMI port being reachable does not guarantee remote connections work across NAT/firewalls.

## 53. Monitoring Across Windows Service and Tomcat

A production dashboard should cover:

| Layer | Metrics |
|---|---|
| Windows SCM | Service state, unexpected stops/restarts, startup failures |
| Windows process | PID, CPU, Working Set, private bytes, threads, handles |
| JVM | Heap/Metaspace, GC duration/count, class loading, thread count |
| Tomcat Connector | Request rate, busy threads, max threads, connections |
| Tomcat Context | Active sessions, reload/redeploy state |
| JDBC pool | Active/idle/pending, acquire latency |
| Proxy | Backend connect/read latency, 5xx, retries, healthy nodes |
| Application | p95/p99, error rate, business SLO, queue depth |
| Disk/logging | Free space, diagnostic dump sizes, log write errors |
| Security | Service account/ACL drift, certificate expiry, JDK patch status |

Do not alert solely on "service = Running". The service can remain Running while `/orders/health` returns 503, the database pool is exhausted, or the Connector failed to bind the right address.

Correlate by service name, PID, Tomcat version, Java version, configuration revision, and instance identity to spot a node running divergent JVM flags.

## 54. Runbook: Service Running but HTTP Inaccessible

1. Check `Get-Service` and `Win32_Service.ProcessId`.
2. Read Tomcat startup/JULI logs to verify whether the Connector started.
3. Check which HTTP/HTTPS ports are actually bound.
4. Use `Get-NetTCPConnection` or authorized OS tools to view listeners.
5. Send a request to `127.0.0.1:port` if the Connector binds loopback.
6. Check `server.xml` in the right `CATALINA_BASE`.
7. Check Windows Firewall/Load Balancer routes.
8. Inspect application Context startup errors, Servlet/Jakarta dependencies, and DB/JNDI failures.
9. Check TLS protocols/certificates/keystores if using HTTPS.
10. Compare probe/URI/path against the WAR's actual context path.

Local observation example:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-CimInstance Win32_Service -Filter "Name='OrdersTomcat'" |
    Select-Object Name, State, ProcessId
```

If `OwningProcess` differs from Tomcat's `ProcessId`, another process may hold the port. Never disable the firewall or kill an unfamiliar service just to "free the port".

## 55. Runbook: Java/JVM Error Before Tomcat Writes Logs

If SCM start fails and `catalina.*.log` has no new lines:

1. Check Procrun wrapper stderr and logging path.
2. Check Windows Event Viewer Service Control Manager.
3. Identify the actual wrapper binary at `PathName`.
4. Verify `jvm.dll` exists and architecture matches.
5. Check Java version compatibility with the Tomcat release and flag syntax.
6. Check `--JvmOptions` or Java tab for duplicate/invalid flags.
7. Verify service account permissions on JDK/`bin`, `conf`, temp/logs.
8. Verify classpath/bootstrap JARs per installation.
9. If console testing is needed, run only on staging with matching paths and no port collision.
10. Roll back to the last known good JVM configuration and verify start/readiness.

Do not start by editing `server.xml` or redeploying the WAR here, because Tomcat may not have reached loading those files yet.

## 56. Runbook: Abnormal Java Heap/GC After Service Changes

Suppose after changing Maximum memory pool, the service runs but p99 latency spikes:

1. Confirm the new JVM PID and effective `MaxHeapSize`.
2. Read heap used/committed/max and GC logs/JFR if available.
3. Measure Windows process working set/private bytes and host paging.
4. Check worker thread counts, `maxThreads`/Executor, and JDBC pool waits.
5. Confirm traffic mix/caches/JIT warm-up match baseline.
6. Distinguish GC overhead, native memory pressure, and downstream latency.
7. If raising heap caused host paging, evaluate lowering heap or adding RAM headroom.
8. If p99 increased due to DB, do not keep tuning heap without evidence.
9. Roll back Java tab/flags and restart the node per maintenance plan if needed.
10. Document before/after: PID, Java version, heap, GC, p95/p99, service restarts.

Evaluate every setting within **total host and system capacity**, rather than optimizing one JVM by starving the OS or other services of RAM.

## 57. Lab 1: Installing a Dedicated Tomcat Windows Service

**Perform only on a lab/authorized Windows VM**; never alter production services.

1. Prepare a Tomcat Windows package with Procrun and a compatible JDK.
2. Unpack into `C:\Apps\Tomcat10` in the lab.
3. Create a separate `CATALINA_BASE` and folders `conf/logs/temp/work/webapps`.
4. Set up a lab service account with required permissions.
5. Review the distribution's `service.bat` and install `OrdersTomcat`.
6. Open Services MMC and record service name, display name, account/startup type.
7. Open `tomcat10w.exe //ES//OrdersTomcat`, inspecting the Java tab and JVM DLL.
8. Set a modest max heap for the lab machine and save the config.
9. Start the service; check PID, logs, HTTP Connector, and lab endpoint.
10. Stop the service; verify the port is released and the process exited.
11. When finished, remove **only that lab service**, leaving others untouched.

Take snapshots/backups before practicing so you can revert, and never install over an active Tomcat service.

## 58. Lab 2: `setenv.bat` vs. Procrun Configuration

1. Install a lab Tomcat service that starts cleanly.
2. Record effective Java version/heap via JMX/JDK tools.
3. Create or edit `setenv.bat` with an illustrative `CATALINA_OPTS`.
4. **Do not** assume the service reads this file; restart the service and re-measure heap.
5. Compare with running `catalina.bat run` in a separate lab terminal.
6. Stop the terminal instance to avoid Connector port conflicts.
7. Update the value via the **Procrun Java tab** or version-appropriate update mechanism.
8. Restart the service and verify the new `MaxHeapSize`.
9. Document which configuration path actually affected each launch mode.
10. Restore the baseline and remove test flags.

Objective: distinguish **script environment** from **registered service JVM configuration** through observation, not just theory.

## 59. Lab 3: Service Identity and NTFS ACLs

1. Create a least-privilege lab service account.
2. Configure the service to run under this account, ensuring Log on as a service rights.
3. Grant read/execute on `bin/lib/conf` and write on `logs/temp/work`.
4. Start the service and verify the HTTP endpoint works normally.
5. In an isolated lab, temporarily remove write permission on `temp` to observe the resulting error.
6. Read wrapper/JULI/OS logs; identify the denied file path and account.
7. Restore the proper ACL rather than granting Everyone Full Control.
8. Check read access to a test TLS truststore/keystore if present.
9. Reboot the lab VM and verify the service starts without an interactive login.
10. Document the required ACL matrix for deployment.

Never modify ACLs on production hosts or shared directories without review/backup.

## 60. Lab 4: Raising Heap and Collecting GC Logs on the Right JVM

1. Start the lab Tomcat service and record PID/effective Java version.
2. Record `HeapMemoryUsage.max` and current process Working Set.
3. Configure max heap via the Java tab, avoiding duplicate `-Xmx`.
4. Add valid GC logging for the JDK version, targeting a writable directory.
5. Restart the service and confirm the PID changed across stop/start.
6. Verify `MaxHeapSize`, Java version, and GC log creation.
7. Send bounded valid traffic and monitor GC/CPU/latency.
8. Compare max heap against Working Set and native overhead.
9. Remove or reset configs at the end of the lab.
10. Save the before/after comparison explaining why total headroom matters.

Never intentionally trigger OOM in shared environments.

## 61. Lab 5: Controlled Handling of Startup Failures

1. Snapshot/back up a healthy lab service.
2. Record PID, JDK path, Java options, and wrapper log path.
3. Add **one** unsupported JVM option to the **lab service**.
4. Attempt start and capture Windows Event Viewer/Procrun stderr.
5. Confirm Tomcat never reached Connector/Context stages when the JVM failed early.
6. Roll back the option, restart, and verify HTTP health.
7. Simulate a port bind conflict in the lab with authorization to observe a different failure layer.
8. Compare both outcomes: JVM option error vs. Tomcat Connector `BindException`.
9. Document a runbook distinguishing 1053/1067/port conflicts.
10. Clean up all test listeners/processes and restore baseline.

Never use a production service to simulate startup failures.

## 62. Lab 6: Canary JVM Upgrade for a Service

1. Prepare two approved, compatible Java runtimes on the Windows lab.
2. Run the Tomcat service on runtime A and record version/flags/health.
3. Check application dependencies/JDBC/TLS against runtime B.
4. Drain the service from a staging LB if present.
5. Stop the service and back up Procrun settings.
6. Switch the Java Virtual Machine path to runtime B without deleting required options.
7. Start the service and verify the actual JVM/runtime switched from A→B.
8. Test HTTP/HTTPS, servlet lifecycle, sessions, logging, metrics, and GC.
9. Practice rolling back to runtime A using the config snapshot.
10. Document prerequisites for multi-node production rollouts.

A newer Java version can alter GC ergonomics, cipher policies, charsets, and TLS provider behavior even when application code does not change.

## 63. Standard Procedure for Changing Production Service Java Settings

1. **Inventory:** Windows service name, binary path, wrapper/Tomcat/JDK versions, instance base, account.
2. **Baseline:** PID, health, service state, heap/JVM flags, GC, latency, and error rate.
3. **Backup:** save protected service/wrapper configuration, ACLs, and rollback steps.
4. **Risk analysis:** review Windows host memory budget, JVM compatibility, Java option syntax, and TLS/driver compatibility.
5. **Staging reproduction:** test with the exact same wrapper/service account and Java runtime.
6. **Canary:** pick one node, drain from LB, and wait.
7. **Apply:** update Java tab/Procrun service settings and record the change revision.
8. **Restart:** stop/start the right Windows service, avoiding accidental parallel Catalina instances.
9. **Verify:** new PID, real JVM, max heap, GC log, active Connector, URL/health.
10. **Observe:** p95/p99, GC, Windows memory, service recovery events, and JDBC pool.
11. **Rollout:** repeat node-by-node maintaining N-1 headroom; never restart the entire fleet at once.
12. **Rollback:** restore old snapshots/options if startup/metrics degrade.
13. **Document:** update runbooks and verify periodically after Windows reboots.
14. **Review:** track JDK/Tomcat patches and security update cadence.

**Changing Java runtime/heap almost always requires a JVM process restart.** Reloading a WAR does not swap the Java Virtual Machine already loaded by the service wrapper.

## 64. Production Checklist

- [ ] Clearly identify whether Tomcat runs as a Windows Service or via `catalina.bat`.
- [ ] Know that service name differs from display name and binary executable.
- [ ] Verify Procrun/Tomcat version and Java/JDK compatibility.
- [ ] Record `Win32_Service`: `StartName`, `PathName`, `ProcessId`, `StartMode`.
- [ ] Java Virtual Machine path/`jvm.dll` exists and architecture matches.
- [ ] Do not use terminal `java -version` to judge the service's JVM.
- [ ] Do not assume `setenv.bat`/`CATALINA_OPTS` affect a Procrun service.
- [ ] Maintain a single owner for `-Xms/-Xmx` and wrapper memory fields.
- [ ] Verified heap/GC/runtime flags **on the PID serving requests**.
- [ ] `CATALINA_HOME` and `CATALINA_BASE` are accurate without multi-instance contention.
- [ ] `conf/server.xml` matches the base and Connector ports do not collide.
- [ ] Service account has least privilege and Log on as a service right.
- [ ] ACLs grant read/execute for JDK/Tomcat and write for `logs`/`temp`/`work`/`diagnostics`.
- [ ] No reliance on mapped drives or relative paths from an admin terminal.
- [ ] JVM options do not leak secrets to logs; TLS trust/keystores protected.
- [ ] GC logs and heap dumps have disk quotas, file permissions, and retention.
- [ ] Windows SCM events, Procrun, JULI, and app logs are correlated.
- [ ] Readiness/health checks are distinct from SCM Running state.
- [ ] Remote JMX (if enabled) is secured; no public unauthenticated RMI.
- [ ] Monitoring covers CPU/Working Set/private bytes/threads/handles and JVM heap/GC.
- [ ] Alerts exist for service crashes/restarts, HTTP 5xx/p99, JDBC pool, and certificate expiry.
- [ ] Service Recovery does not trigger crash-loops; failure paths tested in lab.
- [ ] JVM/heap/flag changes follow staging → canary → rollout → rollback.
- [ ] Do not manually edit wrapper registry keys when official service editor/update tools exist.
- [ ] When upgrading JDK, check GC flags/TLS/drivers/Javax-Jakarta compatibility.
- [ ] Tested auto-start and permissions across a Windows reboot.
- [ ] Never use `taskkill /F` instead of graceful stop outside emergencies.
- [ ] Runbooks exist distinguishing JVM start errors, Connector bind errors, and app deployment errors.

## 65. Self-Check Questions

1. What distinct roles do Windows SCM and Procrun play when starting Tomcat?
2. Why can `sc.exe query` report Running while the app is still unready?
3. Are `JAVA_OPTS` and `CATALINA_OPTS` in `setenv.bat` automatically used by the service?
4. Why is `java -version` in a terminal insufficient to identify the service's Java?
5. How do service name and display name differ?
6. What roles do `tomcat10.exe` and `tomcat10w.exe` serve?
7. How does `service.bat install` differ from updating the Java tab of a registered service?
8. When does a `jvm.dll` architecture mismatch break startup?
9. Which two configuration styles do `--JvmMx` and `-Xmx` belong to?
10. Why should conflicting max heap settings in two places be avoided?
11. Does updating the Java tab immediately change heap size on a running JVM?
12. Which resources separate `CATALINA_BASE` from `CATALINA_HOME`?
13. What errors can occur if two services share a base directory?
14. If a service account lacks write access to `temp`, where do you look for clues?
15. When the JVM fails to load, why are Procrun logs more useful than JULI logs?
16. Are Windows errors 1053/1067 specific Java root causes?
17. Why might an interactive user's mapped drive be unavailable when the service runs?
18. What should be checked when JVM options cause a GC logging startup failure?
19. Why must `-Xmx` not be treated as the total RAM of the Tomcat process?
20. How do JMX and `jcmd` help confirm effective VM settings by PID?
21. When moving from Java 8 to a newer JDK, why check legacy GC flags?
22. Do Java truststore system properties automatically enable an inbound HTTPS Connector?
23. Why must heap dumps and `VM.system_properties` output be protected?
24. When a service restarts suddenly, how do you distinguish a config crash-loop from high load?
25. How do you determine that a service is Running while another process holds its port?
26. When multiple Windows services share a host, how should memory budgets be calculated?
27. Does service recovery replace session persistence, graceful draining, and HA?
28. Outline the steps to canary-upgrade a Java Virtual Machine path without restarting the entire cluster.
29. When should you roll back Java options instead of editing `server.xml`?
30. Why is post-reboot testing important for a Windows Service account and environment?

## 66. Conclusion

Tomcat running as a Windows Service has **two operational layers**: **SCM/Procrun** manages the service lifecycle, executable, account, and **persisted JVM configuration**, while **Tomcat** manages Connectors, Contexts, Servlets, JNDI, and Java web applications. Consequently, `JAVA_HOME`, `JAVA_OPTS`, `CATALINA_OPTS`, and `setenv.bat` in a terminal **are not proof** of an installed service's actual configuration. When changing Java versions, heap, or GC flags, start from the service name and Java tab/Procrun settings, then verify the **exact PID, JVM, and Connector** after restarting.

Production operation additionally requires **least-privilege accounts, NTFS ACLs, absolute paths, protected secrets/truststores, multi-layered logs, Windows/JVM/Tomcat monitoring, and readiness independent of SCM state**. When encountering errors 1053/1067, port conflicts, or OOM, investigate along the chain **SCM → Procrun → JVM → Tomcat Bootstrap → Connector → application** rather than guessing config edits. A reliable Windows service must survive reboots, support canary JVM updates, drain gracefully during maintenance, and roll back cleanly with evidence when a new version or parameter introduces errors.
