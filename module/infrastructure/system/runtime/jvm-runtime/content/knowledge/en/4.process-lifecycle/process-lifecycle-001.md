# Stages from JVM Startup to Application Entry Point Invocation

When running a Java program, the `java` command does not jump directly into the `main` method. Before that call, the operating system must create a process, the Java launcher must read the arguments, the Java Virtual Machine (JVM) must initialize the execution environment, the module system or class path must locate the target class, and the class loader must load and prepare the class. The JVM also verifies the bytecode and performs class initialization before invoking the application entry point.

Understanding this sequence of events helps identify which stage an error occurred in. For example, a missing main class error typically appears before application code runs; an error in a static initialization block appears after the class has been loaded but before `main` starts; and errors in business logic typically appear after the entry point has been invoked.

## 1. Distinguishing Process, JVM, and Java Application

These three concepts are closely related but not synonymous:

- **Operating system process (OS process)** is the entity created by the operating system when a user or another process launches a program. It has an address space, process identifier (PID), resource permissions, and execution threads.
- **JVM** is the execution environment for Java bytecode. In common implementations such as HotSpot, the JVM runs inside the process launched by the native `java` program. The JVM manages the heap, class metadata memory, Java threads, garbage collector (GC), interpreter, and JIT compiler.
- **Java application** is the program code executed by the JVM, typically consisting of the main class and dependent classes. The application may create additional threads, open network connections, read files, or invoke native code.

In the typical case, a single invocation of the `java` command creates one process and one JVM inside that process. One process can contain multiple Java threads. The threads share the JVM heap and metadata area. With platform threads, each thread has its own stack; virtual threads are managed by the JVM and do not require a dedicated OS thread for their entire lifetime.

Source code compilation usually happens beforehand. The `javac` command converts `.java` source code into bytecode in `.class` files; the `java` command launches the JVM to load and execute bytecode. Source-file launch mode is a special case of the launcher and does not change the role of the JVM.

## 2. From Run Command to Operating System Process

Suppose we have the following class:

~~~java
package com.example;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, JVM");
    }
}
~~~

After compiling, the class can be run with:

~~~bash
javac -d out src/com/example/Hello.java
java -cp out com.example.Hello one two
~~~

The shell locates the `java` executable along the execution search path, typically configured via `PATH`. `JAVA_HOME` is commonly used to specify the JDK installation directory, but the JVM itself does not automatically infer all application configurations from this variable. When the native `java` program is launched by the operating system, the OS creates a new process, sets up the environment, passes command-line arguments, and loads the required native libraries.

At this point, the application's `main` method has not run yet. The Java launcher still needs to parse the arguments to determine the launch mode and configure the JVM environment.

### Common launch modes

| Command form | Meaning |
|---|---|
| `java -cp out com.example.Hello` | Locate the main class by name on the class path. |
| `java -jar app.jar` | Read the main class from the `Main-Class` attribute in the JAR manifest. |
| `java --module-path mods -m com.example.app/com.example.Main` | Launch the main class belonging to a module on the module path. |
| `java Hello.java` | Source-file launch mode; the launcher compiles and runs the source file according to the rules of this mode. |

With `-jar` mode, the main class is taken from the manifest. Standard class path arguments are not used to select the main class in this mode; the manifest can declare additional dependent JARs via the `Class-Path` attribute. With module mode, the launcher resolves the module and identifies the main class using the `module/class` syntax.

Arguments appearing after the main class name, JAR filename, or launch target are passed to the application. In the first example, `one` and `two` become elements of the `args` array.

## 3. The Launcher Parses Options and Configures the JVM

The launcher distinguishes between JVM options, launcher options, and the launch target. Option placement matters: JVM configuration flags are typically placed before the class name, `-jar`, or `-m`.

~~~bash
java -Xms256m -Xmx1g -Xss1m -Dapp.env=dev -cp out com.example.Hello
~~~

The options in the example mean:

- `-Xms256m` sets the initial heap size according to JVM configuration.
- `-Xmx1g` sets the maximum heap limit.
- `-Xss1m` sets the stack size for platform threads according to the JVM implementation; virtual threads do not have a corresponding dedicated native stack for their entire lifetime.
- `-Dapp.env=dev` creates a system property readable via `System.getProperty("app.env")`.
- `-cp out` adds the `out` directory to the class path.

In addition to command-line arguments, the environment can supply options. `JDK_JAVA_OPTIONS` allows appending options to the launch command; `JAVA_TOOL_OPTIONS` can inject options when the JVM is created. When investigating a process whose configuration differs from expectations, inspect both the actual command line and the relevant environment variables.

If an option is invalid, the JVM fails to start and application code is not called. If the class path, module path, or launch target is invalid, the error is usually reported by the launcher before entering `main`.

## 4. The JVM Initializes the Execution Environment

After determining the configuration, the launcher creates the JVM inside the current process. Specific details depend on the JVM vendor and version; the description below uses HotSpot as a common example.

During initialization, the JVM sets up or prepares components such as:

- **Heap** to hold objects and arrays allocated at runtime.
- **Class metadata area** (such as Metaspace in HotSpot) to store class structures and related information.
- **Thread stacks** to hold stack frames for method invocations.
- **Runtime constant pool**, method tables, and structures supporting class loading and linking.
- **Garbage collector**, bytecode interpreter, compiled native code cache, and runtime services.
- **Native mechanisms** such as signal handling, synchronization, and operating system interaction.

Some memory regions are reserved upfront without necessarily being fully backed by physical allocation immediately. The JVM may also initialize certain internal services or threads on demand. Therefore, a maximum heap size configured via `-Xmx` does not mean all of that memory is consumed as soon as the process starts.

The JVM prepares the main thread to execute the program. While the application runs, GC, compilation, or runtime service threads may appear depending on JVM configuration and activity. These threads belong to the JVM process but are not business threads created by the application.

Nor does the JIT compile the entire application before calling `main`. The JVM can start by interpreting bytecode and collecting execution profiles. Frequently called methods or methods deemed sufficiently hot can be compiled into machine code during execution. This mechanism balances startup time against long-term performance.

## 5. Locating and Loading the Main Class

Once the JVM is ready, the launcher identifies the main class according to the selected mode. With class path, the fully qualified class name is mapped to a resource path—for example, `com.example.Hello` corresponds to `com/example/Hello.class`. With JAR, the main class information comes from the manifest. With modules, the launcher uses the resolved module and the specified main class.

Locating and loading classes is performed through the **ClassLoader** system. In the standard model of a modern JVM, three main class loaders can be pictured:

1. **Bootstrap ClassLoader** loads core Java platform classes.
2. **Platform ClassLoader** loads platform classes belonging to the Java platform.
3. **Application ClassLoader** loads application classes and libraries from the class path or corresponding launch configuration.

The class loading delegation mechanism typically requires a child class loader to ask its parent class loader first. This ensures core classes have a consistent definition and prevents an application from accidentally replacing platform classes. Some frameworks or application servers may create custom class loaders to isolate plugins, applications, or library versions.

Loading a class does not mean executing `static` blocks immediately. Conceptually, the JVM locates the bytecode, creates the runtime representation of the class, and performs linking steps. Class initialization is a separate step that occurs when the class is used under specific conditions.

## 6. Class Linking: Verification, Preparation, and Resolution

After loading, a class goes through the linking phase. The three key activities are verification, preparation, and resolution.

### Verification

The JVM checks the class file structure and bytecode validity. These checks ensure virtual machine rules are followed, such as compatible data types on the operand stack, valid jump instructions, and well-formed method invocations.

Bytecode verification does not replace business logic testing. It enables the JVM to reject malformed bytecode or bytecode that violates virtual machine safety constraints before executing the corresponding code.

### Preparation

The JVM allocates the structures needed for class variables (static fields) and assigns default values based on data type. For example, integer fields receive `0`, reference fields receive `null`, and boolean fields receive `false`. Regular static initializer expressions are not run in this step; they belong to the class initialization phase.

