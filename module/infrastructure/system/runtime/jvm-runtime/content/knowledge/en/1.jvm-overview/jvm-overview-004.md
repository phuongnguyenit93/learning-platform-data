# Platform Independence and Compatibility Boundaries

## 1. What Does "Write Once, Run Anywhere" Really Mean?

Java is often introduced with the principle **Write Once, Run Anywhere (WORA)**—write a program once and run it across multiple operating systems and hardware architectures. This principle stems from how Java decouples source code from platform-specific machine code.

When compiling a Java program, `javac` produces bytecode in `.class` files. Bytecode follows the format and instruction set described in the Java Virtual Machine Specification (JVMS). Each platform has a JVM implementation suited to its operating system and CPU architecture. The JVM loads, verifies, and executes bytecode via an interpreter, JIT compiler, or a combination of both.

```mermaid
flowchart TD
    A["Java source code (.java)"] --> B["javac"]
    B --> C["Bytecode (.class / JAR)"]
    C --> D["JVM on Windows"]
    C --> E["JVM on Linux"]
    C --> F["JVM on macOS"]
    D --> G["Machine code and Windows services"]
    E --> H["Machine code and Linux services"]
    F --> I["Machine code and macOS services"]
    G --> J["Target CPU / hardware"]
    H --> K["Target CPU / hardware"]
    I --> L["Target CPU / hardware"]
```

Bytecode does not directly embed native machine instructions for Intel, AMD, or ARM. It describes operations at the virtual machine level, such as pushing values onto the operand stack, invoking methods, creating objects, and branching. The JVM on each platform is responsible for carrying out those operations in a manner suited to its environment.

For example, the same `Greeting.class` file can be packaged in a JAR and moved to a Linux or Windows machine. If the target machine has a JVM compatible with the class file version and the program uses only APIs, libraries, and resources available on the target machine, the program can run without recompiling source code.

This does not mean a Java file can run on any machine regardless of environment. WORA is **conditional portability**: the target platform must supply a compatible Java environment, and the program must avoid assumptions specific to an OS, CPU, or deployment configuration.

## 2. The Layers That Enable Platform Independence

Java's portability can be viewed across four layers.

### 2.1. Java Language and Compiler

The Java Language Specification (JLS) defines syntax, data types, type conversion rules, exception handling, expressions, and language semantics. The compiler translates valid source code into bytecode.

Java source code is not compiled directly into a single machine-code executable for all CPUs. The compiler generates an intermediate format that compatible JVMs can understand.

### 2.2. Bytecode and the JVM Contract

The JVMS specifies the class file format, bytecode instruction set, class loading and linking, bytecode verification, execution model, and specific virtual machine behaviors.

For example, the `invokevirtual` bytecode instruction represents a method call using dynamic dispatch. The JVM can interpret that instruction or compile it into an optimized machine instruction sequence for the current CPU. The Java program does not need to know what that concrete machine instruction sequence is.

Portability is preserved when the class file conforms to a format supported by the target JVM and the bytecode can be executed according to JVMS semantics.

### 2.3. Java Platform API

An application typically does not rely solely on language syntax; it also invokes APIs such as:

- `java.lang` for objects, strings, exceptions, and foundational components.
- `java.util` for collections, locale, and utilities.
- `java.nio.file` for path and file operations.
- `java.time` for dates, times, and time zones.
- `java.net` for network connections.
- `java.util.concurrent` for synchronization and task execution.

Java SE APIs are specified so applications can rely on a common contract. However, a common contract does not force every operating system to share the same configuration, resources, or results in environment-dependent areas such as default time zone, file permissions, or trust stores.

### 2.4. JVM and the Operating System

The JVM hides many hardware and OS differences while utilizing underlying platform services. These services include memory allocation, thread creation, I/O, system clocks, networking, signals, and loading native libraries.

JVM implementations can differ in interpreters, JIT compilers, garbage collectors, memory management, startup flags, and diagnostic tools. They must honor their respective Java contracts, but do not necessarily share identical performance or internal mechanics.

## 3. Conditions Required for a Java Program to Run on Another Platform

An application achieves solid portability when it satisfies all of the following conditions:

1. **Compatible JVM present:** the target OS and CPU architecture have a suitable JVM distribution.
2. **Sufficiently recent runtime version:** the JVM understands the class file version and features used by the program.
3. **APIs available:** the classes and methods called by the program exist in the Java platform or bundled libraries.
4. **Compatible dependencies:** JARs, modules, native libraries, and plugins can all be loaded in the target environment.
5. **No faulty OS assumptions:** paths, permissions, shells, filenames, charsets, and environment-dependent behaviors are handled appropriately.
6. **Required resources available:** configuration, certificates, fonts, data directories, network ports, and process permissions are prepared.

If any condition is unmet, the bytecode may still be completely valid, yet the application fails to start or behaves differently than expected.

## 4. Common Boundaries of Platform Independence

### 4.1. Operating System and Filesystem Differences

Operating systems have different rules regarding paths, filenames, permissions, and process operations.

For example:

- Windows typically uses backslashes in path representations, whereas Linux and macOS typically use forward slashes.
- Filesystems may be case-sensitive or case-insensitive. `Config.json` and `config.json` can be two distinct files on one system while pointing to the same file on another.
- File permissions, file locking, execute permissions, and deleting open files vary across platforms.
- Shell commands such as `dir`, `ls`, `copy`, `cp`, or `rm` do not share identical syntax and do not exist on every machine.
- Passing environment variables, spawning child processes, and sending termination signals depend on the OS.

The following snippet breaks easily across platforms:

```java
File config = new File("C:\\app\\config\\settings.json");
```

It hardcodes a Windows path. Use Java's path API so the system selects the appropriate separator rules:

```java
import java.nio.file.Files;
import java.nio.file.Path;

public class ConfigLocation {
    public static void main(String[] args) throws Exception {
        Path config = Path.of(
            System.getProperty("user.home"),
            "app",
            "config",
            "settings.json"
        );

        if (Files.exists(config)) {
            System.out.println("Found: " + config.toAbsolutePath());
        }
    }
}
```

`Path` and `Files` avoid manual separator concatenation. However, they cannot guarantee the directory always exists or the process always has read permissions. The application must still handle `IOException`, verify permissions, and clearly define where data is stored.

This example uses `Path.of`, introduced in Java 11. If the application needs to support Java 8, `Paths.get` can be used to construct paths.

### 4.2. Charset, Locale, and Time Zone

A program may run on every JVM yet still read or write corrupted data if it relies on the default charset.

For instance, the same Vietnamese string can suffer character corruption when one machine uses UTF-8 and another uses a different default charset. For exchanged data, specify the charset explicitly:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String message = "Xin chào JVM";
Files.writeString(
    Path.of("message.txt"),
    message,
    StandardCharsets.UTF_8
);

String restored = Files.readString(
    Path.of("message.txt"),
    StandardCharsets.UTF_8
);
```

`Files.writeString` and `Files.readString` were also introduced in Java 11. For a Java 8 baseline, use `Files.write` and `Files.readAllBytes`, converting bytes using an explicitly specified charset.

The default locale can also change number formatting, date formatting, and string comparisons. If data requires stable formatting for protocols or machine-readable logs, specify an appropriate locale:

```java
import java.util.Locale;

double amount = 1234.5;
String stable = String.format(Locale.ROOT, "%.2f", amount);
System.out.println(stable); // 1234.50
```

When displaying to end users, use the user's selected locale rather than forcing `Locale.ROOT` everywhere.

The machine's default time zone can also differ. When storing the timestamp of an event, it is usually better to store an absolute point in time such as `Instant`, and then explicitly convert to the display time zone:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant recordedAt = Instant.now();
ZonedDateTime inVietnam =
    recordedAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
```

Do not assume `ZoneId.systemDefault()` is identical across development environments, servers, containers, and user machines.

### 4.3. CPU Architecture and Native Library Differences

Java bytecode is independent of the CPU instruction set, whereas native libraries are not necessarily so. A library compiled for Windows x64 cannot be loaded as if it were a Linux ARM64 library.

Java Native Interface (JNI) enables Java code to call native code. Applications using JNI may require multiple builds of a library per OS and architecture:

```java
public final class NativeCodec {
    static {
        System.loadLibrary("nativecodec");
    }

    public native byte[] encode(byte[] input);
}
```

`System.loadLibrary` instructs the JVM to search for the native library according to platform rules. If the library is absent, targets the wrong architecture, lacks dependent native libraries, or has an ABI mismatch, the application can encounter `UnsatisfiedLinkError` or library load failures.

When using JNI or native access APIs, make sure to:

- Build and distribute the right binaries for each supported OS/architecture.
- Verify the architecture of the JVM process and the library.
- Check dependent native libraries and library search paths.
- Isolate native code behind a Java API layer so the rest of the application does not depend on platform details.

