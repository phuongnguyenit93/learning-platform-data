# Reading Command Line, Effective Flags, System Properties, and Runtime State

When a Java application runs with the wrong configuration, looking only at configuration files or deployment commands is not enough to conclude what values the JVM is actually using. Depending on how it was launched, parameters can come from the Java launcher, environment variables, scripts/container entrypoints, system properties, argument files, or the JVM's ergonomics mechanism. Some values can even be changed while the process is running.

Four layers of information must be distinguished:

1. **Launch command line:** the commands and parameters used to create the Java process.
2. **VM flags:** options controlling the JVM such as heap size, GC, JIT, threads, and logging.
3. **System properties:** key/value pairs that the application reads via System.getProperty().
4. **Effective runtime state:** the values the JVM is actually using after applying defaults, ergonomics, container limits, and changes permitted at runtime.

For example, a manifest might declare Xmx, yet the entrypoint passes a different Xmx. An environment variable might inject a VM option that the operator does not see in the script. The JVM may also choose heap size or GC worker count automatically based on observed resources. Therefore, diagnosis needs to read directly from the running process itself.

This lesson belongs to the **Diagnostic Tools** chapter of module RUNTIME_JVM_RUNTIME. Its content focuses on reading the command line, verifying VM flags and system properties, and observing runtime state using JDK APIs and tools.

## 1. Configuration Model of a Java Process

### 1.1 Input Layers

A Java process can receive configuration from multiple places:

~~~text
Deployment / shell / container entrypoint
              |
              +---- Java launcher arguments
              |
              +---- Environment-injected options
              |
              +---- Argument files (@file)
              |
              v
        Java launcher
              |
              +---- VM options and flags
              +---- Main class / -jar
              +---- Application arguments
              |
              v
             JVM
              |
              +---- Defaults and ergonomics
              +---- Container / OS resource detection
              +---- Runtime-manageable flag changes
              |
              v
        Running application
              |
              +---- System properties
              +---- RuntimeMXBean / Management APIs
              +---- Application configuration
~~~

Not every configuration setting is a VM flag. For example:

- Xmx is a VM option controlling the heap limit.
- Dapp.mode=prod is a system property supplied at startup.
- PORT=8080 may be an environment variable read directly by the application.
- A MainClass arg such as --tenant=blue is an application argument.
- The actual GC worker count may be a value selected by the JVM via ergonomics.

### 1.2 Launcher Command Order Is Explicit

Common syntax:

~~~bash
java [options] <mainclass> [args...]
java [options] -jar <jarfile> [args...]
~~~

Options intended for the JVM appear before the class name or before -jar. Everything after the main class or JAR name is passed to the main method as application arguments.

Example:

~~~bash
java -Xms512m -Xmx2g -Dapp.mode=prod -jar service.jar --port=8080
~~~

In the example:

- Xms512m and Xmx2g are VM options.
- Dapp.mode=prod is a system property.
- service.jar is the artifact being executed.
- --port=8080 is an application argument.

The application can read application arguments from main's String[] parameter, while system properties are read via System.getProperty().

### 1.3 Misplacing Options

~~~bash
java -jar service.jar -Xmx2g
~~~

In this syntax, Xmx2g appears after the JAR name, so it is passed to the application as an application argument. The JVM does not treat it as a heap option. Place VM options before -jar:

~~~bash
java -Xmx2g -jar service.jar
~~~

When diagnosing, always check both the parameter order and how scripts construct the final command line.

## 2. Sources That Can Inject Additional VM Options

### 2.1 JAVA_TOOL_OPTIONS

The environment variable JAVA_TOOL_OPTIONS can supply additional options to the VM when the JVM is created. Example:

~~~bash
JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=70 -Dregion=ap-southeast-1"
~~~

The contents of this variable are recognized by the JVM during VM initialization; the JVM typically prints a message indicating the variable was picked up. How environment variables are passed and quoted depends on the shell or operating system.

Because this variable can affect the process even when the script does not show the option, inspect the process/container environment whenever actual configuration differs from expectations.

### 2.2 JDK_JAVA_OPTIONS

Modern Java launchers support JDK_JAVA_OPTIONS to prepend options to the launcher command line. Example:

~~~bash
JDK_JAVA_OPTIONS="-Xlog:gc -Dapp.profile=container"
~~~

The launcher typically prints a notice that JDK_JAVA_OPTIONS was used. Syntax and permitted options follow the launcher's rules. Check the documentation for the exact JDK when using it in deployment.

### 2.3 _JAVA_OPTIONS

Some HotSpot builds recognize the _JAVA_OPTIONS variable as an implementation-specific option injection mechanism. This is not a portable interface guaranteed by every JVM vendor. If it appears in the environment, record it when tracking down why a flag has an unexpected value.

Avoid using multiple environment injection mechanisms at once without good reason. They make configuration harder to observe and easily produce duplicate options.

### 2.4 Argument Files

The Java launcher supports argument files with `@filename` syntax on modern JDKs. Example:

~~~text
# jvm.args
-Xms512m
-Xmx2g
-Dapp.mode=prod
-Xlog:gc*:file=gc.log:time,uptime
~~~

Run:

~~~bash
java @jvm.args -jar service.jar
~~~

Argument files help manage long command lines, but you must inspect the actual file inside the image/container and the path used by the entrypoint. A file on a developer's machine does not prove the file in production is identical.

### 2.5 Scripts, Orchestrators, and Wrappers

The actual command can be constructed by:

- Shell scripts.
- Docker ENTRYPOINT/CMD.
- Kubernetes command/args.
- systemd units.
- Service wrappers.
- Build tools or application server launchers.

Do not read only the Dockerfile or deployment YAML and draw conclusions. Inspect the running process's command line because the entrypoint may append environment variables or argument files.

## 3. Distinguishing VM Options from Application Arguments

| Form | Example | How Read |
|---|---|---|
| Heap option | -Xmx2g | JVM flag/option |
| GC option | -XX:+UseG1GC | JVM flag |
| Diagnostic logging | -Xlog:gc | JVM option |
| System property | -Dapp.mode=prod | System.getProperty("app.mode") |
| Main class | com.example.Main | Launcher target |
| JAR target | -jar service.jar | Launcher target |
| Application argument | --port=8080 | String[] args in main |
| Environment variable | PORT=8080 | System.getenv("PORT") |

Values with similar names can still belong to different layers. For example, PORT in the environment does not automatically become the system property `port`. The application must read from the right source or map it explicitly.

## 4. VM Flags: Initial, Default, Ergonomic, and Effective

### 4.1 A Flag Can Have Multiple Value Sources

A VM flag can receive its value from:

- Defaults defined in the JVM build.
- Ergonomics chosen by the JVM based on heap, CPU, or environment.
- Explicit options on the command line.
- Environment-injected options.
- Runtime changes via a management interface if the flag allows it.

Therefore, distinguish:

| Concept | Meaning |
|---|---|
| Initial/default value | Initial value defined by the JVM before applying configuration choices. |
| Explicit value | Value passed by the operator via an option. |
| Ergonomic value | Value selected automatically by the JVM based on environment and heuristics. |
| Current/effective value | Value in effect at the time of observation. |
| Writable flag | Flag that the runtime allows changing while running. |

Not every flag can be changed dynamically. Many flags are read only at startup or can only be changed under special conditions.

### 4.2 Why Must You Check the Effective Value?

Suppose a deployment does not pass Xmx. The JVM can pick a max heap based on the detected memory limit. If the container limit changes, heap ergonomics can differ between two environments even when the command line is identical.

Similarly, the number of GC workers, compiler threads, or parallelism may be selected based on the number of processors the JVM detects. The effective value may not appear as an explicit option in any script.

### 4.3 Avoid Inferring from a Single Configuration Source

Do not conclude:

- Not seeing Xmx in the script means the heap has no limit.
- Seeing Xmx in the manifest means the JVM is definitely using that value.
- System.getProperty() having a value means a VM flag with the same name has that value.
- RuntimeMXBean input arguments contain every effective value.
- An option written in the environment is always applied successfully by the launcher.

Cross-check the command line, effective flags, system properties, and runtime metrics.

## 5. Inspecting a Process's Command Line

### 5.1 jcmd

`jcmd` is a JDK tool for sending diagnostic commands to a running JVM. First list the JVMs to which the current user can attach:

~~~bash
jcmd -l
~~~

Then read the command line:

~~~bash
jcmd <pid> VM.command_line
~~~

This command displays the command line and launcher information recorded by the JVM. Exact output varies by JDK.

### 5.2 Inspecting Active Flags

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

`VM.flags` displays the VM flags currently in use; the `-all` form can display additional flag information. Capabilities and format depend on the JDK. This is one of the most useful ways to view effective values directly from the JVM itself.

### 5.3 Inspecting System Properties

~~~bash
jcmd <pid> VM.system_properties
~~~

This command prints the system properties published by the JVM. Output may contain paths, usernames, endpoints, or sensitive values if the application stores them in properties. Restrict access and do not post raw output to public ticket/log systems.

### 5.4 Inspecting VM Version and Uptime

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.uptime
jcmd <pid> VM.info
~~~

These commands help verify the running runtime, uptime, and additional VM information. `VM.info` is often useful when you need heap configuration, collector, container, or build details, though output depends on the implementation.

### 5.5 Attach Permissions

`jcmd` typically requires running as the same user/with appropriate permissions for the JVM process. In containers, PID namespaces can make the PID seen from the host differ from the PID inside the container. Some environments disable the attach mechanism or lack JDK tools in the runtime image.

If attach fails:

- Verify the PID in the right namespace.
- Check user and access permissions.
- Verify the process supports attach.
- Check for attach-disabling configurations if any.
- Use tools from a compatible JDK in the same environment.

Do not treat an attach failure as proof that the JVM is dead or the command line does not exist.

## 6. jinfo and Related Tools

### 6.1 jinfo

`jinfo` can display system properties and VM flags of a running process:

~~~bash
jinfo -flags <pid>
jinfo -sysprops <pid>
~~~

On modern JDKs, `jcmd` is generally preferred for diagnostic commands. `jinfo` can still be useful in specific environments/JDKs, but capabilities and behavior vary by version.

### 6.2 jps

~~~bash
jps -lv
~~~

`jps` lists observable JVM processes along with some main class/argument information. Results can be restricted by user, container namespace, attach policy, and how the process was launched.

### 6.3 ps and Operating System Tools

On Linux:

~~~bash
ps -p <pid> -o pid,ppid,user,args
tr '\0' ' ' < /proc/<pid>/cmdline
~~~

On Windows you can use PowerShell or Process Explorer to view a process's command line. The OS command line is useful for verifying how the process was created, but it does not replace `VM.flags` because the JVM may choose additional ergonomic values or receive runtime changes.

Note: command lines may contain secrets. Redact tokens/passwords before sharing.

## 7. PrintFlagsInitial, PrintFlagsFinal, and PrintCommandLineFlags

### 7.1 PrintFlagsInitial

~~~bash
java -XX:+PrintFlagsInitial -version
~~~

This command prints the initial values of VM flags according to the runtime. It is useful for understanding the defaults of the build/JDK being tested.

### 7.2 PrintFlagsFinal

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

`PrintFlagsFinal` prints flag values after the JVM applies startup selections and ergonomics. Output typically includes flag name, type, value, attributes, and flag origin/category in HotSpot format.

This is a snapshot during JVM startup, not a dynamic query against another running process. If a writable flag was changed after startup, use `jcmd VM.flags -all` or the management API to view the current value.

### 7.3 PrintCommandLineFlags

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

This flag prints the VM flags selected/emitted during startup, often useful for seeing certain ergonomic decisions. It does not replace a full list of current flags.

### 7.4 Comparing Outputs

| Tool | Answers |
|---|---|
| PrintFlagsInitial | What initial values does the JVM start with? |
| PrintFlagsFinal | After startup/ergonomics, what values do flags have? |
| PrintCommandLineFlags | Which flags were printed as startup selections? |
| jcmd VM.flags -all | Which flags and values does the running process currently have? |
| HotSpotDiagnosticMXBean | Can VM options and origin/writable metadata be read inside the process? |

Not all flags have the same format or level of detail across all vendors. Always record JDK vendor/version when saving results.

## 8. System Properties

### 8.1 What Is a System Property?

A system property is a key/value pair in the Java environment that can be passed at startup via `-D` or updated by the application inside the process.

