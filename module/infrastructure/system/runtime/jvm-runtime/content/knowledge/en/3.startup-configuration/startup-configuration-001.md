# The Java Launcher and Steps to Create a JVM Process

When running a Java program, the `java` command starts an operating system process, loads the Java runtime environment into that process, creates a Java Virtual Machine (JVM), and then instructs the JVM to load and execute the application's entry point. This sequence of operations connects startup configuration to the rest of the runtime: class loading, bytecode execution, JIT compilation, memory management, garbage collection, and thread management.

Understanding the startup process helps answer common questions: Why can't the program find the main class? Why is a JVM option rejected? Which memory region does `-Xmx` limit? Why does the process keep running even after the `main` method has finished? The answers lie in distinguishing between the launcher, the OS process, and the JVM.

## 1. Distinguishing the Java Launcher, Process, and JVM

The **Java launcher** is the native program that the user invokes with the `java` command. The executable is typically named `java.exe` on Windows and `java` on Linux or macOS. The launcher reads arguments, determines which runtime to use, handles the launch mode, and initializes the JVM.

An **operating system process** is the unit created by the OS when running the `java` program. This process has a virtual address space, native code, OS threads, and resources such as files and sockets. The JVM is typically initialized inside that exact process.

The **JVM** is the Java bytecode execution environment. The JVM manages the heap, class metadata, Java threads, garbage collector, interpreter, JIT compiler, and other runtime structures. The JVM is not synonymous with the entire process: the process also contains the launcher, native libraries, native memory, and OS-level components.

Therefore, in a standard run:

- The operating system creates a process to run the `java` program.
- The launcher initializes a JVM inside that process.
- The JVM runs the application and its threads.
- When the JVM terminates, the `java` process also terminates and returns an exit code to the operating system.

A native program can also embed a JVM through the JNI Invocation API. In that case, the native program already has a process first, and then calls an API such as `JNI_CreateJavaVM` to create the JVM inside the process. This is a different usage pattern from the user directly invoking the `java` command.

## 2. Launcher Syntax and Launch Modes

The launcher supports several primary command forms:

```text
java [options] <mainclass> [args...]
java [options] -jar <jarfile> [args...]
java [options] -m <module>[/<mainclass>] [args...]
java [options] <source-file> [args...]
```

The first form runs a class with an entry point method. The `-jar` form runs an application packaged in a JAR. The `-m` or `--module` form runs a module on the module path. Source-file mode allows running a Java source file directly on JDK versions that support this mode.

The launcher distinguishes **launcher/JVM options** from **application arguments** based on the position of the entry point. Options such as `-Xmx` and `-D` must appear before the class name, `-jar`, or `-m`. Arguments appearing after the entry point are passed to the application and appear in `main(String[] args)`.

Example:

```bash
java -Xms128m -Xmx512m -Dapp.env=dev -cp out com.example.Hello one two
```

In the command above:

| Component | Meaning |
|---|---|
| `-Xms128m` | Sets the initial heap size according to the JVM configuration. |
| `-Xmx512m` | Sets the maximum limit of the Java heap. |
| `-Dapp.env=dev` | Creates a system property `app.env` with value `dev`. |
| `-cp out` | Adds the `out` directory to the class path. |
| `com.example.Hello` | The class requested by the launcher to run. |
| `one two` | Two application arguments, passed into the `args` array. |

Common option groups:

| Group | Example | Primary Effect |
|---|---|---|
| Entry point selection | `-jar`, `-m` | Selects a JAR or module as the application to run. |
| Class/module lookup | `-cp`, `--class-path`, `-p`, `--module-path` | Specifies where to locate classes or modules. |
| System property | `-Dname=value` | Provides configuration readable via `System.getProperty`. |
| Memory | `-Xms`, `-Xmx` | Configures initial heap and maximum heap limit. |
| Threads | `-Xss` | Configures stack size for Java threads according to the JVM implementation. |
| Advanced options | `-XX:...` | Tunes GC, JIT, logging, and specific JVM implementation details. |

`-X` and `-XX` are often implementation-dependent options. Syntax or behavior can differ across JVM vendors and versions. When deploying an application, verify options against the exact JDK version in use rather than assuming all JVMs support them identically.

### 2.1 Class Path, JAR, and Module Path

The **class path** is a list of directories or JARs that the class loader uses to locate classes via the class path mechanism. It can be set with `-cp` or `--class-path`:

