# RuntimeMXBean, CompilationMXBean, and JVM Characteristics

## 1. Context and Objectives

Java Management Extensions (JMX) provides an API for managing and monitoring the JVM. Since Java 5, the `java.lang.management` package has provided platform MXBeans to read runtime information without directly depending on a JVM vendor's proprietary implementation.

Two MXBeans are useful when observing the JVM's lifecycle and compilation activity:

- **`RuntimeMXBean`** describes the running runtime: runtime name/identifier, start time, uptime, VM/specification information, startup arguments, classpath, and certain system properties.
- **`CompilationMXBean`** describes the VM's compilation system: compiler name, compilation time measurement capability, and cumulative total compilation time.

These two beans complement JVM monitoring. `RuntimeMXBean` helps identify which version/configuration a process is running and how long it has been active. `CompilationMXBean` helps observe JIT compilation cost if the VM provides that metric. They do not replace measuring CPU, heap, GC, threads, or application latency.

The APIs in this lesson have existed since Java 5 and remain valuable on modern JDKs. The content focuses on standard APIs; it does not rely on vendor-specific tools or MXBeans.

After this lesson, you will be able to:

- Obtain `RuntimeMXBean` and `CompilationMXBean` via `ManagementFactory`.
- Read runtime name, VM/specification information, start time, and uptime.
- Distinguish VM input arguments from arguments passed to `main()`.
- Selectively read system properties and recognize sensitive data.
- Check compilation time support before reading the metric.
- Understand the unit and cumulative nature of total compilation time.
- Calculate metric deltas between two samples without misinterpretation.
- Feed MXBean information into a monitoring system while still protecting JMX endpoints.

## 2. Obtaining the Platform MXBeans

`ManagementFactory` is the standard entry point:

~~~java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
CompilationMXBean compilation =
        ManagementFactory.getCompilationMXBean();
~~~

`getRuntimeMXBean()` returns the MXBean describing the current JVM's runtime. `getCompilationMXBean()` returns the MXBean of the compilation system; the value may be `null` if the VM has no compilation system.

Do not instantiate MXBean implementations with `new`. These objects represent the running runtime and are provided by the JVM.

`RuntimeMXBean` and `CompilationMXBean` are platform MXBeans. They can be accessed directly in-process or via the MBean server/JMX when management systems are configured. Obtaining MXBeans in-process does not automatically open remote management ports.

## 3. RuntimeMXBean: Identification and VM Information

Commonly used identification attributes:

| Method | Meaning |
| --- | --- |
| `getName()` | Runtime name/identifier, usually in an implementation-dependent format. |
| `getVmName()` | Java virtual machine name. |
| `getVmVendor()` | VM vendor. |
| `getVmVersion()` | VM version. |
| `getSpecName()` | Name of the specification implemented by the VM. |
| `getSpecVendor()` | Specification vendor. |
| `getSpecVersion()` | Specification version. |
| `getManagementSpecVersion()` | Version of the Java Management specification supported by the VM. |

Example:

~~~java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

System.out.println("Runtime name: " + runtime.getName());
System.out.println("VM name: " + runtime.getVmName());
System.out.println("VM vendor: " + runtime.getVmVendor());
System.out.println("VM version: " + runtime.getVmVersion());
System.out.println("Specification: " + runtime.getSpecName());
System.out.println("Specification version: " + runtime.getSpecVersion());
System.out.println("Management spec: "
        + runtime.getManagementSpecVersion());
~~~

`getName()` often contains the PID and hostname, such as `1234@host`, but this format is not a portable contract for extracting the PID. Treat it as a runtime identifier; if the system needs a reliable PID, obtain the PID from the platform/process supervisor or an API appropriate for the target JDK.

VM/specification details are suitable for attaching to startup logs, diagnostic snapshots, or environment labels. Do not assume they form the unique identity of a JVM instance; multiple processes can share the same VM name and version.

## 4. Start Time and Uptime