Example:

~~~bash
java -Dapp.env=prod -Dapp.region=ap-southeast-1 -jar service.jar
~~~

Reading in Java:

~~~java
String environment = System.getProperty("app.env");
String region = System.getProperty("app.region", "local");
~~~

### 8.2 Common Properties

| Property | Meaning |
|---|---|
| java.version | Java runtime version. |
| java.vendor | Runtime vendor. |
| java.home | Java runtime directory. |
| java.vm.name | VM name. |
| os.name | Operating system name. |
| os.arch | System architecture as reported by the runtime. |
| user.dir | Working directory of the process. |
| user.name | User name reported by the runtime. |
| file.separator | Path separator character. |
| path.separator | Path-list separator character. |
| line.separator | Runtime line separator. |
| java.library.path | Native library search path per JVM mechanism. |

Some properties depend on JDK, OS, or startup configuration. Do not hardcode assumptions that every property has the same value on every machine.

### 8.3 System.getProperties()

~~~java
Properties properties = System.getProperties();
properties.forEach((key, value) ->
        System.out.println(key + "=" + value));
~~~

The property list can be long and may contain sensitive information added by the application. Do not print all properties into production logs without filtering.

### 8.4 System.setProperty()

~~~java
System.setProperty("app.feature.enabled", "true");
~~~

`System.setProperty` modifies a property in the current process. It does not:

- Change the process's environment variables.
- Modify the original command line.
- Automatically change a VM flag with the same name.
- Automatically update configurations previously read and cached by frameworks.
- Automatically re-apply any JVM startup configuration.

A library might read a property only once during class initialization. Changing the property afterward does not necessarily change the library's behavior.

### 8.5 Environment Variables Differ from System Properties

Reading environment:

~~~java
String port = System.getenv("PORT");
~~~

Reading system property:

~~~java
String portProperty = System.getProperty("server.port");
~~~

Environment variables are inherited from the parent process and are not modified by `System.setProperty`. System properties belong to the Java process and can be modified at runtime if code has permission.

## 9. RuntimeMXBean and ManagementFactory

### 9.1 RuntimeMXBean

`RuntimeMXBean` provides information about the running runtime:

- VM name, vendor, and version.
- Runtime name and process identifier in implementation-defined format.
- Uptime.
- Input arguments passed to the VM.
- System properties published by the MXBean.
- Boot class path on supported runtimes.

Example:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

System.out.println("vmName=" + runtime.getVmName());
System.out.println("vmVendor=" + runtime.getVmVendor());
System.out.println("vmVersion=" + runtime.getVmVersion());
System.out.println("uptimeMs=" + runtime.getUptime());
System.out.println("runtimeName=" + runtime.getName());
System.out.println("inputArguments=" + runtime.getInputArguments());
~~~

### 9.2 Input Arguments Are Not the Entire Effective Configuration

`getInputArguments()` returns the input arguments passed to the VM from the runtime's perspective. It is not a complete list of all effective flag values:

- It does not necessarily list flags chosen automatically by the JVM via ergonomics.
- It does not reflect all runtime changes made after startup.
- It does not include application arguments of `main()`.
- It does not include all system properties.

To verify current flags, use `jcmd VM.flags -all` or `HotSpotDiagnosticMXBean` when appropriate.

### 9.3 Runtime Name and PID

`RuntimeMXBean.getName()` often has a format containing the PID and other info, but the format is not a portable contract for parsing the PID. Java 9+ provides `ProcessHandle`:

~~~java
long pid = ProcessHandle.current().pid();
System.out.println("pid=" + pid);
~~~

`ProcessHandle.Info` can provide `command`, `commandLine`, `arguments`, and `startInstant` as `Optional`. Fields may not be provided by the OS or may be restricted by permissions; do not assume all fields are always present.

## 10. Reading VM Options via HotSpotDiagnosticMXBean

### 10.1 HotSpot-Specific API

`HotSpotDiagnosticMXBean` belongs to HotSpot's specific management API, not a portable API across all JVM implementations. It allows querying certain VM options and related metadata.

~~~java
import com.sun.management.HotSpotDiagnosticMXBean;
import java.lang.management.ManagementFactory;
import com.sun.management.VMOption;

