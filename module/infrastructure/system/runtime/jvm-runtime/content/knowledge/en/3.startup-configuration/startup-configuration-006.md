# Distinguishing Standard, -X, -XX Options and Implementation Support Levels

When launching a Java application, we often pass options to set the classpath, define system properties, enable assertions, size the heap, configure GC, or turn on logging. These options do not carry the same level of guarantee. Some belong to the standard group of the java command; some carry the -X prefix and are considered extended options; the -XX group usually contains advanced flags dependent on a specific JVM and version.

Properly distinguishing these groups helps keep application configuration portable across environments, avoids startup failures when changing JDKs or JVM vendors, and explains why a flag works on a development machine yet is unrecognized by a production runtime. This is foundational knowledge in the startup and configuration section of the RUNTIME_JVM_RUNTIME module, where we explore how the JVM loads classes, executes bytecode, manages memory, GC, and threads.

## Objectives

After this lesson, you will be able to:

- Explain the meaning of Standard Options, -X options, and -XX flags.
- Recognize differences between Java launcher options, JVM flags, and application arguments.
- Evaluate the portability of a configuration across JVMs, vendors, and JDK versions.
- Inspect the actual runtime and verify whether a flag is supported.
- Organize launch configuration so that it is easy to control, diagnose, and deploy.

## 1. First, Understand What Kinds of Arguments the java Command Accepts

The java command acts both as the application launcher and as the JVM initializer. Therefore, the command line can contain several categories of arguments:

~~~text
java [JVM / launcher options] <main-class | -jar app.jar | -m module>
     [application arguments...]
~~~

Example:

~~~bash
java -Xms512m -Xmx2g -Dapp.env=production -XX:+UseG1GC -jar service.jar --port=8080
~~~

In this example:

- -Xms512m, -Xmx2g, and -XX:+UseG1GC are options for the JVM runtime.
- -Dapp.env=production sets a system property that Java code can read via System.getProperty("app.env").
- -jar service.jar instructs the launcher to run the application from the JAR.
- --port=8080 appears after the JAR filename and is therefore passed to the application's main method. This is an application argument, not a JVM configuration flag.

Argument position matters greatly. JVM options must be placed before the main class, -jar, or module launch selection. If you place a string after the JAR filename, the launcher typically passes that string to the application instead of using it to configure the JVM.

Not every argument appearing on the java command line is a JVM flag. For instance, -cp and --class-path are launcher options for locating classes; -D sets a system property; -Xmx adjusts the heap; and --port in the example is an application-defined argument.

## 2. Standard Options

In the java command documentation, **Standard Options** are the group of options defined for Java Virtual Machine implementations to recognize under the launcher's standard contract. These should be preferred when configuration portability across compatible Java environments is required.

Common standard options:

| Option | Purpose |
|---|---|
| -cp, -classpath, --class-path | Specifies the classpath for locating classes and resources |
| -Dname=value | Sets a system property |
| -ea, -enableassertions | Enables assertions |
| -da, -disableassertions | Disables assertions |
| -esa, -enablesystemassertions | Enables assertions in system classes |
| -dsa, -disablesystemassertions | Disables assertions in system classes |
| --module-path, -p | Specifies the module path |
| --add-modules | Adds modules to the root module set |
| -agentlib, -agentpath | Loads a native agent using the JVM agent mechanism |
| -javaagent | Loads a Java agent |
| -version, --version | Prints version information and exits |
| -help, --help, -? | Displays usage help |

The exact list and spelling may expand across Java versions. Consult the java command documentation shipped with your deployed JDK when you need the complete list.

### 2.1. System Properties with -D

-D is an important example because it has no -X or -XX prefix, yet it is still a standard launcher option:

~~~bash
java -Dapp.env=staging -Dfeature.invoice=true -jar service.jar
~~~

In Java code:

~~~java
String environment = System.getProperty("app.env", "local");
boolean invoiceEnabled =
        Boolean.parseBoolean(System.getProperty("feature.invoice", "false"));
~~~

-D only places a value into the system properties store. It does not automatically make the JVM or framework understand an arbitrary property. The application or library must actively read and interpret that property.

### 2.2. Assertions

Assertions help verify assumptions in code during development or testing:

~~~bash
java -ea -jar service.jar
~~~

Example in Java:

~~~java
public int calculateTotal(int quantity, int unitPrice) {
    assert quantity >= 0 : "quantity must not be negative";
    return quantity * unitPrice;
}
~~~

If assertions are not enabled, the assertion expression is not executed. Therefore, do not use assertions as a substitute for required input validation in production or business error handling.

## 3. Extended Options with the -X Prefix

The -X group is commonly referred to in Java launcher documentation as **Extra Options** or non-standard options. They are useful in JVM operations but do not carry the same compatibility guarantee as Standard Options. Names, behavior, or support can change across versions and implementations.

Familiar examples on HotSpot:

| Option | Common Purpose |
|---|---|
| -Xms512m | Initial heap size |
| -Xmx2g | Maximum heap limit |
| -Xss1m | Stack size per Java thread |
| -Xint | Runs in interpreted mode, without standard JIT compilation |
| -Xlog:gc* | Configures unified logging for GC on supporting HotSpot JDKs |
| -XshowSettings:properties | Displays runtime settings, including system properties |

Example:

~~~bash
java -Xms512m -Xmx2g -Xss1m -jar service.jar
~~~

Where:

- -Xms affects the initial heap size.
- -Xmx sets the maximum heap limit.
- -Xss sets the stack size per Java thread; total process stack memory also depends on thread count and implementation.

These flags are very common in HotSpot, yet the -X prefix does not mean every JVM must support them. When migrating an application to another JVM, verify each flag on the target runtime.

### 3.1. Unified Logging Is a Version-Dependent Example

On HotSpot starting in JDK 9, unified logging provides a unified syntax for selecting tags, log levels, and output destinations. Example:

~~~bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

This command requests logging messages in the GC tag group to gc.log, along with time, uptime, log level, and tags. The -Xlog syntax is tied to HotSpot's unified logging system; do not assume another JVM or an older version supports the same syntax.

When deploying across multiple versions, check the documentation of the target JDK. A logging configuration from an older JDK may use different flags and cannot be mechanically replaced by a single -Xlog string.

## 4. Advanced Flags with the -XX Prefix

In HotSpot, the -XX group contains **advanced options** used to tune internal VM behavior. They can affect GC, JIT, heap, Metaspace, locking, compiler, and other runtime mechanisms.

Common syntax forms:

~~~text
-XX:+FlagName
-XX:-FlagName
-XX:FlagName=value
~~~

- The + sign typically enables a boolean flag.
- The - sign typically disables a boolean flag.
- =value sets the value for a parameterized flag.

Example:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -XX:MaxMetaspaceSize=256m -jar service.jar
~~~

In this example:

- UseG1GC requests the G1 collector on a HotSpot build supporting this flag.
- MaxGCPauseMillis sets a pause-time goal for G1 to consider in its control policy; this is not a guarantee that every pause will be shorter than 200 ms.
- MaxMetaspaceSize sets a limit for Metaspace.

These are advanced flags and must be verified on the active HotSpot version. Some -XX flags exist only in certain versions, and may be marked deprecated, removed, have their defaults changed, or behave differently. Some diagnostic and experimental flags also require unlocking corresponding permissions before use.

### 4.1. Diagnostic and Experimental Flags

HotSpot classifies certain flags as diagnostic or experimental. Depending on the flag and version, unlocking them first may be required:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintFlagsFinal -version
~~~

To use an experimental flag, HotSpot may require:

~~~text
-XX:+UnlockExperimentalVMOptions
~~~

Unlock flags do not make every flag valid. They only permit access to the corresponding group of flags if that runtime implements them. Place the unlock option before the flag to be used and consult the documentation for the exact JDK build.

Do not enable a diagnostic or experimental flag in production merely because you found an example on the Internet. First understand its purpose, impact, support level, and how to revert the configuration.

## 5. Comparing the Three Groups and Portability Levels

The three groups can be distinguished by guarantee level and support scope:

| Group | Characteristics | Portability |
|---|---|---|
| Standard Options | Defined in the standard options group of the Java command; used for common launcher and JVM tasks | Highest across compatible Java implementations |
| -X | Extended/non-standard options; typically used for runtime configuration or diagnostics | Not guaranteed; depends on JVM and version |
| -XX | Advanced flags, typically controlling internal HotSpot details | Low; depends on implementation, version, and flag category |

