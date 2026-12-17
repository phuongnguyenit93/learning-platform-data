# Reading Version, Vendor, CPU Architecture, and Effective Configuration

## 1. Why Must You Identify the Exact Running JVM?

A machine can have multiple JDKs, multiple Java distributions, or multiple runtime images installed. The `java` command in a terminal, the `javac` compiler, and the JVM of a running service can come from different locations. Therefore, looking solely at `JAVA_HOME` or the output of `java -version` in one terminal window is insufficient to conclude which configuration an application process is using.

When investigating runtime or performance issues, four groups of questions must be answered:

1. **Version:** Which Java version is the JVM running? Are the class file version and APIs required by the application compatible?
2. **Vendor:** Which distribution does the runtime come from, and who implements the JVM (HotSpot, OpenJ9, or another implementation)?
3. **CPU Architecture:** Is the JVM a 32-bit or 64-bit process, which architecture is it running on, and is CPU constrained by a container?
4. **Effective Configuration:** Which launch flags, system properties, and resource limits does the JVM actually receive after combining command-line arguments, environment variables, defaults, and container configuration?

A reliable workflow is to inspect the shell environment to understand which command will be invoked, then inspect the JVM process itself to learn the runtime and configuration the application is actively using.

## 2. Reading Java Version and JVM Version

### 2.1. Distinguishing Version Types

A Java process exposes multiple version details because the Java platform, runtime, and JVM each have their own specifications.

| Property | Meaning |
|---|---|
| `java.version` | Java runtime version reported by the distribution |
| `java.runtime.version` | Full runtime version, typically including build/update details |
| `java.specification.version` | Java Platform specification version implemented by the runtime |
| `java.vm.version` | Build version of the JVM implementation |
| `java.vm.specification.version` | JVM specification version that the implementation conforms to |
| `java.class.version` | Class file format version supported by the runtime |

For example, a runtime might report Java 21 in `java.specification.version`, while `java.runtime.version` contains the specific update number and build info. `java.vm.version` describes the virtual machine build. These strings vary in format by version and vendor; do not parse them with a fixed regex without knowing the distribution's conventions.

### 2.2. Checking from the Terminal

Basic commands:

```bash
java -version
javac -version
```

`java -version` reports the `java` program found via the current shell environment. `javac -version` reports the compiler invoked by the `javac` command. The two commands can point to two different installations.

Starting from Java 9, you can also use:

```bash
java --version
```

To view the system properties of the runtime launched by that command:

```bash
java -XshowSettings:properties -version
```

Look for lines such as `java.version`, `java.runtime.version`, `java.specification.version`, `java.vm.version`, `java.home`, and related properties. This command launches a fresh JVM solely to print information; it does not read the configuration of another already-running Java service.

### 2.3. Checking Executable Paths

If a machine has multiple JDKs, verify where the shell resolves the command.

On Windows PowerShell:

```powershell
Get-Command java -All
Get-Command javac -All
where.exe java
where.exe javac
```

On Linux or macOS:

```bash
type -a java
type -a javac
which -a java
which -a javac
```

The output helps uncover multiple installations in `PATH`, version manager shims, or wrapper scripts. If the first `java` command does not reside in the JDK you intend to use, fix `PATH` or invoke by absolute path to eliminate ambiguity.

`JAVA_HOME` is commonly used by build scripts, IDEs, or services to select a JDK. However, this variable does not guarantee that running `java` in every terminal uses the same installation; `PATH` ordering and application-specific settings can still determine the actual executable.

## 3. Reading Vendor and JVM Implementation Name

Java has multiple distributions. Distributions can package the same Java specification version while differing in vendor, release cadence, patches, options, and supporting tools.

Useful system properties:

| Property | Question Answered |
|---|---|
| `java.vendor` | Who is the vendor of the Java distribution? |
| `java.vendor.url` | Vendor information URL, if declared |
| `java.vm.vendor` | Who is the vendor or implementer of the JVM? |
| `java.vm.name` | What is the JVM implementation name? |
| `java.runtime.name` | What is the distributed runtime environment name? |
| `java.vm.version` | What is the JVM build version? |