### Resolution

Symbolic references in the runtime constant pool—such as references to other classes, fields, or methods—are converted into references the JVM can use directly. The JVM may perform some resolution on demand rather than resolving everything upfront. Therefore, a dependency used only in a rarely executed branch might not trigger an error until that branch runs.

These three activities explain why a linkage error can appear before or while the application uses a class, even though the source code compiled successfully.

## 7. Class Initialization Before Invoking the Entry Point

Class initialization is when the JVM executes static field initializer expressions and static initialization blocks. The compiler represents this work in a special class initialization method named `<clinit>`.

The JVM initializes a class before its first active use according to the Java specification rules. Common cases include:

- Creating an instance of the class with `new`.
- Calling a static method of the class.
- Reading or writing a static field that is not a compile-time constant.
- Reflectively requesting class loading and initialization, such as `Class.forName(name)` with initialization enabled.

When initializing a class, the JVM ensures that required superclasses are initialized first. Static field initializers and static blocks within the same class execute in the order they appear in the declaration. A `static final` field with a compile-time constant value has special rules; reading that constant does not necessarily trigger initialization of the declaring class.

Example:

~~~java
public class BootTrace {
    private static final String REGION = loadRegion();

    static {
        System.out.println("[init] running static block");
    }

    private static String loadRegion() {
        System.out.println("[init] reading region configuration");
        return "ap-southeast";
    }

    public static void main(String[] args) {
        System.out.println("[main] application starting");
        System.out.println("[main] region = " + REGION);
        System.out.println("[main] argument count = " + args.length);
    }
}
~~~

When running this class, the two `[init]` messages appear before the `[main]` messages. The JVM must initialize `BootTrace` before calling the `main` method; during that process, the assignment expression for `REGION` runs before the static block because it is declared first.

If code in a static block or static field initializer throws an exception, the class may fail to initialize. The first initialization attempt is typically reported via `ExceptionInInitializerError` if the original error is not of type `Error`. Subsequent uses may receive `NoClassDefFoundError` because the JVM marks the class as having failed initialization. When encountering these two errors, look for the root cause in the static initialization code rather than looking only at the line calling `main`.

## 8. The JVM Invokes the Entry Point Method

In the widely used traditional launch model, the main class declares the method:

~~~java
public static void main(String[] args)
~~~

The method can use the equivalent varargs parameter declaration:

~~~java
public static void main(String... args)
~~~

The launcher passes application arguments into the `args` array. JVM flags such as `-Xmx` are not included in this array; they were already handled earlier by the launcher. With the command:

~~~bash
java -cp out com.example.Hello alpha 42
~~~

`args[0]` is `"alpha"` and `args[1]` is `"42"`. Every element in `args` is a string; the application must convert types itself if numbers or booleans are needed.

The JVM invokes `main` on the main thread and creates a stack frame for the method call. From this point, control flow enters application code. When `main` references another class for the first time, that class can continue to be loaded, linked, and initialized on demand. Therefore, calling `main` does not mean every class in the entire application has already been loaded.

Starting in JDK 25, Java standardized flexible main methods and compact source files, expanding the forms of entry points that the launcher can recognize. The `public static void main(String[] args)` form remains a clear, familiar, and broadly compatible choice for multi-class applications. When using newer main forms, check the target JDK version and the corresponding launch rules.

## 9. Overall Diagram

~~~mermaid
flowchart TD
    A["User / script runs java command"] --> B["OS creates process"]
    B --> C["Launcher parses arguments"]
    C --> D["Create and configure JVM"]
    D --> E["Select main class from class path, JAR, or module"]
    E --> F["ClassLoader loads class"]
    F --> G["Linking: verify, prepare, resolve"]
    G --> H["Class initialization: run initialization code"]
    H --> I["JVM invokes main on main thread"]
    I --> J["Application code executes"]
    J --> K["Interpret and JIT-optimize at runtime"]
~~~