`RuntimeMXBean` provides two time metrics:

- `getStartTime()`: when the JVM started, in milliseconds since the epoch.
- `getUptime()`: how long the JVM has been running, in milliseconds.

~~~java
RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();

long startTimeMillis = runtime.getStartTime();
long uptimeMillis = runtime.getUptime();

System.out.println("Start time (epoch ms): " + startTimeMillis);
System.out.println("Uptime (ms): " + uptimeMillis);
~~~

You can convert uptime to seconds for display:

~~~java
long uptimeSeconds = runtime.getUptime() / 1000L;
System.out.println("Uptime (seconds): " + uptimeSeconds);
~~~

Uptime is the elapsed duration since JVM startup, not the CPU time consumed by the process. A JVM with an uptime of 10 hours may have used CPU for only a small fraction of that period.

`getStartTime()` is useful for detecting a JVM restart between two samples. When start time changes, you must not subtract two cumulative counters before/after as if they belonged to the same process.

## 5. Startup Arguments, Classpath, and Library Path

`RuntimeMXBean` provides several configuration details:

| Method | Content |
| --- | --- |
| `getInputArguments()` | Arguments passed to the JVM at startup, not application arguments passed to `main(String[] args)`. |
| `getClassPath()` | Application classpath. |
| `getLibraryPath()` | Native library path used by the VM. |
| `getBootClassPath()` | Boot class path on VMs supporting this attribute. |
| `isBootClassPathSupported()` | Indicates whether the VM supports the boot class path. |

Example of getting the count of VM arguments without printing their contents:

~~~java
import java.util.List;

RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
List<String> vmArguments = runtime.getInputArguments();

System.out.println("VM argument count: " + vmArguments.size());
~~~

`getInputArguments()` can contain `-Dkey=value` entries, paths, agent flags, or internal configuration. Some systems inadvertently pass passwords, tokens, or sensitive info via the command line. Do not log this entire list to centralized logs.

Classpath and library path can expose deployment structure, user directories, artifact names, or internal paths. Output them only for diagnostic purposes with appropriate access controls.

### 5.1. Boot Class Path Is Not Always Available

Do not call `getBootClassPath()` unconditionally:

~~~java
if (runtime.isBootClassPathSupported()) {
    String bootClassPath = runtime.getBootClassPath();
    // Chỉ sử dụng trong diagnostic có kiểm soát.
}
~~~

If unsupported by the VM, `getBootClassPath()` may throw `UnsupportedOperationException`. On modern JDKs, the runtime/module model and how platform classes are distributed have changed; do not build application logic that depends on the boot class path always existing.

## 6. JVM System Properties

`getSystemProperties()` returns a map of the runtime's system properties:

~~~java
import java.util.Map;

Map<String, String> properties = runtime.getSystemProperties();

String javaVersion = properties.get("java.version");
String vmName = properties.get("java.vm.name");
String osName = properties.get("os.name");
String userDir = properties.get("user.dir");
~~~

Read using an allowlist of keys truly needed for diagnostics. For example, `java.version`, `java.vm.name`, and `os.name` are often useful to attach to environment metadata.

Do not dump the entire map. System properties can contain proxy settings, internal paths, usernames, endpoints, tokens, or application-defined data. Avoid putting sensitive values into logs, metric labels, or widely accessible dashboards.

Some management read operations may be restricted in security-hardened environments or by runtime policies. Handle `SecurityException` in the metric collection layer and report missing-data status instead of breaking business processing flows.

## 7. CompilationMXBean: The Compilation System

A JVM may execute bytecode with an interpreter, a JIT compiler, or a combination of both modes. `CompilationMXBean` provides information about the compilation system:

| Method | Meaning |
| --- | --- |
| `getName()` | Name of the compiler system, if available. |
| `isCompilationTimeMonitoringSupported()` | Indicates whether the VM supports measuring total compilation time. |
| `getTotalCompilationTime()` | Cumulative total compilation time, in milliseconds. |