HotSpotDiagnosticMXBean bean =
        ManagementFactory.getPlatformMXBean(HotSpotDiagnosticMXBean.class);

if (bean != null) {
    VMOption option = bean.getVMOption("MaxHeapSize");
    System.out.println("name=" + option.getName());
    System.out.println("value=" + option.getValue());
    System.out.println("origin=" + option.getOrigin());
    System.out.println("writeable=" + option.isWriteable());
}
~~~

API and module availability depend on the JDK; on modular JDKs, the application needs module `jdk.management` present. Flag names must match the exact name published by HotSpot—for example, `MaxHeapSize` may correspond to `Xmx` ergonomics.

### 10.2 Origin and Writeable

`VMOption` can indicate the origin of the value, such as default, ergonomic, command line, or management depending on the runtime. It also indicates whether the option can be changed via management.

Origin is helpful when determining why a value differs from expectations. However, categorization and enum values depend on the API/JDK. Do not assume a flag is writable simply because it is readable.

### 10.3 Reading Important Flags

You can create an internal diagnostic endpoint that reads only necessary flags:

- MaxHeapSize.
- InitialHeapSize.
- UseG1GC or collector-related flags.
- ActiveProcessorCount.
- MaxDirectMemorySize.

Do not expose this endpoint to untrusted users. VM information can reveal infrastructure configuration.

## 11. Runtime Resource Snapshot

### 11.1 Heap Metrics from Runtime

~~~java
Runtime runtime = Runtime.getRuntime();

long maxHeap = runtime.maxMemory();
long committedHeap = runtime.totalMemory();
long freeInCommitted = runtime.freeMemory();
long usedInCommitted = committedHeap - freeInCommitted;

System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        usedInCommitted, committedHeap, maxHeap);
~~~

These values describe the heap as reported by the JVM:

- maxMemory: maximum heap the JVM can use under current configuration.
- totalMemory: heap currently allocated/committed at measurement time.
- freeMemory: free portion within the committed heap.
- used: committed minus free.

They are not RSS, not total native memory, and do not cover all memory of the process.

### 11.2 MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
System.out.println("heap=" + memory.getHeapMemoryUsage());
System.out.println("nonHeap=" + memory.getNonHeapMemoryUsage());
~~~

`MemoryMXBean` provides usage for heap and non-heap across managed pools/runtime areas. Non-heap does not fully represent all native allocations; direct buffers, native libraries, and OS mappings require separate metrics.

### 11.3 MemoryPoolMXBean

~~~java
ManagementFactory.getMemoryPoolMXBeans().forEach(pool ->
        System.out.printf("%s: %s%n",
                pool.getName(), pool.getUsage()));
~~~

Memory pool names depend on the collector and JDK. G1 may publish different pools from other collectors. Do not hardcode pool names as a stable API if the application needs to run on multiple collectors.

### 11.4 BufferPoolMXBean