Modern Java native access APIs also do not eliminate dependencies on ABI, memory addresses, OS libraries, and machine architecture. They change how Java represents and controls that interaction.

### 4.4. Binary Data and Byte Order Differences

Java clearly defines the sizes and semantics of primitive types, keeping numeric code independent of how a CPU natively represents certain data types. However, when reading or writing binary formats, the program must follow the byte order of that format.

For example, `ByteBuffer` uses big-endian by default. If a protocol specifies little-endian, set it explicitly:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer packet = ByteBuffer.allocate(4)
    .order(ByteOrder.LITTLE_ENDIAN);

packet.putInt(0x12345678);
byte[] bytes = packet.array();
```

Avoid using `ByteOrder.nativeOrder()` for file formats or protocols that must remain stable across machines, unless the format is explicitly defined in native byte order. Let the data specification dictate byte order.

### 4.5. Relying on JVM- or JDK-Specific Behavior

Not every class available inside a JDK is a stable, public Java SE API. Applications using internal packages like `sun.*` or `com.sun.*` might run on one JDK and fail after an upgrade or vendor switch.

Other risks include:

- Relying on JVM flags specific to a single implementation.
- Relying on unspecified heap layouts, object layouts, or JIT behaviors.
- Relying on exact exception messages, thread execution order, or specific GC timing.
- Using reflection to access internal members not opened by modules.
- Assuming a specific garbage collector, JIT algorithm, or class loading scheme exists on every JVM.

Prefer documented public APIs. If you must use features specific to one JVM, document the supported runtime, encapsulate that condition, and test during upgrades.

## 5. Java Version Compatibility

Platform independence and version compatibility are related but distinct issues. A program may run on multiple operating systems while supporting only specific Java versions.

### 5.1. Class File Versions

Each Java release has a corresponding class file version. The JVM checks this version when loading classes. If a class file is newer than the runtime supports, the JVM typically throws `UnsupportedClassVersionError`.

Some common milestones:

| Java version | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

For example, code compiled with JDK 21 (class file major version 65) cannot by default run on Java 17, which supports up to major version 61.

You can check the runtime version:

```bash
java -version
```

Check the class file version:

```bash
javap -verbose -classpath out com.acme.Main
```

In the output, locate the `major version` line. This command helps distinguish bytecode version incompatibility from missing classes or dependency issues.

### 5.2. Compiling for an Older Java Target

When using a newer JDK while needing to ship an application for an older Java version, use the `--release` option:

```bash
javac --release 17 -d out src/com/acme/Main.java
```

The `--release 17` option instructs the compiler to enforce the language rules, class file format, and Java SE APIs corresponding to release 17 (within the scope supported by the current JDK). This reduces the risk of accidentally calling an API introduced only in a newer JDK.

Three options are often confused:

| Option | Meaning |
|---|---|
| `--source N` | Accepted syntax/language version |
| `--target N` | Generated class file version |
| `--release N` | Combines language level, class file version, and Java SE APIs for release N |

Setting `-target` alone does not prevent source code from calling newer APIs. Thus, on modern JDKs, `--release` is generally the clearer choice for controlling the baseline.

### 5.3. Preview Features and Modules

Some Java releases provide preview features to test language or VM capabilities. Bytecode using preview features typically requires the matching release runtime and the `--enable-preview` option. Preview bytecode should not be treated as a long-term compatible release format.

Modular applications also depend on module descriptors, module graphs, and module APIs available at runtime. When deploying on a custom runtime image, ensure all required modules and service providers are included in the image.

### 5.4. Library and Dependency Compatibility

An application may be compiled for the right version yet still fail when a dependent library requires a newer JDK, uses an incompatible native library, or introduces API changes.

Make sure to verify:

- Minimum Java version of the application.
- Minimum Java version of each library.
- Bytecode version of packaged classes.
- APIs removed, changed, or repackaged across JDK releases.
- Module names, package exports, and reflection requirements.
- Native dependencies, plugins, and external tools invoked by the process.

Full compatibility cannot be inferred solely from the class file version of the main class.

## 6. Distinguishing Types of Compatibility

When describing an application as "Java compatible," specify which kind of compatibility is being evaluated.

| Compatibility type | Question to answer | Example failures |
|---|---|---|
| Source compatibility | Does the source code compile with the target compiler/Java version? | Syntax or API not present in the target release |
| Binary compatibility | Do compiled class files link and run with target libraries/runtime? | `NoSuchMethodError`, `NoClassDefFoundError` |
| Behavioral compatibility | Does the program preserve expected results and business rules? | Differences in locale, time zone, file permissions, or processing order |
| Operational compatibility | Can the application start, be observed, and be managed in the deployment environment? | Missing certificates, environment variables, native libraries, or system permissions |
| Performance compatibility | Do resources and latency meet targets on the new platform? | Changes in startup time, GC pauses, or throughput |

A change can preserve binary compatibility while breaking behavioral compatibility. For example, a method still exists and the program links fine, yet a change in the server's default time zone alters date reports.

Similarly, a program may run correctly on two JVMs yet show different startup times or latencies because JIT, GC, CPU, memory, and system load differ.

## 7. What Does the JVM Guarantee and Not Guarantee?

The JVM specification and Java platform specifications establish vital contracts: bytecode semantics, type checking, exception handling, the Java Memory Model, and specified API behavior. A compliant implementation must honor the contracts applicable to it.

However, the specification does not require every JVM to:

- Generate identical machine code after JIT.
- Use the same garbage collector algorithm or configuration.
- Have identical RAM usage, CPU usage, or startup time.
- Schedule threads in the same order.
- Trigger GC at the same times or have identical pause durations.
- Expose identical vendor-specific flags.
- Have identical devices, directories, certificates, or OS services available.

For instance, the Java Memory Model defines synchronization relationships and behaviors multithreaded programs are allowed to observe. It does not guarantee thread A always runs before thread B. If code relies on accidental ordering produced by a scheduler, results can vary across machines.

GC is also part of the runtime. One collector may optimize throughput, while another prioritizes latency or memory footprint. These choices affect performance and operational characteristics, but must not alter the Java semantics observed by the program under the platform contract.

Therefore, bytecode portability does not equate to performance uniformity. Systems with latency, throughput, or memory footprint requirements must be measured on the exact target architecture and runtime.

## 8. Designing Applications for Better Portability

### 8.1. Prefer Specified Java APIs

Use public Java SE APIs for files, time, networking, collections, concurrency, and cryptography. Avoid accessing internal JDK packages or relying on uncommitted implementation details.

### 8.2. Externalize Environment Assumptions as Configuration

Do not hardcode paths, hostnames, ports, data directories, charsets, or time zones. Read those values from deployment configuration and validate them immediately at startup.

For example, instead of assuming the data directory is always `C:\\app\\data`, read the path from configuration, convert it to a `Path`, verify permissions, and create the directory if application policy allows.

### 8.3. Specify Data Formats Explicitly

For exchanged data, explicitly define:

- Charset, typically UTF-8.
- Byte order for binary data.
- Timestamp format and time zone.
- Decimal point and separator rules.
- Line ending convention if required by the format.
- Name normalization and data comparison rules.

Do not let machine defaults become an implicit part of a protocol.

### 8.4. Isolate Platform Dependencies

If the application must invoke external programs, use JNI, or perform OS-specific operations, place that logic behind a Java interface. Separate implementations can be supplied for Windows, Linux, or macOS while business logic calls only the common interface.

Example:

```java
public interface NativeCompressor {
    byte[] compress(byte[] input);
}
```

Implementations can be chosen via deployment configuration or the service provider mechanism. The rest of the application does not need to know where the native library lives or how it is packaged.

### 8.5. Choose and Document a Java Baseline

Determine the minimum supported Java version, use `--release` when compiling, and verify dependency versions. Do not rely on having the latest JDK on a developer workstation to assume production compatibility.

### 8.6. Test Across a Realistic Environment Matrix

A test matrix should reflect the environments where users or systems will deploy:

| Test axis | Example choices |
|---|---|
| Operating system | Windows, Linux, macOS |
| Architecture | x86-64, ARM64 |
| Java version | Baseline version and supported versions |
| Runtime vendor | Organization-approved JDK distributions |
| Locale and timezone | Supported locales; UTC and business time zones |
| Filesystem | Case-sensitive and case-insensitive filesystems |
| Deployment | Physical host, VM, or container |

You do not necessarily have to test every combination if the matrix is too large. Choose representative combinations, prioritize environments with high-risk differences, and test all officially supported platforms thoroughly.

## 9. Investigation Workflow When an App Works on One Machine but Fails on Another

When a Java application fails on only one environment, investigate layer by layer rather than immediately blaming JVM incompatibility.

### Step 1: Capture Runtime and Platform Details

Collect Java version info and environment properties:

```bash
java -version
java -XshowSettings:properties -version
```

Pay attention to properties such as:

- `java.version`
- `java.vendor`
- `java.vm.name`
- `os.name`
- `os.arch`
- `file.encoding`
- `user.language`
- `user.timezone`

These values help compare environments, though they do not replace checking actual deployment configuration.

### Step 2: Check Class Files and Dependencies

If you encounter `UnsupportedClassVersionError`, check the runtime version and class major version using `javap -verbose`. If you encounter `NoSuchMethodError` or `NoClassDefFoundError`, inspect library versions, classpath/module path, and class loading order.

### Step 3: Check Resources and OS Assumptions

If you encounter `NoSuchFileException`, `AccessDeniedException`, or config read errors, check absolute paths, working directory, process user permissions, filenames, and case sensitivity.

If text data has garbled characters, check charsets on both the read and write sides. If displayed timestamps are wrong, check time zones and locales.

### Step 4: Check Native Libraries

If you encounter `UnsatisfiedLinkError`, identify the library being loaded, search paths, JVM architecture, library architecture, and dependent native libraries. Do not just check whether the library filename exists.

### Step 5: Check Operational and Performance Differences

If the application starts but runs slowly or exhibits different GC pauses, collect the appropriate runtime data: GC logs, thread dumps, heap dumps, or Java Flight Recorder recordings. Compare using identical load scenarios and target configurations.

Within the JVM runtime module, these tools help separate correctness bugs from differences in JIT, GC, thread scheduling, memory allocation, or system resources.

## 10. End-to-End Example: Migrating an Application to Linux ARM64

Suppose an application is developed on Windows x86-64 and runs smoothly there. When deployed to Linux ARM64, the application fails at startup.

Analysis approach:

1. **Bytecode:** check whether class files fall within the Java version supported by the Linux ARM64 JVM. Standard Java bytecode does not need CPU-specific recompilation.
2. **Runtime:** verify the proper JDK/JVM for Linux ARM64 is installed and meets the application's baseline.
3. **Native libraries:** locate any JNI libraries or native dependencies. Windows x86-64 binaries cannot be used directly on Linux ARM64.
4. **Paths:** remove hardcoded Windows paths; check working directory and read/write permissions.
5. **Filenames:** check case-sensitivity differences for package names, resources, and configuration files.
6. **Charset and timezone:** verify server locale, encoding, and time zone settings.
7. **Performance:** if the application runs with different latency, measure JIT, GC, threads, and I/O under representative load.

The outcome may be that most of the Java application runs unchanged bytecode, while one native module must be recompiled, path configuration must be fixed, and the test suite needs Linux test cases added.

This is a classic illustration of WORA's boundaries: the JVM brings portability to bytecode and standard APIs, whereas components tied to the OS, architecture, or configuration still require dedicated handling.

## 11. Myths to Avoid

| Myth | Reality |
|---|---|
| "With bytecode, it runs on every machine." | The target machine needs a compatible JVM, matching class file version, APIs, and complete dependencies. |
| "Java does not depend on the operating system." | The JVM abstracts many details, yet APIs and applications still interact with filesystems, processes, networks, locales, and OS services. |
| "Same bytecode means same performance." | JIT, GC, CPU, memory, I/O, and the scheduler can create significant differences. |
| "Compiling with a newer JDK using `-target` is enough." | You also need to control allowed APIs; `--release` is generally more appropriate. |
| "Every JAR is platform-independent." | A JAR can contain native libraries or platform-dependent code. |
| "Two JVMs running the same Java version must share identical flags and tools." | Standard APIs share a common contract; vendor-specific options, collectors, and tools can differ. |

## 12. Key Takeaways

Java achieves platform independence through bytecode and the JVM contract. The compiler produces intermediate class files; the JVM on each OS and architecture executes those class files via an interpreter or JIT while providing runtime services such as memory management, GC, threads, and I/O.

Portability holds only when the target environment provides a compatible JVM, Java version, APIs, and dependencies, and when the program does not rely on unguaranteed assumptions about the OS, native libraries, locale, time zone, or machine configuration.

When designing and operating applications, define a clear Java baseline, use standard APIs, explicitly specify data formats, isolate platform dependencies, and test on supported operating systems and architectures. When errors occur, inspect the runtime, class files, dependencies, system resources, and JVM observability data before blaming Java compatibility.