Not every VM has a compilation system. `ManagementFactory.getCompilationMXBean()` can return `null`. Even when the bean exists, the compilation time metric may still be unsupported.

Example:

~~~java
CompilationMXBean compilation =
        ManagementFactory.getCompilationMXBean();

if (compilation == null) {
    System.out.println("No compilation system is exposed");
} else {
    System.out.println("Compiler: " + compilation.getName());

    if (compilation.isCompilationTimeMonitoringSupported()) {
        long totalMillis =
                compilation.getTotalCompilationTime();
        System.out.println("Total compilation time (ms): "
                + totalMillis);
    } else {
        System.out.println("Compilation time monitoring unsupported");
    }
}
~~~

Call `getTotalCompilationTime()` only after checking `isCompilationTimeMonitoringSupported()`. If unsupported, reading it may throw `UnsupportedOperationException`.

## 8. Understanding Total Compilation Time Properly

`getTotalCompilationTime()` returns the total time the VM has spent on compilation since the runtime started. The unit is milliseconds. This is a cumulative counter, not:

- Total CPU time of the entire JVM.
- Wall-clock uptime.
- Time spent by a specific request.
- Execution time of methods after JIT compilation.
- CPU percentage currently used by the compiler.

For example, if the counter increases from 12,000 ms to 12,450 ms during a sampling interval, the VM recorded approximately 450 ms of additional compilation time in that interval. It does not mean the application paused for 450 ms; the compiler can run concurrently with application threads.

This metric is useful when analyzing startup, warm-up, or workloads with lots of compiled code. It is not enough to conclude that JIT is causing problems. Cross-check with CPU, latency, compilation events, and other runtime metrics.

## 9. Sampling and Calculating Deltas

Because total compilation time is a cumulative counter, monitoring systems typically take two samples and compute the difference:

~~~java
long firstStartTime = runtime.getStartTime();
long firstCompilationTime = compilation.getTotalCompilationTime();

// ... chờ tới lần lấy mẫu tiếp theo ...

long secondStartTime = runtime.getStartTime();
long secondCompilationTime = compilation.getTotalCompilationTime();

if (firstStartTime == secondStartTime
        && secondCompilationTime >= firstCompilationTime) {
    long compilationMillis =
            secondCompilationTime - firstCompilationTime;
    System.out.println("Compilation during interval (ms): "
            + compilationMillis);
} else {
    // JVM đã restart hoặc counter không còn liên tục.
    // Bắt đầu một chu kỳ lấy mẫu mới.
}
~~~

When computing deltas:

1. Record `getStartTime()` alongside the first sample.
2. Re-read both start time and compilation time at the next sample.
3. Subtract counters only if start time has not changed and the counter has not decreased.
4. If the JVM restarted or the counter reset/became invalid, initialize a new baseline.
5. Attach the monitoring system's timestamp to know the actual sampling interval.

Do not divide delta compilation milliseconds by uptime and call the result CPU utilization. If a ratio of compilation time over the observation interval is needed, you can calculate `deltaCompilationTime / elapsedWallTime` as a reference ratio, though this is not process CPU percentage and can exceed 100% when multiple compiler threads run in parallel.

## 10. Example of Selective Snapshot Collection

The following example combines runtime and compilation information in one reading pass:

~~~java
import java.lang.management.CompilationMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;
import java.util.Map;

public final class JvmSnapshot {
    public static void print() {
        RuntimeMXBean runtime =
                ManagementFactory.getRuntimeMXBean();

        System.out.println("Runtime: " + runtime.getName());
        System.out.println("VM: " + runtime.getVmName());
        System.out.println("VM version: " + runtime.getVmVersion());
        System.out.println("VM vendor: " + runtime.getVmVendor());
        System.out.println("Start time: " + runtime.getStartTime());
        System.out.println("Uptime ms: " + runtime.getUptime());

        Map<String, String> properties =
                runtime.getSystemProperties();
        System.out.println("Java version: "
                + properties.get("java.version"));
        System.out.println("OS name: "
                + properties.get("os.name"));

        CompilationMXBean compilation =
                ManagementFactory.getCompilationMXBean();
        if (compilation != null
                && compilation.isCompilationTimeMonitoringSupported()) {
            System.out.println("Compiler: " + compilation.getName());
            System.out.println("Compilation time ms: "
                    + compilation.getTotalCompilationTime());
        } else {
            System.out.println("Compilation time metric unavailable");
        }
    }
}
~~~