This is a logical model to locate the stages. Some internal activities may overlap or be deferred until needed, particularly loading dependent classes, resolving references, and JIT compilation.

## 10. Observing the Startup Process

You can enable HotSpot unified logging to observe classes being loaded and initialized:

~~~bash
java -Xlog:class+load=info,class+init=info -cp out BootTrace demo
~~~

The `class+load` log helps identify which source a class was loaded from; the `class+init` log shows class initialization activity. Log volume can be large because the JVM needs many platform classes before running the application. Filter by class name or inspect lines near the time of an error.

Other useful commands:

~~~bash
# View JVM properties and Java environment settings
java -XshowSettings:properties -version

# Inspect bytecode and class metadata after compilation
javap -c -v -classpath out BootTrace

# List Java processes visible to jcmd
jcmd -l

# Given the PID of a running process:
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
jcmd <pid> Thread.print
~~~

`javap` lets you inspect bytecode, including the `main` and `<clinit>` methods. `jcmd` is useful when the process stays alive long enough to receive diagnostic commands; a program that exits immediately after printing output may disappear before you can attach. During practice, you can temporarily pause the program with a wait in `main` to observe the PID and thread state.

When investigating startup failures, record the full command line, JDK version, class path or module path, JVM option environment variables, and class initialization logs. This data helps reproduce the exact same runtime conditions on another machine.

## 11. Identifying Errors by Stage

| Symptom | Commonly related stage | What to check |
|---|---|---|
| `Unrecognized VM option` or JVM option error | Argument parsing / JVM creation | Check flag syntax, JDK version, and environment variables adding options. |
| `Could not find or load main class` | Selecting and locating main class | Check fully qualified class name, directory structure, class path, and letter casing. |
| `no main manifest attribute` | JAR launch | Check the `Main-Class` attribute in the manifest. |
| `UnsupportedClassVersionError` | Class loading or verification | The runtime being used may be older than the JDK that compiled the class. |
| `VerifyError` or a `LinkageError` | Verification / linking | Check bytecode, library versions, class loaders, and JARs with duplicate classes. |
| `ExceptionInInitializerError` | Class initialization | Find the root cause in a static field initializer or static block. |
| `NoClassDefFoundError` | Dependency loading or using a failed-init class | Check class path; if the class previously failed initialization, find the first error in logs. |
| `Main method not found` or similar message | Entry point resolution | Check the main signature supported by the JDK version and launch mode. |
| `OutOfMemoryError` before application activity | JVM initialization or class loading | Check the reported memory area, container/OS limits, heap, Metaspace, and stack. |

Do not draw conclusions from the exception name alone. For example, `NoClassDefFoundError` can be caused by missing bytecode for a dependent class, but it can also appear after an earlier initialization of the class failed. The full stack trace and logs from the moment the first error occurred are usually more valuable than the final message.

## 12. Does the Process Exit Immediately After main Returns?

When the `main` method returns, the main thread terminates. However, the JVM process does not necessarily exit immediately. The JVM keeps running as long as any non-daemon thread remains active. A server may start request-handling threads inside `main`, keeping the process alive long after `main` finishes.

Normally, the JVM begins shutdown when no non-daemon threads remain, or when the application calls `System.exit(...)`. Registered shutdown hooks run during normal shutdown. Forceful termination by the operating system or calling `Runtime.halt(...)` can bypass the normal shutdown sequence.

This point connects the startup phase to the overall process lifecycle: successfully calling `main` only marks that the application has started executing; the state of threads and shutdown requests determine when the JVM exits.

## Key Takeaways

When tracing a Java run, identify the last milestone that succeeded:

1. Did the operating system create the process?
2. Did the launcher accept the options and create the JVM?
3. Was the main class found and loaded?
4. Did the class pass verification, linking, and initialization?
5. Did the JVM invoke `main` and did the application begin executing?

The last successful milestone usually narrows the investigation scope significantly. It also helps distinguish launch configuration errors, class loading errors, static initialization errors, and errors arising in application logic.
