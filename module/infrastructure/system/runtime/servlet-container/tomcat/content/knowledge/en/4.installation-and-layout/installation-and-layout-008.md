# JAVA_OPTS and CATALINA_OPTS in Startup Scripts

When launching Apache Tomcat via standard scripts **catalina.sh** or **catalina.bat**, two environment variables—**JAVA_OPTS** and **CATALINA_OPTS**—are used to pass options to the JVM. Both can hold parameters such as **-Xmx**, **-Xms**, **-XX:...**, or **-Dproperty.name=value**, yet their command scopes differ.

The core rule is: **JAVA_OPTS applies to JVM invocations by the scripts in general; CATALINA_OPTS applies specifically to the JVM running Tomcat in start or run mode.** Because the `stop` command may also launch a separate JVM to send a shutdown request to Tomcat, server heap and GC options should normally go into `CATALINA_OPTS`. This separation prevents the short-lived shutdown process from allocating large memory pools intended only for the running server.

These two variables are conventions of Tomcat startup scripts, not standard variables automatically read by the JVM itself. How they take effect depends on the scripts and how the service actually launches Tomcat. Therefore, verify the active launcher before modifying configurations.

## 1. What Roles Do the Two Variables Play?

### JAVA_OPTS

`JAVA_OPTS` holds JVM options used by scripts across commands that invoke Java. Its scope is broader than just the serving Tomcat process and can include `start`, `run`, `stop`, and auxiliary commands depending on script version.

Options suitable here include:

- System properties needed consistently across script JVM invocations, such as **-Dfile.encoding=UTF-8** when the application and environment standardize on that encoding.
- Diagnostic options needed on related JVM commands as well.
- Runtime parameters genuinely required every time scripts launch Java.

Do not put large heap settings, GC logging, or performance flags meant strictly for the active server into `JAVA_OPTS` by default. When scripts execute `stop`, a control JVM may receive those same options even though it serves no traffic.

### CATALINA_OPTS

`CATALINA_OPTS` holds JVM options dedicated to the Tomcat server process. With standard scripts, this variable applies to `start` and `run` commands:

- **start:** launches Tomcat in the background per script mechanics.
- **run:** runs Tomcat in the foreground, keeping output attached to the terminal or invoking process supervisor.

This is normally where you place:

- Heap sizing flags such as **-Xms** and **-Xmx**.
- Garbage collector selection and GC logging options.
- JVM flags tailored for production workloads.
- System properties needed only while the server handles requests.

### Quick Comparison

| Criterion | JAVA_OPTS | CATALINA_OPTS |
|---|---|---|
| Target | Script JVM invocations in general | JVM running Tomcat server |
| start | Yes | Yes |
| run | Yes | Yes |
| stop | May apply to the shutdown control JVM | Not applied to `stop` in standard mechanism |
| Server heap and GC | Only if intentionally wanted for all script JVMs | Standard location |
| Properties needed by all Java commands | Suitable | Unsuitable if `stop` also needs that property |

Exact scoping for auxiliary commands can vary across Tomcat versions. Inspect **catalina.sh** or **catalina.bat** bundled with your running Tomcat version when checking whether a specific command reads a variable.

## 2. How Do Startup Scripts Use These Variables?

Standard scripts construct the Java invocation command and insert JVM flags before Tomcat's main class, typically **org.apache.catalina.startup.Bootstrap**. The general sequence looks like this:

~~~text
java
  [JAVA_OPTS]
  [CATALINA_OPTS - command-dependent]
  [system properties and classpath set by script]
  org.apache.catalina.startup.Bootstrap
  [Bootstrap arguments: start / stop / ...]
~~~

JVM flags such as **-Xmx2g**, **-XX:+UseG1GC**, and **-Dapp.mode=production** must appear in the JVM options section—that is, before the main class name. Arguments appearing after **Bootstrap** are passed to the Java program itself and are no longer interpreted as JVM options.

When invoking:

~~~bash
bin/catalina.sh start
~~~

the script launches the Tomcat JVM and applies both `JAVA_OPTS` and `CATALINA_OPTS` according to `start` command mechanics.

When invoking:

~~~bash
bin/catalina.sh run
~~~

Tomcat runs in the foreground. This is common in container runtimes or when systemd supervises the process directly. Runtime options from both variables still apply via the script.

When invoking:

~~~bash
bin/catalina.sh stop
~~~

the script may spawn a short-lived JVM to connect to Tomcat and send a shutdown signal. `JAVA_OPTS` may be passed to this JVM; `CATALINA_OPTS` is reserved for the server JVM and is not applied to `stop` under standard behavior. This is why server heap sizing belongs in `CATALINA_OPTS`.