Portability here refers to whether an option is recognized and retains its meaning across runtimes. It does not mean a standard option will always yield identical performance or identical operational results on every machine.

### 5.1. Different JVM Implementations May Have Different Flag Sets

HotSpot and Eclipse OpenJ9 are two JVM implementations with their own runtime architectures and option sets. A HotSpot -XX flag may not exist in OpenJ9; OpenJ9 may offer a different option to control the same goal. Even common -X flags should be verified rather than assumed to be uniformly supported.

The JDK vendor name also does not always fully indicate the JVM type. Several different JDK distributions may be built on the same HotSpot implementation; conversely, two environments both running Java may use different JVMs. Therefore, inspect the actual runtime rather than looking solely at the package installation name.

### 5.2. The Same Flag Can Still Differ by Version

An option may:

- Be present in one version yet removed in another.
- Be supported yet have a different default value.
- Keep its name yet change its scope or interpretation.
- Become redundant because the JVM already picks an appropriate configuration automatically (ergonomics).
- Be rejected if the flag applies only to a collector or compiler that is not enabled.

For example, the default GC changes across JDK releases and heap configurations. If an application forces a collector with -XX:+UseG1GC, verify that the collector exists in the runtime and whether forcing it is genuinely necessary. Old configurations should not be copied verbatim to a new JDK without verification.

## 6. How to Check Whether an Option Is Supported

There is no single command that uniformly lists every flag of all JVMs. Use the tools appropriate for the running runtime.

### Step 1: Identify Which Java Is Invoked

~~~bash
java -version
~~~

This command displays version information and usually indicates the vendor or runtime type. In environments with multiple JDKs, ensure the deployment process actually uses the exact executable you just checked.

You can also read additional details from inside the application:

~~~java
public class RuntimeInfo {
    public static void main(String[] args) {
        System.out.println("java.version = " +
                System.getProperty("java.version"));
        System.out.println("java.vm.name = " +
                System.getProperty("java.vm.name"));
        System.out.println("java.vm.vendor = " +
                System.getProperty("java.vm.vendor"));
        System.out.println("java.vm.version = " +
                System.getProperty("java.vm.version"));
    }
}
~~~

These properties help identify the Java version, VM name, vendor, and VM version that the process itself is using.

### Step 2: Check Launcher Help

~~~bash
java --help
java -X
~~~

java --help displays standard options and launcher usage for the current JDK. java -X typically prints the list of extended options published by the current launcher/runtime. This list is helpful, though it does not replace release documentation and may not describe every advanced flag.

### Step 3: Check HotSpot Flags

On HotSpot, you can inspect the final values of flags:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

The output typically shows flag name, type, value, and value origin, such as default or ergonomic selection. Some diagnostic flags require unlocking before appearing. This is a HotSpot-specific check; do not treat PrintFlagsFinal as a portable interface for all JVMs.

When analyzing a running process, use a diagnostic tool suited to the runtime, such as jcmd on HotSpot:

~~~bash
jcmd <pid> VM.flags
~~~

This command requires the Java process PID. It helps verify the process's actual flags, avoiding confusion between the application's running configuration and a separate test java command.

### Step 4: Test on the Exact Runtime and Check Error Messages

At startup, the JVM may report an unrecognized, invalid, or unsupported option. Do not ignore warnings, because in some cases a runtime ignores an old option, allowing the application to keep running with an unexpected configuration.

A sound verification workflow is:

1. Record the executable path, JDK version, VM name, and vendor.
2. Cross-check flags against documentation for the exact vendor and version.
3. Check the flags against the list published by the runtime.
4. Test in a production-equivalent environment and read all startup output.
5. Verify actual effective values after JVM initialization, if the runtime provides supporting tools.

## 7. Goal-Oriented Configuration Examples

### 7.1. Configuration Prioritizing Portability

When an application must run across multiple Java implementations, stick to standard options where possible:

~~~bash
java -Dapp.env=production -cp "lib/*:app.jar" com.example.Main
~~~

On Windows, the classpath separator is typically a semicolon instead of a colon:

~~~powershell
java -Dapp.env=production -cp "lib/*;app.jar" com.example.Main
~~~

The -D and -cp options belong to the standard group. However, system property contents and classpaths must still fit the application and operating system.

### 7.2. Memory Configuration on HotSpot

A service running on HotSpot can be launched with:

~~~bash
java -Xms512m -Xmx2g -Xss1m -jar service.jar
~~~

These are common extended options. Before using them in another environment, confirm the target runtime supports the exact syntax and understand the memory limits of the container or host. Maximum heap is not all the memory used by a Java process: Metaspace, thread stacks, code cache, direct buffers, and other native regions also consume memory.

### 7.3. GC and Logging Configuration on HotSpot

~~~bash
java -XX:+UseG1GC -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

This example is tied to HotSpot and versions supporting unified logging. When deploying to another runtime or an older JDK, choose the corresponding options per that runtime's documentation. Also check write permissions and disk space at the log destination.

## 8. Managing Configuration in Real Applications

An application typically runs across multiple environments: developer machines, test, staging, containers, and production. To reduce configuration errors:

- **Separate application configuration from JVM configuration:** use system properties or the application's configuration mechanism for business values; use JVM options for heap, GC, JIT, and diagnostics.
- **Record runtime version:** log java.version, java.vm.name, java.vm.vendor, and java.vm.version at startup so investigations have full context.
- **Track flags by runtime:** clearly document which flags are standard, which are HotSpot-specific, and which apply only to a specific version.
- **Avoid accumulating obsolete flags:** periodically review options that are deprecated, removed, or no longer effective.
- **Verify in the real deployment environment:** container environments, launch scripts, and environment variables can alter the effective command.
- **Measure before tuning:** GC or JIT flags can alter latency, throughput, and memory consumption. Compare under a representative workload.

Do not add a long list of -XX flags to every environment just to feel that configuration has been optimized. Each flag needs a purpose, supporting evidence, and an owner responsible for maintaining it.

## 9. Common Misconceptions

1. **"Every option starting with a hyphen is standard."** Incorrect. The prefix and documentation category indicate the guarantee level; -X and -XX are generally implementation-dependent.
2. **"-D is a -XX flag."** Incorrect. -Dname=value is a standard option for setting a system property.
3. **"Every JVM supports -Xmx and -Xms identically."** These are very common flags, yet you must still verify on the target runtime; do not infer support solely from the prefix.
4. **"A -XX flag that works on HotSpot also works on OpenJ9."** Incorrect. The two implementations have different flag sets and runtime mechanisms.
5. **"A recognized flag means the flag takes effect as intended."** Not necessarily. A flag may be overridden by ergonomics, constrained by the environment, inapplicable to the active collector, or have a different default.
6. **"Adding -XX flags always makes the JVM faster."** Incorrect. Poor tuning can increase pauses, reduce throughput, increase memory usage, or cause startup failure.
7. **"The JDK vendor name tells you with certainty which flags are supported."** Insufficient. You must identify the actual VM type and version.

## 10. Checklist Before Promoting a Flag to Production

Before adding an option to a launch command, answer:

1. Does this flag belong to Standard Options, -X, or -XX?
2. Is it supported by the exact VM name and JDK version being deployed?
3. Is it deprecated, experimental, or does it require diagnostic unlocking?
4. What is the current default value, and does the JVM select a value via ergonomics?
5. How does the flag affect heap, Metaspace, stack, GC, JIT, or logging?
6. Have startup behavior and performance been measured under a representative workload?
7. Can the flag be removed or safely rolled back to defaults if needed?

A good configuration has few, necessary flags, each with a clear rationale and verified on the target runtime. When switching JDKs or JVM implementations, treat option verification as part of compatibility testing.

## Conclusion

Standard Options carry the highest portability guarantee in the java command documentation. -X options expand configuration and diagnostic capabilities without the same compatibility commitment. -XX flags generally control advanced HotSpot internals and require strict verification against implementation, version, and flag status.

When investigating or tuning a runtime, start by identifying the exact running JVM, reading its help output and corresponding documentation, and verifying effective flag values. This keeps startup configuration explainable and reduces risk when moving applications across Java environments.
