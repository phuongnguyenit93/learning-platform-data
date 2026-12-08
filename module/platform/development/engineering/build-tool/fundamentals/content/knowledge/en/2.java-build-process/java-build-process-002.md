# From `.java` Files to `.class` Bytecode and Running on the JVM

When writing a Java program, you typically start with one or more source files with the `.java` extension. A computer's CPU does not directly read Java syntax like `class`, `if`, `for`, or `System.out.println`. Before the program can run, the source code must be compiled into a format that the Java Virtual Machine (JVM) understands: **bytecode**, usually stored in `.class` files.

The JVM then loads the necessary classes, verifies and links them, initializes the classes, and executes the bytecode. At runtime, the JVM can interpret bytecode or compile frequently executed code sections into machine code suited to the current processor.

General workflow:

```text
.java source file
      |
      | javac (Java compiler)
      v
.class bytecode file
      |
      | java (launcher starts the JVM)
      v
JVM: class loading -> linking -> initialization -> execution
      |
      +--> Interpreter executes bytecode
      |
      +--> JIT compiles hot code into machine code
      v
CPU executes machine code on the current OS
```

To properly understand the role of a build tool, three tasks must be distinguished: **compiling source code**, **organizing and packaging build outputs**, and **launching the program**. `javac` handles Java compilation; Gradle or Maven orchestrates build steps and manages the classpath; the JVM executes the program.

## 1. Participating Components

| Component | Role | Example |
|---|---|---|
| Java source code | Content written by the developer | `HelloJvm.java` |
| `javac` | Parses and compiles source code into bytecode | `javac -d out HelloJvm.java` |
| Bytecode | Intermediate instruction set according to the JVM specification | `HelloJvm.class` |
| Class loader | Locates and loads class definitions into the JVM | Loads `com.example.HelloJvm` |
| JVM | Manages the runtime environment and executes bytecode | HotSpot JVM in common JDKs |
| `java` launcher | Starts the JVM with the specified classpath, options, and main class | `java -cp out com.example.HelloJvm` |
| Build tool | Manages dependencies, invokes the compiler, runs checks, and packages the application | Gradle, Maven |

The **JDK (Java Development Kit)** is the development toolkit, typically containing the `javac` compiler, the `java` launcher, diagnostic tools, and a JVM implementation. The JVM is the runtime environment defined by a specification; HotSpot is a popular JVM implementation. Therefore, `javac`, `java`, and the JVM are related, but they are not the same program or the same concept.

## 2. Compiling `.java` Files into `.class`

### 2.1. Input Source Code

For example, create the following directory structure:

```text
java-demo/
└── src/
    └── com/
        └── example/
            └── HelloJvm.java
```

Contents of `HelloJvm.java`:

```java
package com.example;

public class HelloJvm {
    private static final String GREETING = "Hello, JVM";

    public static void main(String[] args) {
        int repeat = 2;

        for (int i = 0; i < repeat; i++) {
            System.out.println(GREETING + " - run " + (i + 1));
        }
    }
}
```

This is source code at the Java language level. It contains a class name, variable declarations, a loop, method calls, and expressions. The compiler must determine the syntactic structure, data types, and meaning of these expressions before generating bytecode.

The package name `com.example` is typically reflected by the directory path `com/example`. This is the convention for organizing source code and compiled classes; the JVM identifies a class by its fully qualified name including the package, such as `com.example.HelloJvm`.

### 2.2. Invoking the Compiler with `javac`

From the `java-demo` directory, run:

```bash
javac -d out src/com/example/HelloJvm.java
```

Where:

- `javac` is the Java compiler included in the JDK.
- `-d out` specifies the destination directory for writing `.class` files.
- `src/com/example/HelloJvm.java` is the input source file.

After successful compilation, the resulting structure is:

```text
java-demo/
├── src/
│   └── com/example/HelloJvm.java
└── out/
    └── com/example/HelloJvm.class
```

The compiler uses the package declaration to create the output directory structure under `out`. Depending on the source contents, the compiler may generate multiple `.class` files: for example, nested classes, anonymous classes, or certain other constructs can be represented by separate class files. Therefore, you should not assume that every `.java` file always corresponds to exactly one `.class` file.