**startup.sh** and **shutdown.sh** are typically wrappers invoking **catalina.sh** with `start` and `stop`. During diagnostics, trace the actual command executed rather than judging solely by wrapper names.

## 3. Where to Set Variables with `setenv.sh` and `setenv.bat`?

Do not edit **catalina.sh** or **catalina.bat** directly to add environment-specific configurations. Tomcat supports a **setenv** file to keep customizations separate from distribution scripts.

In setups with a separate `CATALINA_BASE`, the prioritized location is usually:

~~~text
$CATALINA_BASE/bin/setenv.sh       (Linux / Unix)
%CATALINA_BASE%\bin\setenv.bat     (Windows)
~~~

If the file does not exist in `CATALINA_BASE/bin`, the script may look for the corresponding file under `CATALINA_HOME/bin`. Normally only the file found according to script precedence is loaded; do not assume the two files are automatically merged.

`CATALINA_HOME` is the Tomcat binary installation directory. `CATALINA_BASE` is an instance's configuration and data directory. When multiple instances share one binary installation, placing `setenv` inside each `CATALINA_BASE/bin` gives every instance independent JVM settings.

### Linux / Unix Example

Create `setenv.sh` at `CATALINA_BASE/bin/setenv.sh`:

~~~bash
#!/bin/sh

# Properties shared across script JVM invocations.
JAVA_OPTS="$JAVA_OPTS -Dfile.encoding=UTF-8"

# Options dedicated to the JVM running Tomcat.
CATALINA_OPTS="$CATALINA_OPTS -Xms1g -Xmx2g"
CATALINA_OPTS="$CATALINA_OPTS -XX:+UseG1GC"
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*:file=$CATALINA_BASE/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"

export JAVA_OPTS
export CATALINA_OPTS
~~~

The values `1g` and `2g` are only examples showing argument syntax. Choose heap sizes based on workload, actual RAM limits, container/cgroup limits, and memory headroom needed for metaspace, thread stacks, direct buffers, native libraries, and the OS. The log directory must exist and the Tomcat runtime account must have write permission.

The shell script sources `setenv.sh` into the launcher process's environment. Keep syntax compatible with the shell used by `catalina.sh`, grant appropriate read permissions to the service account, and avoid relying on variables defined only in one user's interactive terminal.

### Windows Example

Create `setenv.bat` at `CATALINA_BASE\bin\setenv.bat`:

~~~bat
@echo off

rem Properties shared across script JVM invocations.
set "JAVA_OPTS=%JAVA_OPTS% -Dfile.encoding=UTF-8"

rem Options dedicated to the JVM running Tomcat.
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms1g -Xmx2g"
set "CATALINA_OPTS=%CATALINA_OPTS% -XX:+UseG1GC"
~~~

Using `set "NAME=value"` prevents trailing whitespace from entering the variable value. The batch file is loaded into the calling script's environment; changes do not automatically become persistent Windows environment variables.

If using paths or property values containing spaces, check how the batch script and Java launcher handle quoting. Simple space-separated concatenation works for options without spaces; do not wrap the entire `JAVA_OPTS` or `CATALINA_OPTS` string in quotes, or the JVM may misinterpret it as a single argument.

## 4. Choosing a Variable by Parameter Type

Classify parameters by asking: is this option needed for every JVM spawned by the scripts, or only for the JVM serving Tomcat?

| Option Type | Example | Typical Location | Rationale |
|---|---|---|---|
| Server heap | `-Xms1g -Xmx2g` | `CATALINA_OPTS` | `stop` JVM does not need server heap |
| Garbage collector | `-XX:+UseG1GC` | `CATALINA_OPTS` | Tuning the serving runtime |
| GC logs | `-Xlog:gc*:file=...` | `CATALINA_OPTS` | Only need to observe the server JVM |
| Shared property | `-Dfile.encoding=UTF-8` | `JAVA_OPTS` if auxiliary commands also need it; otherwise `CATALINA_OPTS` | Scope depends on actual usage |
| Server debugging | `-agentlib:jdwp=...` | `CATALINA_OPTS` | Applies only to Tomcat JVM and enabled only under control |
| Classpath or main class | `-classpath ... / Bootstrap` | Managed by scripts | Not something to manually append to these variables |

A `-D` option does not automatically belong in `JAVA_OPTS`. For instance, `-Dapp.profile=production` applies only while Tomcat is serving and can reside in `CATALINA_OPTS`. Conversely, if an administrative JVM command from the script also needs a property, verify whether that command reads `JAVA_OPTS`.