For example, `java.vm.name` might contain `OpenJDK 64-Bit Server VM` on HotSpot or the corresponding name on Eclipse OpenJ9. The exact string depends on the distribution. `java.vendor` and `java.vm.vendor` may be identical, though they do not have to be because a JDK vendor can package a JVM developed by another project or organization.

Do not infer the vendor solely from the installation directory name or JAR filenames. Read the properties of the actual runtime, and cross-reference build metadata when you need to identify patches or distribution provenance.

## 4. Reading CPU Architecture and Process Model

### 4.1. Distinguishing Machine, Operating System, and JVM Architectures

Three concepts are often confused:

- **Hardware architecture:** the machine's CPU type, such as x86-64 or ARM64.
- **Operating system architecture:** the OS and userland environment running, which can be 64-bit or 32-bit.
- **JVM process architecture:** the architecture used by the JVM executable. A 32-bit JVM can run on a 64-bit OS if the OS supports it; conversely, a 64-bit JVM requires a compatible 64-bit OS and CPU environment.

The `os.arch` system property typically reflects the architecture recognized by the JVM runtime. Common values include `amd64` or `x86_64` for x86-64, `aarch64` or `arm64` for 64-bit ARM, and other platform-dependent names. Naming can differ across operating systems and vendors.

`os.arch` is not a standardized architecture naming scheme across all JVMs. If you need to distinguish hardware, OS, and process architecture accurately, cross-check Java properties with OS tools.

### 4.2. Related Java Properties

| Property | Meaning and Limitations |
|---|---|
| `os.name` | OS name reported by the runtime |
| `os.version` | OS version reported by the runtime |
| `os.arch` | Architecture recognized by the runtime for the Java process |
| `sun.arch.data.model` | Implementation-specific property on some builds, typically reporting `32` or `64`; not a mandatory Java SE API |
| `java.home` | Runtime directory currently used by the JVM |
| `java.library.path` | Locations where the runtime searches for native libraries under current configuration |

Do not rely on `sun.arch.data.model` in application logic because it is not part of the Java SE specification. When writing applications, prefer standard APIs and use implementation-specific properties only in controlled diagnostic tooling.

### 4.3. Checking from the Operating System

On Linux:

```bash
uname -m
lscpu
getconf LONG_BIT
```

`uname -m` reports the machine architecture presented by the kernel; `lscpu` provides additional CPU and topology details; `getconf LONG_BIT` reports userland bit width per system configuration. Inside containers, commands may show either the container view or host view depending on namespaces and runtime.

On macOS:

```bash
uname -m
```

On Windows PowerShell:

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption, OSArchitecture
Get-CimInstance Win32_Processor | Select-Object Name, AddressWidth, DataWidth
```

To determine which architecture the JVM is running on, check `os.arch` from the JVM itself and compare against OS information. For instance, a machine with an x86-64 CPU does not mean every Java process is 64-bit; a 32-bit JVM can still run on that system.

### 4.4. Available CPUs in a Container

In containers or orchestrated environments, the number of CPUs usable by the JVM may be smaller than the host's physical core count. Limits can come from CPU quotas, cpusets, or container runtime settings. This affects GC thread counts, thread pools, `ForkJoinPool`, and JVM optimization decisions.

In Java, you can observe the processor count reported by the runtime:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("availableProcessors=" + processors);
```

On modern HotSpot, container limit detection and the `-XX:ActiveProcessorCount` option can influence how many CPUs the JVM uses for internal calculations. Support and defaults depend on JDK version, update level, and vendor. Do not compare `availableProcessors()` directly against host physical cores and conclude the JVM misdetected CPUs if the application runs inside a resource-limited container.

## 5. Reading the JVM's Effective Configuration

**Effective configuration** is the state the JVM actually uses after combining all configuration sources. It may include:

- Command-line flags such as `-Xms`, `-Xmx`, `-Xss`, `-XX:+UseG1GC`, or `-XX:MaxRAMPercentage`.
- System properties passed via `-Dname=value`.
- Environment variables readable by the launcher or JVM.
- Default values and ergonomics decisions based on RAM, CPU, container, or runtime version.
- Settings added by scripts, service managers, IDEs, container entrypoints, or deployment platforms.