If `-d` is not specified, `javac` typically writes the `.class` file next to the corresponding source file. In real projects, specifying an output directory separates source code from compilation outputs and makes it easier for build tools to manage and clean build artifacts.

### 2.3. What Does the Compiler Do?

The compilation process can be understood through the following main stages. This is a conceptual model for reading errors and understanding the processing flow; internal details may vary across compiler versions.

1. **Reading and lexical analysis:** the compiler reads characters in the source file and recognizes tokens such as the `class` keyword, identifiers, braces, operators, literals, and semicolons.
2. **Syntax analysis (parsing):** the compiler checks whether the tokens form valid Java constructs, then builds a syntax representation of the program.
3. **Semantic and type analysis:** the compiler checks class names, variables, methods, access modifiers, data types, type conversions, generics, and whether method calls are valid.
4. **Annotation processing and desugaring/transformations:** if the project uses annotation processors, the compiler can invoke them to generate additional source code. The compiler also lowers certain high-level language constructs into forms more suitable for bytecode.
5. **Bytecode and class file generation:** the compiler generates JVM instructions, the constant pool, type information, and necessary metadata, then writes the result as `.class` files.

For example, if you write:

```java
int total = "42";
```

the compiler catches the type mismatch error at compile time. The JVM has not yet been launched to execute that statement. Conversely, an error that only surfaces when the program runs, such as integer division by zero, can pass compilation and become an exception at runtime.

### 2.4. Compiling Multiple Files and Dependencies

One class can reference another class. For example, `HelloJvm` calls `GreetingService`; the compiler needs to see the definition or bytecode of the referenced class to verify types and method signatures.

For classes compiled in the same pass, you can pass multiple source files:

```bash
javac -d out \
  src/com/example/GreetingService.java \
  src/com/example/HelloJvm.java
```

If a dependent class is already compiled in a `lib-classes` directory or packaged in a JAR, specify the classpath for the compiler:

```bash
javac -cp "lib/example-library.jar" \
  -d out \
  src/com/example/HelloJvm.java
```

The classpath is a list of locations where tools look for classes and resources. On Windows, classpath entries are separated by a semicolon (`;`); on Linux and macOS, a colon (`:`) is used. The example above uses syntax suited to Unix shells.

## 3. Bytecode and `.class` File Structure

### 3.1. What Is Bytecode?

Bytecode is the intermediate instruction set defined for the JVM. Each instruction has an opcode and may have additional operands. Many JVM instructions operate on the method frame's **operand stack**: popping values from the stack, performing calculations, and pushing results back onto the stack.

For example, an integer addition can be represented by the `iadd` instruction. A method call may use instructions such as `invokevirtual`, `invokestatic`, `invokeinterface`, or `invokespecial`, depending on the call type. The exact instructions generated depend on the source code, compiler, and JDK version.

Bytecode is not machine code specific to an x86-64 or ARM64 CPU. It conforms to the JVM instruction set and rules, so the same class file can run on compatible JVMs across different operating systems and processor architectures, provided the runtime supports the class file version and required dependencies.

### 3.2. Main Sections in a Class File

A `.class` file has a binary format defined by the JVM specification. Its main sections can be viewed as follows:

| Component | Meaning |
|---|---|
| Magic number | First four bytes with value `0xCAFEBABE`, identifying a class file |
| Minor/major version | Class file format version that the runtime must support |
| Constant pool | Constants and symbolic references such as class names, method names, data types, strings, and numbers |
| Access flags | Flags describing the class, e.g., `public`, `final`, `abstract` |
| This class / super class | Current class and superclass |
| Interfaces | Interfaces implemented by the class |
| Fields | Descriptions of the class's fields |
| Methods | Descriptions of methods, constructors, and related attributes |
| Attributes | Additional metadata such as `Code`, `SourceFile`, `LineNumberTable`, `StackMapTable`, annotations, and debug info |

A method's `Code` attribute contains its bytecode, required stack and local variable limits, exception handler table, and auxiliary attributes. Not all methods have `Code`: `abstract` and `native` methods do not contain a normal bytecode body.