```bash
# Linux/macOS
java -cp "out:lib/*" com.example.Main

# Windows
java -cp "out;lib/*" com.example.Main
```

On Windows, the separator between class path entries is a semicolon (`;`); on Linux and macOS, it is a colon (`:`). Quotation marks help the shell handle paths containing special characters or spaces.

With `-jar`, the launcher reads the `Main-Class` attribute in the JAR's manifest to determine the main class:

```bash
java -Dapp.env=prod -jar app.jar one
```

In this mode, a class path provided by `-cp` or `CLASSPATH` is not used to locate application classes as it is when running a class directly. If the application needs dependency libraries, you can package them, declare an appropriate class path in the manifest, or choose a different launch method.

The **module path** is used to locate Java modules. Example:

```bash
java --module-path mods -m com.example.app/com.example.Main
```

The launcher requests to run the `com.example.Main` class in module `com.example.app`. The module system performs module resolution and checks dependencies and access rules according to module rules before the application runs.

### 2.2 Environment Variables and Argument Files

The `java` command is located via `PATH`. `JAVA_HOME` is commonly used by scripts and build tools to locate the JDK directory, but typing `java` in a terminal still depends on the executable found on `PATH`.

The `JDK_JAVA_OPTIONS` variable allows adding options that the launcher prepends to the command line. This is useful when a deployment environment needs to apply default configurations. Because environment variables affect multiple runs in the same environment, you should check it when actual behavior differs from the command written in a script.

When the command line is long, arguments can be placed in an argument file and passed using the `@` prefix:

```text
# jvm.args
-Xms128m
-Xmx512m
-Dapp.env=staging
-cp
out
com.example.Main
```

```bash
java @jvm.args
```

The launcher expands the argument file contents into launch arguments. When investigating configuration, inspect the invocation command, argument files, and relevant environment variables together; reading only a shortened command line can miss options that are actually applied.

## 3. Steps from the `java` Command to Application Execution

The diagram below illustrates the conceptual flow. Internal details and initialization order of certain components may vary by JVM version or vendor.

```mermaid
flowchart TD
    A[Shell, service manager, or deployment tool] --> B[OS creates the java process]
    B --> C[Launcher reads arguments and environment variables]
    C --> D[Select runtime image and parse launch mode]
    D --> E[Initialize JVM via Invocation API]
    E --> F[Initialize runtime subsystems]
    F --> G[Prepare to load entry-point class/module]
    G --> H[Load, link, and initialize required classes/modules]
    H --> I[Invoke the main method]
    I --> J[Application runs: bytecode, JIT, GC, and threads]
    J --> K[Shutdown hooks and cleanup on JVM termination]
```

### Step 1: OS Creates the Native Process

When a user, script, service manager, or deployment tool invokes `java`, the operating system locates the corresponding executable and creates a process to execute it. The OS maps the native program and required libraries into the process's address space.

At this point, the process exists, but the Java application is not running yet. This is why failures can occur even before `main` is called: the executable does not exist, execute permissions are insufficient, a native library fails to load, or the runtime environment is invalid.

### Step 2: Launcher Reads and Interprets Configuration

The launcher reads the arguments, processes argument files, inspects options added via `JDK_JAVA_OPTIONS`, and determines the launch mode. It needs to know whether the application is being launched from a class name, JAR, module, or source file.

The launcher also determines the runtime image and JVM library to use. Because of this, two terminals can run two different Java versions if `PATH`, `JAVA_HOME`, launch scripts, or service configurations differ.

Several errors are detected at this stage, such as invalid options, missing required arguments, or failure to find the specified JAR file.

### Step 3: Launcher Creates the JVM Inside the Process

In standard OpenJDK/HotSpot implementations, the launcher uses its native launcher classes and the JNI Invocation API to initialize the JVM. The key conceptual call is `JNI_CreateJavaVM`: this function creates a VM and returns the JNI interfaces required by the native process.

This call **does not create a separate OS process for the JVM**. It initializes the virtual machine inside the process running the launcher. The JNI Invocation API also allows a native program to proactively embed a JVM in a similar manner.

The JVM validates and accepts VM options, creates initial runtime structures, sets up the required native environment, and prepares subsystems for running Java code.

### Step 4: JVM Initializes Subsystems

The JVM must set up several components before the application can execute. Depending on the implementation, these components are initialized in different orders and with varying degrees of laziness. The main groups include:

- **Memory management:** sets up the heap, class metadata area, code cache, and native structures for memory management.
- **Garbage collector:** initializes the selected garbage collector along with region tracking structures, object sets, and GC threads.
- **Threading system:** sets up support for thread creation, JVM-level scheduling, synchronization, monitors, and safepoints; internal threads may be created during initialization.
- **Bytecode execution:** prepares the interpreter and JIT compilation infrastructure. Compiling hot code usually happens after sufficient execution data is gathered; it does not mean the entire application is compiled before `main` starts.
- **Runtime and native interface:** sets up core classes, symbol tables, exception mechanisms, JNI, and OS-interfacing components.

These components relate directly to other topics in the JVM runtime module. For example, `-Xmx` affects the heap; thread count and `-Xss` affect stack memory; JIT uses the code cache; and GC operates on objects in the heap.

### Step 5: Loading the Class or Resolving the Module and Entry Point

Once the JVM is ready, the launcher requests execution of the selected entry point. For class path applications, the JVM uses the appropriate class loader to locate the main class bytecode. For modular applications, the module system resolves the module and its dependencies on the module path.

The class loading lifecycle is typically described in three phases:

1. **Loading:** locates the bytecode representation and creates the corresponding `Class` object in the JVM.
2. **Linking:** includes verification to check bytecode validity, preparation to allocate storage for static variables, and resolution steps to resolve symbolic references. Some references may only be resolved lazily when needed.
3. **Initialization:** executes class initialization code, including static field initializers and `static` blocks compiled into the class initialization method `<clinit>`.

Not every class that an application might use is loaded immediately when the JVM starts. Class loading typically occurs on demand. A class is only initialized when an activity uses it under the triggering conditions defined by Java rules; therefore, a class being loaded does not mean its static initializer has run.

With the traditional entry point form, the launcher calls `public static void main(String[] args)` on the main class. The main class must be loaded, linked, and initialized sufficiently to invoke this method. Consequently, the `static` block of the main class runs before the body of `main`.

### Step 6: Application Executes and Runtime Continues Adapting

When `main` starts, the application runs on the main thread, usually named `main`. The JVM may interpret bytecode initially; when a method or code segment becomes hot, the JIT compiler can compile it into machine code for speedup. In HotSpot, tiered compilation can use multiple compilation levels and profiling data to select code for optimization.

While the application runs, GC reclaims unreferenced objects, the JVM manages Java threads and synchronization, and native operations may use JNI or OS libraries. The startup process therefore does not end at the `main` invocation: it initiates the runtime lifecycle of the entire application.

## 4. Example Observing the Startup Order

Create the following class at `src/com/example/Hello.java`:

```java
package com.example;

import java.util.Arrays;

public class Hello {
    static {
        System.out.println("class initialized");
    }

    public static void main(String[] args) {
        System.out.println("thread = " + Thread.currentThread().getName());
        System.out.println("args = " + Arrays.toString(args));
        System.out.println("app.env = " + System.getProperty("app.env", "default"));
    }
}
```

Compile and run from the project directory:

```bash
javac -d out src/com/example/Hello.java
java -Xms128m -Xmx512m -Dapp.env=dev -cp out com.example.Hello one two
```

Expected output:

```text
class initialized
thread = main
args = [one, two]
app.env = dev
```

The output shows that the `static` block runs when the main class is initialized, before `main` executes. The two strings `one` and `two` are application arguments; the options `-Xms`, `-Xmx`, `-D`, and `-cp` were processed earlier by the launcher/JVM.

You can package the class into a JAR with a `Main-Class` manifest attribute and run it:

```bash
jar --create --file app.jar --main-class com.example.Hello -C out .
java -Dapp.env=prod -jar app.jar one
```

At this point, the launcher reads `Main-Class` from the manifest to find the entry point. The argument `one` is still passed to the application. When running with `-jar`, do not assume a class path passed via `-cp` will work as it does when running a class directly.

## 5. Memory and Resources Right from Startup

A common misconception is treating `-Xmx` as a limit on total process memory. In reality, `-Xmx` limits the maximum size of the **Java heap**. Total process memory can also include:

- Heap containing Java objects.
- Class metadata, such as the Metaspace region in HotSpot.
- Code cache containing machine code compiled by the JIT.
- Stacks of Java and native threads.
- Direct buffers and native memory allocated by JNI or third-party libraries.
- Internal structures of the JVM, GC, compiler, and native libraries.

Therefore, a process can consume significantly more memory than `-Xmx`. Conversely, setting `-Xmx` too low can cause the application to hit `OutOfMemoryError: Java heap space` even when memory is available elsewhere on the machine. A large number of threads also increases stack memory demand; `-Xss` affects per-thread stack size depending on the JVM implementation.