It is essential to inspect the right process. A command like `java -XshowSettings:properties -version` only describes the fresh JVM created by that command; it cannot substitute for inspecting the live JVM serving real requests.

### 5.1. JVM Options and System Properties

Two common parameter groups:

| Group | Example | Purpose |
|---|---|---|
| JVM options | `-Xms512m`, `-Xmx2g`, `-Xss1m`, `-XX:+UseG1GC` | Tunes heap, stack, GC, and implementation behavior |
| System properties | `-Dapp.env=production`, `-Duser.timezone=UTC` | Passes name/value pairs to applications and libraries via `System.getProperty()` |

Example:

```bash
java -Xms512m -Xmx2g -Dapp.env=production -jar service.jar
```

In this example, `-Xms512m` requests a 512 MB initial heap, `-Xmx2g` sets a 2 GB maximum heap limit, and `-Dapp.env=production` creates the `app.env` system property. Supported units and acceptance of each flag depend on the JVM; check documentation for your active implementation and version.

A system property is not an environment variable. Applications read properties via `System.getProperty("app.env")`, while environment variables are read via `System.getenv("APP_ENV")`. Names and values of the two mechanisms do not synchronize automatically.

### 5.2. Environment Variables Can Inject Additional Options

Several environment variables can affect how the JVM starts:

| Environment Variable | Role |
|---|---|
| `JAVA_HOME` | Commonly used by scripts or tools to select a Java installation; does not automatically govern every `java` command |
| `PATH` | Determines which `java`/`javac` executable the shell finds first |
| `JDK_JAVA_OPTIONS` | On JDK 9 and later, the launcher can prepend these options to the launch command |
| `JAVA_TOOL_OPTIONS` | Can append options when the JVM is created via the VM initialization interface; also useful for embedded JVM apps |
| `_JAVA_OPTIONS` | Variable supported by some implementations, notably HotSpot; should not be treated as a portable interface across all JVMs |
| `JAVA_OPTS` | Variable name commonly adopted by deployment scripts by convention; the Java launcher itself does not process it by default |

For example, a service wrapper might read `JAVA_OPTS` and append it to the `java` command; if you run `java` directly in a terminal, that variable may have no effect. Conversely, `JDK_JAVA_OPTIONS` or `JAVA_TOOL_OPTIONS` can inject flags into the JVM even when they do not appear explicitly on the command line the operator thinks they configured.

Do not place the same option in multiple sources and rely on a universal precedence rule. Processing order and duplicate flag resolution can depend on the launcher, option type, and implementation. When you observe an unexpected value, examine the command line, environment, effective flags, and launch script together.

## 6. Inspecting a Running JVM with jcmd

On JVMs supporting the Attach API and corresponding JDK tools, `jcmd` is a useful way to inspect the configuration of a live process.

List Java processes:

```bash
jcmd -l
```

Suppose the application PID is `24680`; you can inspect:

```bash
jcmd 24680 VM.version
jcmd 24680 VM.command_line
jcmd 24680 VM.flags -all
jcmd 24680 VM.system_properties
jcmd 24680 VM.info
```

| Command | Information to Look For |
|---|---|
| `VM.version` | Running JVM version |
| `VM.command_line` | Command line info recorded by the JVM |
| `VM.flags -all` | VM flag values, including many default and effective flags |
| `VM.system_properties` | Process system properties |
| `VM.info` | Summary of JVM and runtime environment per implementation |

Available commands and data fields can vary by JDK/implementation. Run `jcmd 24680 help` to see commands supported by the target process. Attach may be restricted by user permissions, security configuration, containers, or startup options; run the tool with appropriate permissions and in the same OS/namespace context when needed.

On HotSpot, `jcmd PID VM.flags -all` is particularly useful when verifying flag values such as `InitialHeapSize`, `MaxHeapSize`, `UseG1GC`, `ActiveProcessorCount`, or memory percentages. Do not assume every flag exists or carries the same name on a different JVM.