The constant pool plays a vital role because bytecode frequently references classes, fields, or methods symbolically. The JVM can resolve these references during the linking phase, often lazily on demand as the program runs.

### 3.3. Inspecting Bytecode with `javap`

You do not need to open a class file in a text editor. The JDK provides `javap`, a tool for reading and disassembling class files.

```bash
javap -classpath out -c -v com.example.HelloJvm
```

Meaning of the options:

- `-classpath out`: looks for classes in the `out` directory.
- `-c`: displays the disassembled bytecode for each method.
- `-v`: displays verbose information, including the constant pool and class file attributes.

You can use `-p` to also show non-public members:

```bash
javap -classpath out -c -p com.example.HelloJvm
```

The output helps correlate source code with JVM instructions. When reading the output, focus on data flow on the operand stack, field access instructions, method invocation instructions, and control-flow branches. You should not treat the printed bytecode sequence as a fixed one-to-one translation of each Java line: the compiler may optimize or choose alternative representations while preserving semantics.

## 4. Launching a Program with the JVM

After compiling, run the main class with:

```bash
java -cp out com.example.HelloJvm
```

`java` is the launcher. It parses command-line options, sets up the launch environment, and creates a JVM to run the specified class. `-cp out` provides the location containing the class files; `com.example.HelloJvm` is the fully qualified class name. You do not include the `.class` extension, nor do you pass the path `out/com/example/HelloJvm.class` in the main class position.

The JVM searches for an appropriate entry point method, typically:

```java
public static void main(String[] args)
```

This is the traditional Java application launch convention. `main` is a static method so the launcher can invoke it without first instantiating the main class. Accepted signatures follow specific rules depending on the Java version and launch mode; examples in this article use the common, widely compatible form.

Once `main` begins executing, the JVM continues loading other classes as needed. Even a small program can use many library classes, JDK classes, and application-defined classes. The JVM must find the right version of every required class on the runtime classpath or module path.

## 5. Class Processing Stages in the JVM

For a class, the high-level lifecycle consists of **loading**, **linking**, and **initialization**. Afterward, method code is executed when the program invokes it. These steps can happen at different times; the JVM may defer certain operations until they are actually needed.

### 5.1. Loading

The class loader locates the class's binary data and creates the corresponding class representation in the JVM. The data source can be a directory containing `.class` files, a JAR, a module, or a custom source provided by a class loader.

Common built-in class loaders in modern JVMs include:

- **Bootstrap class loader:** loads Java's core platform classes.
- **Platform class loader:** loads platform classes belonging to JDK modules.
- **Application class loader:** loads application classes from the standard classpath.

The common delegation model requires a class loader to ask its parent loader before attempting to locate a class itself. This ensures platform classes take precedence and reduces the risk of an application defining a class with the same name to replace a core class. Application servers, plugins, or frameworks may use custom class loaders with their own policies.

A class's identity in the JVM does not depend solely on its fully qualified name. In practice, it is also tied to the class loader that defined that class. Two different class loaders can define two classes with the same name, and the JVM treats them as two distinct types. This is why certain cast errors or compatibility errors occur in plugin environments and application servers even though the class names look identical.

### 5.2. Linking

Linking consists of three main activities:

1. **Verification:** checks that the class file is properly formatted and that its bytecode conforms to JVM safety rules. For instance, the verifier checks value types on the operand stack and control-flow validity. The goal is to prevent invalid bytecode from causing the JVM to perform operations that violate type rules.
2. **Preparation:** creates the storage structures needed for the class and sets default values for class (`static`) variables. Class constants with a `ConstantValue` attribute are handled according to JVM specification rules during this stage.
3. **Resolution:** converts symbolic references in the runtime constant pool into direct references that can be used during execution. The JVM may resolve some references eagerly or defer them until first use.

Distinguish between **default values during preparation** and **class initialization code**. For example, a `static int count` field initially receives the default value `0`. An arbitrary initialization expression such as `static int count = calculateInitialCount();` belongs to class initialization and runs during the initialization step.

### 5.3. Initialization

When a class is initialized, the JVM executes class variable initializers and `static` blocks in the order they appear in source code, while ensuring superclasses are initialized before subclasses according to JVM rules.

Example:

```java
class Configuration {
    static int port = readPort();

    static {
        System.out.println("Configuration initialized");
    }

    private static int readPort() {
        return 8080;
    }
}
```

The compiler combines static initialization into a special class initialization method internally named `<clinit>` when needed. The JVM runs this logic upon an operation specified as active use of the class, such as creating an instance, invoking a `static` method declared in the class, or reading/writing a `static` field that is not an inlined compile-time constant under Java rules.

Certain operations that only read a compile-time constant may not trigger initialization of the declaring class, because the compiler inlines the constant value directly into the caller's class file. Consequently, you should not rely on reading a `static final` constant to guarantee that a class's `static` block will execute.

Class initialization normally happens only once per class definition within a class loader. If initialization logic fails, an error may be reported as `ExceptionInInitializerError` on the first initialization attempt; subsequent uses may encounter `NoClassDefFoundError` because the JVM marks the class as having failed initialization.

## 6. How Does the JVM Execute Bytecode?

### 6.1. Interpreter

The interpreter reads and executes bytecode instructions. It allows a program to start running without compiling every method to machine code upfront. This benefits startup time and code paths executed only a few times, but interpreting instructions one by one can be costly when code runs repeatedly.

### 6.2. JIT Compiler

The JIT (Just-In-Time) compiler observes execution behavior and compiles hot code—typically frequently called methods or loops—into machine code for the current CPU. Compiled machine code can then be reused on subsequent calls.

The JIT can optimize based on runtime profiling information, such as commonly encountered object types or frequently taken branches. If optimization assumptions cease to hold, the JVM can deoptimize or fall back to executing at an appropriate tier. Modern JVM implementations often use tiered compilation to balance startup time and long-term performance.

Therefore, saying "the JVM interprets bytecode" only tells part of the story. In JVMs like HotSpot, actual execution typically combines an interpreter, a JIT compiler, and mechanisms for managing compiled code.

### 6.3. Garbage Collection

While the program runs, objects are allocated and stored on the heap. When an object is no longer reachable from live references according to JVM rules, it becomes eligible for memory reclamation by the garbage collector.

Garbage Collection (GC) manages object memory lifetimes without requiring developers to manually free each memory allocation as in some other languages. GC does not guarantee an object will be reclaimed immediately when it stops being used; reclamation timing depends on the collector, memory pressure, and runtime state.

## 7. JVM Runtime Data Areas

The JVM defines runtime data areas to support execution. Some areas are shared across threads, while others are private to each thread.

| Data Area | Scope | Primary Function |
|---|---|---|
| Heap | Shared across threads | Stores objects and arrays; managed by GC |
| Java Virtual Machine Stack | Private per thread | Stores frames for method invocations |
| PC Register | Private per thread | Tracks the currently executing instruction position of the thread |
| Method Area | Logically shared area | Stores per-class structures, runtime constant pool, method code, and related data |
| Native Method Stack | Typically per thread | Supports native methods, depending on JVM implementation |

### 7.1. Heap

When executing `new`, objects are typically allocated on the heap. Multiple threads can hold references to the same object. Because the heap is shared, accessing shared data across multiple threads must follow synchronization rules and the Java Memory Model.

Example:

```java
User user = new User("An");
```

The local variable `user` holds a reference in the method's stack frame, while the `User` object is created on the heap under the standard model. When the method finishes, its frame is popped; the object becomes eligible for collection only when no live reference paths reach it.

### 7.2. Java Stack and Frames

On each method invocation, the JVM creates a frame for that call. A frame contains components such as:

- **Local variables:** indexed parameters and local variables.
- **Operand stack:** where bytecode pushes, pops, and manipulates intermediate values.
- **Dynamic linking and return information:** supports method calls, handling return values, and resuming execution flow.

When a method calls another method, a new frame is pushed onto the stack. When a method returns normally or throws an uncaught exception outward, its frame is popped according to the corresponding handling rules.

Excessively deep recursion or overly long call chains can exhaust the Java stack and throw `StackOverflowError`. This is an error related to a thread's stack limit, distinct from `OutOfMemoryError` caused by being unable to allocate required memory.

### 7.3. Method Area and Metaspace