~~~java
ManagementFactory.getPlatformMXBeans(
        java.lang.management.BufferPoolMXBean.class)
    .forEach(pool -> System.out.printf(
            "%s count=%d capacity=%d used=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()));
~~~

Direct and mapped pools can be published. These metrics are useful for tracking NIO buffers, but they are not the process's total native memory.

### 11.5 CPU and Thread Snapshot

~~~java
int processors = Runtime.getRuntime().availableProcessors();
int liveThreads = ManagementFactory.getThreadMXBean().getThreadCount();
long peakThreads = ManagementFactory.getThreadMXBean().getPeakThreadCount();

System.out.println("availableProcessors=" + processors);
System.out.println("liveThreads=" + liveThreads);
System.out.println("peakThreads=" + peakThreads);
~~~

`availableProcessors` is the number of processors the JVM considers available, not CPU utilization. `ThreadMXBean` counts JVM threads according to API semantics; it does not replace OS process/thread counts or PID cgroup metrics.

## 12. Controlled Runtime Changes

### 12.1 Not Every Flag Is Writable

Some VM options can be changed while the JVM is running; many others take effect only at startup. `HotSpotDiagnosticMXBean` can indicate `isWriteable()` for supported options.

You cannot arbitrarily change `Xmx` across all JVM versions after the process is running. Heap limit changes usually have to be decided at launch. Certain diagnostic flags can be toggled at runtime if the JVM permits.

### 12.2 jcmd VM.set_flag

On HotSpot, some versions support the diagnostic command:

~~~bash
jcmd <pid> VM.set_flag <flag_name> <value>
~~~

For example, a supported diagnostic flag can be enabled during an investigation. Syntax, permissions, and the flag list can vary by JDK. Check:

~~~bash
jcmd <pid> help VM.set_flag
jcmd <pid> VM.flags -all
~~~

Only change a flag after confirming it is writable, understanding its impact, and having a rollback plan. Some changes can increase overhead or generate large log volumes.

### 12.3 System.setProperty Is Not Equivalent to Changing a VM Flag

~~~java
System.setProperty("MaxHeapSize", "4g");
~~~

This command only sets a system property named `MaxHeapSize`. It does not change the JVM's max heap. VM flags and system properties are two different namespaces even if the name strings look similar.

### 12.4 Recording Changes

When making runtime changes, record:

- PID/process identity.
- JDK vendor/version.
- Flag/property before and after.
- Time of change.
- Operator or automation performing the change.
- Reason and duration.
- Impact on GC, CPU, memory, latency, and log volume.

If the change is temporary, you must have a plan to revert or restart with the standard configuration.

## 13. Security When Reading Command Lines and Properties

Command lines and system properties can contain:

- Database passwords or tokens.
- Access keys.
- Internal hostnames and endpoints.
- Sensitive configuration file paths.
- Usernames or environment details.

Avoid passing secrets via `-D` or command line if safer secret manager or environment injection options exist, because process listings, diagnostic commands, crash reports, or support bundles can expose the values.

When collecting output:

- Retrieve only the necessary flags/properties.
- Redact secrets before sending to logs/tickets.
- Restrict attach permissions and permissions to read process metadata.
- Do not expose diagnostic endpoints publicly.
- Protect GC logs, JFR, heap dumps, and thread dumps per data policy.

## 14. Practical Configuration Diagnosis Workflow

When an application is not running with the expected configuration:

1. **Identify the exact process:** get the PID in the right host/container namespace.
2. **Record the JDK:** vendor, version, VM name, and OS/architecture.
3. **Read the command line:** use `jcmd VM.command_line` and OS tools.
4. **Check environment injection:** `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and `_JAVA_OPTIONS` if present.
5. **Read effective flags:** use `jcmd VM.flags -all`.
6. **Compare initial/final flags:** use `PrintFlagsInitial`/`PrintFlagsFinal` in an equivalent reproduction.
7. **Read system properties:** use `jcmd VM.system_properties` or `RuntimeMXBean`.
8. **Distinguish application args and environment:** check `main` args and `System.getenv()`.
9. **Read runtime metrics:** heap, memory pools, buffer pools, `availableProcessors`, and thread count.
10. **Check container limits:** compare CPU/memory/PID quotas against the values detected by the JVM.
11. **Verify dynamic changes:** see if the flag is writable and whether anyone changed it at runtime.
12. **Cross-check deployment logs:** compare the process command line against manifests, scripts, service units, and images.
13. **Save a timestamped snapshot:** keep the JDK, filtered flags, properties, and runtime metrics for comparison.

## 15. Example: Xmx in Deployment Does Not Match Runtime

Suppose the deployment file has:

~~~bash
java -Xmx2g -jar service.jar
~~~

Yet inside the container:

- The actual wrapper passes `Xmx3g` even though the deployment file being viewed says `Xmx2g`.
- `JAVA_TOOL_OPTIONS` injects some diagnostic/system options.
- The running process is an older un-restarted version.

Workflow:

1. Use `jcmd -l` to identify the PID.
2. Use `jcmd PID VM.command_line` to inspect the command line recorded by the JVM.
3. Use `jcmd PID VM.flags -all` to inspect the current `MaxHeapSize`.
4. Use `jcmd PID VM.system_properties` to inspect relevant properties.
5. Check the environment of the exact process/container.
6. Check the entrypoint, scripts, and rollout timestamp.
7. Verify max heap via `Runtime.maxMemory()` or `MemoryMXBean`.

Do not rely solely on `System.getProperty("Xmx")` to verify heap. If there is no property named `Xmx`, that tells you nothing about the heap limit.

## 16. Example: Property Changes Yet Application Behavior Does Not Change

The application initializes a pool at startup:

~~~java
final class WorkerConfig {
    static final int WORKERS =
            Integer.parseInt(System.getProperty("app.workers", "4"));
}
~~~

Later, an endpoint executes:

~~~java
System.setProperty("app.workers", "8");
~~~

`System.getProperty` may return `8`, yet the static field `WORKERS` remains `4` because the class was already initialized and the value cached. Changing a system property does not automatically resize an executor or re-run static initializers.

When diagnosing, read both the property source and the state of the component that consumed that property. The application's runtime configuration may already have been transformed into internal objects and no longer reflect the current property.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Every parameter after `java` is a VM option. | Parameters after the main class or JAR are application arguments. |
| Placing `-Xmx` after `-jar` still changes the heap. | It is passed to the application as an argument, not a VM option. |
| Not seeing a flag in a script means the JVM uses the default. | Environment injection, argument files, wrappers, or ergonomics can add values. |
| RuntimeMXBean input arguments is the list of effective flags. | It is the input arguments, excluding ergonomic values or runtime changes. |
| PrintFlagsFinal always reflects the current value of a running process. | It prints a snapshot during JVM startup; use jcmd/management APIs to read current state. |
| System.getProperty("Xmx") gives max heap. | Xmx is a VM option; use VM.flags, HotSpotDiagnosticMXBean, or Runtime.maxMemory(). |
| System.setProperty changes a VM flag. | It only changes a property inside the process. |
| System.setProperty automatically updates frameworks that already read config. | Frameworks may cache values at startup or class initialization. |
| availableProcessors is CPU utilization. | It is the processor count the JVM considers available. |
| Runtime.maxMemory is RSS. | It is the heap limit; RSS also includes native/non-heap memory. |
| jcmd can always attach from the host. | User, PID namespace, attach policy, and JDK availability can restrict it. |
| Command lines contain no secrets if there is no password flag. | Tokens, URLs, paths, or other properties can also be sensitive. |

## 18. Operational Checklist

- Identify the exact PID and container namespace.
- Record JDK vendor, version, VM name, and OS/architecture.
- Read `VM.command_line` from the running process.
- Check `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and `_JAVA_OPTIONS`.
- Check argument files and entrypoints/wrappers.
- Read current VM flags using `jcmd VM.flags -all`.
- Distinguish initial, explicit, ergonomic, and current/effective values.
- Read system properties and separate them from environment variables/application args.
- Use `RuntimeMXBean` for its intended purpose; do not treat `inputArguments` as the full effective config.
- Use `HotSpotDiagnosticMXBean` only when supported by the runtime and the flag is published.
- Read heap, memory pools, buffer pools, processor count, and thread count.
- Verify runtime changes and writable permissions before altering flags.
- Redact secrets in command line/properties before sharing output.
- Save snapshots with timestamps and JDK/container context.

## 19. Key Takeaways

- Configuration diagnosis must read from the actual running JVM process; deployment files are not final proof.
- VM options, system properties, environment variables, and application arguments are distinct layers.
- Launcher order matters: VM options precede the main class or `-jar`; what follows are application arguments.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS`, argument files, and wrappers can inject configuration outside the main script.
- Initial/default, explicit, ergonomic, and current/effective flag values can differ.
- `jcmd VM.command_line`, `VM.flags -all`, and `VM.system_properties` help observe the process; `jinfo`/`jps`/OS tools are complementary options depending on JDK and environment.
- `PrintFlagsInitial`/`Final` are startup outputs; they do not replace reading current state of a running process.
- `RuntimeMXBean.getInputArguments` is not a complete list of all effective flags; `HotSpotDiagnosticMXBean` is a HotSpot-specific API.
- `System.setProperty` does not change VM flags, environment variables, or configurations cached by frameworks.
- Runtime memory/CPU/thread APIs describe different facets; heap metrics are not RSS and `availableProcessors` is not CPU utilization.
- Command lines, properties, and diagnostic output can contain secrets; filter them before sharing.
- A useful snapshot should include PID, timestamp, JDK vendor/version, container limits, and workload context.