### 6.1. Inspecting Configuration Before Launching the Application

To inspect groups of settings when launching a fresh JVM:

```bash
java -XshowSettings:all -version
```

You can choose narrower scopes:

```bash
java -XshowSettings:properties -version
java -XshowSettings:vm -version
java -XshowSettings:system -version
```

The availability of `-XshowSettings` categories depends on the JDK version. They are useful for testing a new launch configuration, though if an application runs under a service manager or container, you still need to inspect the command line and state of the actual application process.

On HotSpot, you can print final flag values at startup:

```bash
java -XX:+PrintFlagsFinal -version
```

This is a HotSpot- and compatible-build option; it is not a portable flag across all JVMs. Output can be long, so filter by the flag names under investigation. When inspecting an already-running process, prefer attach diagnostic commands if supported by the implementation.

## 7. Reading Runtime Information from Inside the Application

An application can log a set of diagnostic details at startup. This is helpful when logs are centralized and each instance may run on a different image or node.

The following example uses standard Java APIs to read system properties, VM input arguments, and basic runtime details:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.RuntimeMXBean;

public class RuntimeFingerprint {
    public static void main(String[] args) {
        String[] keys = {
            "java.version",
            "java.runtime.version",
            "java.specification.version",
            "java.vendor",
            "java.vm.name",
            "java.vm.vendor",
            "java.vm.version",
            "java.home",
            "os.name",
            "os.version",
            "os.arch",
            "sun.arch.data.model"
        };

        for (String key : keys) {
            System.out.printf("%s=%s%n", key, System.getProperty(key));
        }

        Runtime runtime = Runtime.getRuntime();
        System.out.println("availableProcessors=" + runtime.availableProcessors());
        System.out.println("maxHeapBytes=" + runtime.maxMemory());

        RuntimeMXBean vm = ManagementFactory.getRuntimeMXBean();
        System.out.println("vmName=" + vm.getVmName());
        System.out.println("vmVendor=" + vm.getVmVendor());
        System.out.println("vmVersion=" + vm.getVmVersion());
        System.out.println("vmInputArguments=" + vm.getInputArguments());
    }
}
```

`RuntimeMXBean.getInputArguments()` returns the arguments passed to the JVM as reported by the management runtime; it does not necessarily include all settings computed from defaults or every external source. `Runtime.availableProcessors()` and `Runtime.maxMemory()` offer useful process-level views, but do not replace detailed flag data when deep diagnosis is needed.

The `sun.arch.data.model` property is not a mandatory standard property. If unsupported by the runtime, the result may be `null`. In systems that must support multiple JVMs, gracefully accept that optional properties may be absent.

Do not log all system properties or environment variables indiscriminately to public logs. Some values may contain internal paths, identifiers, endpoints, or sensitive application-set data. Select a specific allowlist of needed properties and control log access.

## 8. Cross-Checking Effective Memory and CPU Configuration

### 8.1. Maximum Heap Is Not Total Process RAM

`-Xms` and `-Xmx` flags are commonly used to configure initial and maximum heap. However, a Java process also uses Metaspace, thread stacks, code cache, direct buffers, native libraries, and internal JVM structures. Therefore, `-Xmx2g` does not mean the process will consume at most 2 GB of RAM.

On HotSpot, flags like `MaxRAMPercentage`, `InitialRAMPercentage`, and container limit detection can influence how the JVM computes heap when `-Xmx` is not set explicitly. Actual values must be confirmed via effective flags and process metrics.

### 8.2. CPU Count Affects Runtime Configuration

The JVM may choose GC thread counts, parallelism levels, or certain pool sizes based on the CPU count recognized by the runtime. Inside containers, `availableProcessors()` may reflect the allocated CPU limit, or the value may be overridden by an option such as `-XX:ActiveProcessorCount` on HotSpot.

If an application sizes thread pools based on `Runtime.availableProcessors()`, understand which JVM and limit environment that number comes from. A thread pool sizing formula based on host physical cores can be far too large for a container allocated only a fraction of a CPU.

## 9. Practical Diagnostic Workflow

When an application behaves differently from the development environment, gather information in this order:

1. **Identify the executable:** check `PATH`, `JAVA_HOME`, `Get-Command`/`where.exe`, or `type -a` to see which `java` and `javac` commands are invoked.
2. **Read version and vendor:** collect `java -version`, `java.vendor`, `java.vm.vendor`, `java.vm.name`, `java.runtime.version`, and `java.vm.version`.
3. **Identify process architecture:** read `os.arch`, data model property if available, and cross-check against OS information.
4. **Inspect the live process configuration:** use `jcmd PID VM.command_line`, `VM.flags -all`, and `VM.system_properties` when supported by the JVM.
5. **Check resource limits:** compare heap flags, `availableProcessors()`, container limits, and OS memory/CPU metrics.
6. **Compare the build environment:** inspect `javac -version`, `--release` options, dependencies, and packaged runtime image.
7. **Keep comparable traces:** record version, vendor, architecture, critical flags, and resource limits for each deployment.

### Example: Same Source Code, Two Different Execution Environments

Suppose the development environment reports Java 21, 64-bit HotSpot, 8 available processors, and a 4 GB max heap. The production container reports Java 17, one available processor, and a 768 MB max heap. The exact same artifact might:

- Fail to run if bytecode or APIs require Java 21.
- Run with lower parallelism because the runtime sees only one processor.
- Experience GC pressure sooner because the maximum heap is smaller.
- Exhibit different behavior if vendor, default GC, or JVM flags differ.

When discrepancies appear, compare the runtime data of each process and isolate whether the change comes from version, vendor, architecture, container limits, or launch flags. Avoid changing multiple flags at once before collecting baseline metrics for comparison.

## 10. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `JAVA_HOME` guarantees which JVM is running | It usually guides tools or scripts; verify the actual executable and live process properties |
| `java -version` in a terminal describes the running service | The command launches a new JVM; use `jcmd` or service-logged details to inspect the existing process |
| `java.version` and `java.vm.version` are always identical | One refers to the runtime/platform, while the other refers to the JVM build |
| `java.vendor` and `java.vm.vendor` are always the same | The Java distribution and JVM implementation can come from different vendors |
| `os.arch` is always the exact physical CPU name | It reflects the architecture recognized by the runtime; cross-check with OS and process details |
| A 64-bit CPU machine guarantees a 64-bit JVM | A JVM can run as a 32-bit process on a 64-bit OS if supported |
| `-Xmx` limits RAM for the entire process | It only limits the heap; the process also uses native memory and other regions |
| `JAVA_OPTS` is always read by the Java launcher | It is usually a script convention; the launcher has its own mechanisms like `JDK_JAVA_OPTIONS` |
| Flags written in a config file are the active values | Verify command line, environment, runtime flags, and resource limits after the application starts |

## 11. Knowledge Self-Check

1. What different things do `java.version`, `java.runtime.version`, and `java.vm.version` describe?
2. Why can `java -version` and `javac -version` return information from two different installations?
3. Distinguish `java.vendor`, `java.vm.vendor`, and `java.vm.name`.
4. What does `os.arch` tell you? Why must it be cross-checked with OS and process architecture?
5. Under what circumstances can an x86-64 machine run a 32-bit JVM?
6. Distinguish JVM options such as `-Xmx` from system properties such as `-Dapp.env=production`.
7. What are the roles of `JAVA_HOME`, `PATH`, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, and `JAVA_OPTS`?
8. Why is `jcmd PID VM.flags -all` more valuable than looking only at an expected launch command?
9. Why is maximum heap not equal to the RAM limit of the entire Java process?
10. How can container CPU quotas affect `Runtime.availableProcessors()` and thread pools?

## 12. Takeaways

To understand what environment a Java application is running in, identify the right process and gather runtime version, JVM version, vendor, process architecture, system properties, JVM flags, and resource limits. `java -version` and `-XshowSettings` are useful for inspecting a fresh launch; `jcmd` alongside application-logged details helps observe the live process. When comparing two environments, use the same dataset to pinpoint differences affecting compatibility, memory, CPU, and runtime behavior.