The Method Area is a logical concept in the JVM specification describing where per-class data—such as class structures, the runtime constant pool, and method code—is stored. In modern HotSpot, class metadata is managed in a native memory region called **Metaspace**.

Do not equate the Method Area with a single physical memory region implemented identically across every JVM. The specification defines observable behavior; individual JVMs may organize internal memory differently. When Metaspace or the heap runs out of capacity, the program can encounter corresponding forms of `OutOfMemoryError`.

## 8. Classpath: Finding Classes at Compile Time and Runtime

Both the compiler and the JVM need to know where to look for dependent classes. However, the compile-time classpath and the runtime classpath serve two different moments:

| Phase | Tool | Purpose |
|---|---|---|
| Compile time | `javac -cp ...` | Locates classes needed for type checking and compiling source code |
| Runtime | `java -cp ...` | Locates classes and resources needed by the program while running |

A program can compile successfully yet fail to run if the runtime classpath is missing a JAR. For instance, the compiler found `example-library.jar`, but the `java` command only pointed to the `out` directory; when the program tries to load a class from the library, the JVM may report `NoClassDefFoundError` or a related class-loading error.

Multiple locations can be passed on the classpath:

```bash
# Linux/macOS
java -cp "out:lib/*" com.example.HelloJvm

# Windows PowerShell or Command Prompt
java -cp "out;lib/*" com.example.HelloJvm
```

The wildcard `lib/*` allows the launcher to include matching JARs in the `lib` directory on the classpath according to Java launcher rules. For projects using the Java Platform Module System, the module path has its own module resolution rules and should not be viewed simply as a renamed classpath.

Another way to launch is packaging the application into a JAR whose manifest declares the main class:

```bash
java -jar application.jar
```

In this case, the launcher reads manifest information to determine the entry point. How dependencies are packaged and declared depends on the build tool configuration and the generated JAR format.

## 9. Where Does the Build Tool Fit in the Workflow?

In a small project, you can manually invoke `javac` and then `java`. In a project with many modules and libraries, manually managing hundreds of source files, compilation order, classpaths, and packaging becomes hard to maintain. A build tool automates these jobs.

In a typical Gradle Java project, the high-level flow is:

```text
src/main/java/**/*.java
          |
          v
      compileJava
          |
          v
build/classes/java/main/**/*.class
          |
          +--> verification / JAR packaging / other tasks
          |
          v
      runtimeClasspath
          |
          v
     JVM runs the application
```

Common paths for the Java plugin in Gradle:

- `src/main/java`: main source code.
- `src/test/java`: test source code.
- `build/classes/java/main`: compiled class files for main source code.
- `build/classes/java/test`: compiled class files for test source code.
- `build/libs`: artifacts such as JARs produced by packaging tasks.

For example, from the root of a Gradle project:

```bash
./gradlew clean compileJava
```

On Windows, you can use:

```powershell
.\gradlew.bat clean compileJava
```

`clean` deletes build outputs managed by Gradle; `compileJava` compiles main source code. If the project applies the Application plugin and configures a main class, the `run` task can launch the application using the runtime classpath constructed by Gradle:

```bash
./gradlew run
```

In a Spring Boot project using the corresponding plugin, the `bootRun` task is commonly used to run the application in development:

```bash
./gradlew bootRun
```

Available task names depend on the project's plugins and configuration. Not every Gradle project has `run` or `bootRun`.

The build tool does not replace the JVM. It identifies inputs, manages dependencies, selects the JDK/toolchain, invokes the compiler, and prepares the classpath or artifacts. When the application actually runs, a compatible JVM is still needed to load and execute the classes.

## 10. Common Errors by Stage

Identifying which stage an error belongs to helps pick the right investigation tool.