The example prints only selected fields. In production, return the snapshot to a collector or structured logger, attach the runtime start time, and do not log sensitive values.

MXBeans are point-in-time data sources. Consecutive method calls do not produce an atomic snapshot of the entire JVM; counters and uptime can change between two calls.

## 11. Accessing via MBeanServer and JMX

`ManagementFactory.getPlatformMBeanServer()` returns the JVM's platform MBean server:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer mbeanServer =
        ManagementFactory.getPlatformMBeanServer();
~~~

The platform MBean server registers the platform MXBeans so management tools can query them via JMX. The standard ObjectNames commonly used for the two beans are:

- `java.lang:type=Runtime`
- `java.lang:type=Compilation`

You can use JConsole or a properly configured JMX client to inspect exposed attributes and management operations. `getPlatformMBeanServer()` only retrieves the in-process server; remote access requires configuring a separate JMX connector/agent.

Do not expose an unauthenticated JMX remote endpoint on a public network. For remote management:

- Enable authentication and user authorization.
- Use TLS for management connections.
- Restrict network addresses/firewalls and grant only necessary permissions.
- Do not place JMX credentials on the command line or in logs.
- Separate metric-reading permissions from administrative operation permissions if supported by the platform.
- Monitor management access as a privileged channel.

JMX can expose detailed runtime and configuration information. Broad read permissions can reveal paths, startup arguments, or system properties; write/operation permissions can also affect the JVM. Do not treat JMX ports as harmless monitoring endpoints.

## 12. Feeding Metrics into a Monitoring System

A collector can export fields with stable values:

| Metric/field | Data type | Usage |
| --- | --- | --- |
| `runtime_start_time_ms` | Timestamp | Detect restarts and identify process generation. |
| `runtime_uptime_ms` | Gauge | Observe how long the process has been alive. |
| `runtime_vm_name` | Metadata | Group by VM type. |
| `runtime_vm_version` | Metadata | Cross-check deployment environment. |
| `compilation_time_total_ms` | Counter | Track cumulative total compilation time. |
| `compilation_time_delta_ms` | Interval delta | Observe compilation activity during the sampling interval. |
| `compilation_time_supported` | Boolean/state | Distinguish a zero metric from an unsupported metric. |

Do not turn high-cardinality fields such as classpath, library path, input arguments, or all system properties into metric labels. They inflate cardinality, risk exposing information, and make storage costs hard to control. If needed, store them in diagnostic snapshots with controlled access permissions and retention limits.

When a bean does not exist or a metric is unsupported, explicitly represent the `unavailable`/`unsupported` state; do not record 0 because 0 can be misunderstood as the JVM never having compiled anything.

## 13. Limitations and Differences Between JVMs

The JMX API is standard, but concrete values depend on the runtime:

- `getName()` has no portable format for extracting the PID.
- VM name/vendor/version vary by vendor and build.
- `getInputArguments()` reflects only the VM input arguments provided by the implementation; it is not the list of application arguments.
- Boot class path is not supported on every VM and is not an applicable concept for every modern runtime.
- `CompilationMXBean` may not exist or may not support compilation-time monitoring.
- Compiler name and how compilation time is measured depend on the implementation.

Do not use these methods for business control logic. They serve diagnostics, telemetry, and management.

## 14. Common Mistakes