### Why Not Put `-Xmx` in `JAVA_OPTS`?

Suppose Tomcat needs a maximum heap of 4 GB:

~~~bash
JAVA_OPTS="-Xms2g -Xmx4g"
~~~

When the script runs `stop`, the shutdown control JVM may also receive `-Xms2g -Xmx4g`. That short-lived JVM does not need a large heap, yet the configuration can increase memory pressure while the main Tomcat server is still running.

A cleaner split:

~~~bash
JAVA_OPTS="-Dfile.encoding=UTF-8"
CATALINA_OPTS="-Xms2g -Xmx4g"
~~~

If `file.encoding` is only required by the running application, it can reside in `CATALINA_OPTS` instead of `JAVA_OPTS`. The example above merely illustrates a hypothetical property needed across script Java commands.

## 5. Common JVM Options

### 5.1. Heap Sizing

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xms1g -Xmx2g"
~~~

- **-Xms:** initial heap requested by the JVM.
- **-Xmx:** maximum heap limit.

Heap is not the entirety of a Java process's memory. Beyond heap, Tomcat uses metaspace, thread stacks, direct buffers, code cache, and native memory. Therefore, never set `-Xmx` equal to the entire host or container RAM limit.

Setting `-Xms` equal to `-Xmx` can suit workloads requiring stable heap allocation, though it is not mandatory. Base the choice on heap utilization metrics, GC behavior, startup time, memory limits, and environment elasticity.

### 5.2. Garbage Collector

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -XX:+UseG1GC"
~~~

G1 GC is the default on many modern server JDK builds, yet you should not assume every JDK version shares identical defaults or characteristics. Before forcing a collector, check your running JDK, workload, and GC logs. Switching collectors can improve one workload profile while degrading latency or throughput on another.

### 5.3. GC Logging on Modern JDKs

On JDKs using unified logging, for example:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -Xlog:gc*:file=$CATALINA_BASE/logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M"
~~~

This option writes GC logs and rotates them by file count and size. Unified logging syntax applies to modern JDKs; older JDKs configure GC logging differently. Verify your Java version before copying options, and ensure the target directory is writable with an appropriate retention policy.

### 5.4. Remote Debugging

An example JDWP syntax:

~~~bash
CATALINA_OPTS="$CATALINA_OPTS -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:5005"
~~~

This illustrates attaching a debugger to the JVM. A debug port can allow process control and access to in-memory data; never expose it on untrusted networks. Enable only when needed, restrict bind addresses, and disable once investigation finishes.

## 6. How to Verify Options Took Effect

The mere existence of `setenv.sh` or `setenv.bat` does not prove the live Tomcat process received those options. Identify the exact process and inspect its command line or JVM state.

### Linux / Unix

Find the Tomcat process:

~~~bash
ps -efww | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

If using a JDK with `jcmd` and permission to attach to the JVM:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
~~~

`VM.command_line` displays the JVM command line; `VM.flags` reports active JVM flags including heap values. Replace `<pid>` with the real process ID. Attach tools may be restricted by process owner, namespaces, containers, or security policies.

### Windows

Retrieve the Java process command line via PowerShell:

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = 1234" |
    Select-Object -ExpandProperty CommandLine
~~~

Replace `1234` with the Tomcat process PID. If JDK tools and permissions allow, `jcmd <pid> VM.command_line` and `jcmd <pid> VM.flags` work similarly to Linux.

Do not share raw command lines or full system properties publicly if they might contain secrets, tokens, or connection details. Sensitive application properties sometimes appear inside `-D` arguments.

### Checking per Command

If you suspect `stop` is receiving heap options, observe both the Tomcat process and the short-lived shutdown JVM during shutdown. When using systemd or a service wrapper, inspect the real process command line and service config instead of merely checking variables in a terminal.

## 7. When Running Tomcat as a Service

Not every deployment launches Tomcat via `catalina.sh` or `catalina.bat`. This matters greatly when configuring JVM options.

### systemd on Linux

A service may invoke `catalina.sh run` directly, for example:

~~~ini
[Service]
Type=simple
User=tomcat
Group=tomcat
Environment="CATALINA_HOME=/opt/tomcat"
Environment="CATALINA_BASE=/srv/tomcat"
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure
~~~

With this script invocation, `setenv.sh` can be sourced per `catalina.sh` mechanics. If the service uses `EnvironmentFile`, variables can reside in an environment file passed into the script. Inspect the actual unit, drop-in overrides, and service user's file permissions.