| Error | Typical Stage | Typical Cause |
|---|---|---|
| `';' expected`, `cannot find symbol`, type errors | Compile time | Syntax errors, missing imports/dependencies, or invalid API usage |
| `Could not find or load main class` | Launcher | Incorrect main class name or classpath |
| `ClassNotFoundException` | Runtime, when code actively loads a class | `Class.forName` or a class loader cannot find the requested class |
| `NoClassDefFoundError` | Runtime | Required class is unavailable or previously failed initialization |
| `UnsupportedClassVersionError` | Loading | Running JVM does not support the compiled class file version |
| `VerifyError` | Verification/linking | Invalid bytecode or incompatibility with verifier rules |
| `NoSuchMethodError` | Runtime, linking/resolution | Compiled code expects a method missing in the version of the class loaded at runtime |
| `ExceptionInInitializerError` | Initialization | Static initialization code threw an exception during initial class setup |
| `StackOverflowError` | Runtime | Thread stack exhausted by the current call chain |
| `OutOfMemoryError` | Runtime | JVM cannot allocate the required memory region |

Some errors have similar names but different natures. `ClassNotFoundException` is typically an exception thrown when the program requests loading a class by name and fails to find it. `NoClassDefFoundError` is a `LinkageError`, usually occurring when bytecode requires a class definition that the runtime cannot supply. Always read the full stack trace and check the actual classpath before drawing conclusions.

## 11. Observation and Diagnostic Tools

The following commands help identify which Java tools are being used and inspect compilation results:

```bash
java -version
javac -version
javap -classpath out -c -v com.example.HelloJvm
```

If `java -version` and `javac -version` point to different JDKs, you may end up compiling with one version while running with another. Check `PATH`, `JAVA_HOME`, and the build tool's Java toolchain configuration.

On HotSpot, you can enable class-loading logs to observe where classes are loaded from:

```bash
java -Xlog:class+load=info -cp out com.example.HelloJvm
```

For a running Java process, JDK tools such as `jcmd` and `jstack` can help inspect VM and thread state:

```bash
jcmd <pid> VM.version
jcmd <pid> GC.heap_info
jstack <pid>
```

`<pid>` is the actual process ID of the application. Available diagnostic commands and output details depend on the JDK version, user permissions, and runtime configuration.

When debugging a Gradle-built application, check three things together: where the class files were generated, which libraries are on the runtime classpath, and which JVM is executing the application. Seeing `.class` files in the build directory alone does not prove the JVM can load every dependency.

## 12. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| `.class` files are CPU machine code | `.class` files contain JVM bytecode; the JVM interprets or compiles it into appropriate machine code |
| The JVM is only an interpreter | Modern JVMs combine an interpreter, JIT compiler, GC, and other runtime mechanisms |
| One `.java` file always produces one `.class` file | Nested classes, anonymous classes, and other constructs can produce extra class files |
| Installing a JRE provides all development tools | `javac` and many development tools belong to the JDK; a minimal runtime does not necessarily include a compiler |
| Successful compilation guarantees it will run | Runtime still requires the right JDK/JVM, dependencies, classpath, configuration, and resources |
| Java runs on every OS unconditionally | Bytecode is portable, but a compatible JVM and appropriate dependencies/native libraries are still required |
| Gradle executes bytecode in place of the JVM | Gradle orchestrates the build and launch; the Java application is still executed by a JVM |

## 13. Tracing a Program Yourself from Source to Runtime

Using the `HelloJvm` example, you can walk through these questions to verify you understand the workflow:

1. **Where is the source?** Identify the package and path of `HelloJvm.java`.
2. **Who compiles it?** Check the `javac` command or the `compileJava` task run by the build tool.
3. **Where is the output?** Find `HelloJvm.class` in the output directory and inspect it with `javap -c -v`.
4. **How does the JVM find the class?** Check the fully qualified class name and the classpath or module path in the run command.
5. **How is the class processed?** Distinguish loading, linking, and initialization.
6. **How are instructions executed?** Trace bytecode, interpreter, JIT, and runtime data areas.
7. **If it fails, where did the error occur?** Classify errors as compile-time, loading/linking, initialization, or runtime.

Once you master this chain, you can read build logs and stack traces much more systematically. An error message from `javac` usually calls for fixing source code or compile-time dependencies; a class-loading error calls for checking the classpath and runtime version; an error inside a running method needs investigation through the execution flow and application state.

The core takeaway is: **`.java` is input for the compiler, `.class` is bytecode for the JVM, and the JVM is responsible for bringing the program into runtime and executing it on the current machine.** The build tool connects those steps into a repeatable workflow with clear dependency and artifact management.