| False assumption | Reality |
| --- | --- |
| `getUptime()` is CPU time. | It is the time since JVM startup, in milliseconds. |
| `getName()` always has format `pid@host`. | Format is implementation-dependent; do not parse as a portable contract. |
| `getInputArguments()` returns `main()` arguments. | It returns VM input arguments, not application arguments. |
| All input arguments can be safely logged. | May leak passwords, tokens, paths, and sensitive configuration. |
| `getSystemProperties()` contains only harmless attributes. | The map may contain application-set values or sensitive data. |
| `getBootClassPath()` is always supported. | Check `isBootClassPathSupported()`; the method can throw UnsupportedOperationException. |
| `getCompilationMXBean()` always returns a bean. | A VM without a compilation system can return `null`. |
| `getTotalCompilationTime()` can always be called. | You must check `isCompilationTimeMonitoringSupported()` first. |
| Total compilation time is CPU utilization. | It is a cumulative compilation time counter, not total CPU time. |
| Delta compilation time is request blocking time. | Compilers can run concurrently; delta does not equal pauses or request latency. |
| A decreasing counter means the JVM compiles faster. | The process may have restarted or metrics became discontinuous; check start time. |
| Getting the platform MBean server opens remote JMX. | It is an in-process MBean server; remote connectors require separate configuration. |
| JMX only reads harmless data. | It can expose configuration and provide privileged management operations; protect endpoints. |

## 15. Self-Check Exercises

**Question 1.** Through which API is `RuntimeMXBean` obtained?

**Answer:** `ManagementFactory.getRuntimeMXBean()`.

**Question 2.** How do `getStartTime()` and `getUptime()` differ?

**Answer:** `getStartTime()` is the epoch millisecond timestamp when the JVM started; `getUptime()` is the duration the JVM has been running in milliseconds.

**Question 3.** Does `getInputArguments()` return arguments passed to `main()`?

**Answer:** No. It returns arguments passed to the JVM at startup.

**Question 4.** Why should all of `getSystemProperties()` not be logged?

**Answer:** The map can contain endpoints, paths, usernames, tokens, or sensitive configuration; read and output only allowlisted keys.

**Question 5.** When can `getCompilationMXBean()` return `null`?

**Answer:** When the VM has no exposed compilation system.

**Question 6.** What is the unit of `getTotalCompilationTime()`?

**Answer:** Milliseconds, as a cumulative counter since JVM startup.

**Question 7.** Why must delta compilation time be paired with runtime start time?

**Answer:** To detect JVM restarts; never subtract two counters belonging to two different processes.

**Question 8.** Does `getPlatformMBeanServer()` automatically open a remote JMX port?

**Answer:** No. It returns the in-process platform MBean server; remote connectors require separate configuration and must be secured.

## Key Takeaways

`RuntimeMXBean` provides runtime identity, VM/specification information, start time, uptime, VM input arguments, classpath, and system properties. Read only necessary values because startup arguments and configuration may contain sensitive data. `CompilationMXBean` may not exist; check both the bean and `isCompilationTimeMonitoringSupported()` before reading `getTotalCompilationTime()`. This metric is cumulative milliseconds spent on compilation, not CPU utilization or request blocking time. When computing deltas, check runtime start time to detect restarts. The platform MBean server does not automatically open remote JMX; protect every management connector with authentication, TLS, and permission restrictions.

### References

- [Java SE API — RuntimeMXBean](https://docs.oracle.com/javase/8/docs/api/java/lang/management/RuntimeMXBean.html): runtime info, uptime, start time, arguments, and system properties.
- [Java SE API — CompilationMXBean](https://docs.oracle.com/javase/8/docs/api/java/lang/management/CompilationMXBean.html): compiler and compilation time monitoring.
- [Java SE API — ManagementFactory](https://docs.oracle.com/javase/8/docs/api/java/lang/management/ManagementFactory.html): accessing platform MXBeans and the platform MBean server.
- [Java SE API — java.lang.management](https://docs.oracle.com/javase/8/docs/api/java/lang/management/package-summary.html): JVM MXBean management architecture.