When configuring in a container, you must consider the container's memory limit alongside heap, native memory, stacks, and headroom for the OS. You should not set `-Xmx` equal to the entire container limit if the process also requires off-heap memory.

## 6. JVM Termination Lifecycle

Returning from the `main` method does not necessarily terminate the process immediately. The JVM continues running if any non-daemon threads are still active. Daemon threads support background work but do not keep the JVM alive once all non-daemon threads have terminated.

The JVM typically begins shutdown when no non-daemon threads remain or when the application calls `System.exit(status)`. During normal shutdown, the JVM runs registered shutdown hooks, performs runtime cleanup steps, and then terminates the process with the corresponding exit code. Execution order among shutdown hooks is not guaranteed.

This explains a common scenario: logs show `main` has finished, yet the service has not stopped. In that case, inspect remaining live non-daemon threads, such as executors, schedulers, server threads, or threads created by libraries.

## 7. Observing Configuration and Diagnosing Startup

You can check which Java version the terminal is invoking:

```bash
java -version
java -XshowSettings:vm -version
java -XshowSettings:properties -version
```

`-XshowSettings:vm` displays selected VM configuration details; `-XshowSettings:properties` displays system properties. To identify the executable selected by the shell, use `where.exe java` on Windows or `command -v java` on Linux/macOS.

For a running JVM, `jcmd` provides information about the actual configuration:

```bash
jcmd -l
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.system_properties
jcmd <pid> Thread.print
```

These commands respectively list JVMs visible to `jcmd`, display the command line, VM flags, system properties, and a thread dump. Use `jcmd` from the same JDK environment or a compatible version for the target process; some diagnostic commands may be restricted by user permissions or runtime configuration.

To collect GC logs right from startup on JDKs using unified logging, you can add:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -cp out com.example.Main
```

This option writes GC-related events to `gc.log`. The path must be writable and the target directory must exist. If you need to record early runtime activity, you can configure Java Flight Recorder at startup using the JFR options supported by your JDK version.

### 7.1 Common Startup Errors

| Message or Symptom | Common Cause | How to Check |
|---|---|---|
| `Could not find or load main class` | Wrong class name, missing package, incorrect class path, or missing directory/JAR containing the class. | Check the fully qualified class name and `-cp` value; verify directory structure matches the package. |
| `no main manifest attribute` | JAR does not declare `Main-Class` but is launched with `-jar`. | Inspect the manifest or recreate the JAR with an appropriate main class. |
| `Unrecognized VM option` | Invalid option syntax, unsupported by current JVM, or only available in another implementation. | Cross-check `java -version` and documentation for the exact vendor/version. |
| `Could not create the Java Virtual Machine` | JVM failed to initialize, usually accompanied by a more specific message about options, memory, or runtime. | Read error lines printed before the general message; check `-Xms`, `-Xmx`, `-Xss`, and `-XX` flags. |
| `UnsupportedClassVersionError` | Bytecode was compiled with a newer Java version than the running runtime. | Check compile-time and runtime JDK versions; adjust build target or upgrade runtime. |
| `Error occurred during initialization of boot layer` | Module cannot be resolved, missing dependent module, or invalid module path configuration. | Check `--module-path`, module names, and dependencies. |
| `ExceptionInInitializerError` | Static initialization code of a class threw an exception. | Check `Caused by` and the `<clinit>` stack trace; inspect configuration or resources read during initialization. |

A concise investigation sequence is to verify the exact executable and Java version, inspect all effective options, verify the class path or module path, and read the first stack trace. If the process is already running, use `jcmd` to verify the actual configuration and capture thread dumps or other required runtime data.

## 8. Key Takeaways

- `java` is a native launcher; the OS creates a process for the launcher, and the JVM is typically initialized inside that process.
- The launcher parses arguments, selects the runtime, and determines the entry point from a class, JAR, module, or source file.
- The JVM initializes memory, GC, the threading system, interpreter, JIT, and runtime components before application execution.
- Class loading, linking, and initialization are distinct phases. The main class's static initializer runs before the traditional `main` method.
- `-Xmx` limits the Java heap, not total process memory. Stacks, metadata, code cache, and native memory must still be accounted for.
- `main` finishing does not mean the JVM terminates; live non-daemon threads can keep the process running.
- When diagnosing, check the JDK version, launch command, environment variables, argument files, and actual JVM state.