Another unit might invoke `java` directly, use a Linux distribution's packaged script, or use a custom wrapper. In those cases, `JAVA_OPTS`/`CATALINA_OPTS` take effect only if that launcher explicitly reads and passes them. Never assume the JVM understands these two variables natively.

### Windows Service

Tomcat on Windows may run through a service wrapper such as Apache Commons Daemon (`procrun`). In this setup, JVM options are typically stored in the Windows service's configuration rather than read from `catalina.bat`'s `setenv.bat`.

Verify how the service was installed and configured: service executable, wrapper, JVM path, Java options, and startup parameters. When the service is managed via wrapper configuration tools, update options where the wrapper reads them. Running `catalina.bat run` in a terminal may pick up different settings than the active service.

### Containers and Orchestration

In Docker or Kubernetes, an entrypoint might call `catalina.sh run`, allowing `setenv.sh` to be used. Other images might run custom scripts or configure JVM options via image-specific environment variables. Read the entrypoint/`CMD` and image documentation for your deployment.

Do not size heap solely from node RAM. Account for container memory limits, native memory, sidecars, and co-located processes. When running JVMs in containers, verify the JDK honors cgroup memory limits and corresponding container support flags.

## 8. Common Configuration Mistakes

**Putting heap in `JAVA_OPTS`.** The `stop` JVM may also allocate that heap, creating unnecessary memory pressure. Move server runtime flags to `CATALINA_OPTS`.

**Editing the wrong `setenv` file.** An instance with a separate `CATALINA_BASE` typically prioritizes `CATALINA_BASE/bin/setenv`. Editing under `CATALINA_HOME/bin` may leave the active instance unaffected.

**Assuming environment variables automatically apply to the JVM.** `JAVA_OPTS` and `CATALINA_OPTS` work only when the launcher reads them. Invoking `java` directly ignores these variables.

**Terminal works but service ignores configuration.** Terminals may have different environment variables, users, working directories, and Java installations than the service manager. Inspect the service's actual launcher and environment.

**Overwriting existing values.** Upstream scripts or environments may already define needed options. When appending, consider extending the existing variable rather than overwriting it wholesale.

**Defining the same option multiple times.** Duplicate `-Xmx`, GC collector, or `-D` entries create ambiguity and order dependence. Maintain one clear configuration source and remove stale flags.

**Improper quoting.** Scripts typically expand variables as whitespace-delimited argument lists. Values containing spaces can split into multiple arguments if mishandled. Prefer space-free values or test quoting against the exact shell and script version.

**Using JDK-incompatible options.** For example, unified GC logging exists only on modern JDKs; older JVM flags have been removed or changed. Verify `java -version` and validate flags against the exact runtime before production rollout.

**Storing secrets in `-D` flags.** JVM command lines can be inspected by users or tools with sufficient privileges. Never use `JAVA_OPTS` or `CATALINA_OPTS` as storage for passwords or tokens.

## 9. Safe Configuration Workflow

1. Identify Tomcat version, JDK, `CATALINA_HOME`, `CATALINA_BASE`, and actual launch command.
2. Decide whether an option belongs to all script JVM commands or only the Tomcat server JVM.
3. Put shared options in `JAVA_OPTS`; put heap, GC, and server runtime flags in `CATALINA_OPTS`.
4. With standard scripts, use the instance-appropriate `setenv.sh` or `setenv.bat`.
5. When running under systemd, Windows Service, or container entrypoints, confirm the launcher reads that file/variable.
6. Check shell/batch syntax, file read permissions, log write permissions, and JDK compatibility.
7. Launch in a test environment or via approved rollout procedures.
8. Use `jcmd`, process command line inspection, or service tools to verify the real JVM received the options.
9. Check startup logs, heap, GC, and normal Tomcat shutdown behavior.
10. Document the config source and owner so future changes do not introduce duplicate options.

## Conclusion

Both `JAVA_OPTS` and `CATALINA_OPTS` pass JVM arguments through Tomcat startup scripts, but their scopes differ. `JAVA_OPTS` covers general JVM invocations made by scripts, whereas `CATALINA_OPTS` targets the Tomcat JVM in `start` or `run` mode. Because `stop` may launch a separate JVM, server heap and GC flags should normally reside in `CATALINA_OPTS`. Configure them via `setenv.sh`/`setenv.bat` in the right `CATALINA_BASE`, confirm the service actually uses that launcher, and inspect the running JVM's command line before concluding settings are active.
