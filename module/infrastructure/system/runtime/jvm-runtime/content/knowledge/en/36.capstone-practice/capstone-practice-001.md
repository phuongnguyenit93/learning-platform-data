# Tracing a Program from javac and javap to an Invocation Running on the JVM

A Java program goes through multiple steps before a method invocation is actually executed. The javac compiler translates source code into class files containing bytecode and metadata. At runtime, the JVM locates and loads classes, verifies and links the required references, initializes classes upon active use, and executes the bytecode. During execution, the JVM may use an interpreter, compile selected methods into machine code via the JIT compiler, and optimize based on observed runtime behavior.

To explain a method invocation, reading source code alone is not sufficient. You need to know what bytecode the compiler generated, how the operand stack and local variables are used, which instruction represents the invocation, what type the actual receiver has, which class loader defines the class, and which implementation the runtime selects. This lab traces a small program from javac to javap, then connects bytecode with class loading, method dispatch, the interpreter, and the JIT.

This lesson belongs to the Capstone Practice section of the RUNTIME_JVM_RUNTIME module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threads and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize the runtime.

## Objectives

After this lesson, you can:

- Compile Java source into class files using javac.
- Use javap to inspect bytecode, the constant pool, method descriptors, and class metadata.
- Trace a method invocation from source to its corresponding invoke instruction.
- Explain local variables, the operand stack, and stack frames at a practical level.
- Distinguish invokevirtual, invokestatic, invokespecial, invokeinterface, and invokedynamic.
- Describe the path from the launcher through class loading, linking, and initialization to main.
- Distinguish bytecode from machine code and explain the roles of the interpreter and JIT.
- Observe HotSpot class loading and compilation logs.
- Use JFR or JVM tools to supplement runtime evidence.
- Avoid confusing bytecode instructions, method dispatch, and native machine instructions.

## 1. Overview: Source Code to Runtime

The basic path:

~~~text
Source files (.java)
        |
        v
      javac
        |
        v
Class files (.class)
  bytecode + constant pool
  descriptors + attributes
        |
        v
Java launcher
        |
        v
JVM startup
        |
        v
Class loading
        |
        v
Linking
  verification
  preparation
  resolution (may be lazy)
        |
        v
Class initialization
        |
        v
Invoke main
        |
        v
Bytecode execution
  interpreter / compiled code
        |
        v
JIT compilation and runtime optimization
~~~

The steps may overlap. The JVM does not necessarily resolve every symbolic reference immediately when a class is loaded; some resolution can be deferred until needed. Nor does the JIT compile the entire program upfront before running. The JVM may start with an interpreter or initial execution mechanism, then compile hot methods later.

### 1.1. Role of Each Tool

| Tool | Role | What It Does Not Do |
|---|---|---|
| javac | Compiles Java source into class files | Does not pre-generate fully optimized machine code for all CPUs |
| java | Launches the application on the JVM | Does not simply run a .class file like a script |
| javap | Disassembles/displays class file information | Does not execute bytecode |
| jcmd | Sends diagnostic commands to a running JVM | Does not replace a debugger or profiler in all cases |
| JFR/JMC | Collects and analyzes runtime events | Does not automatically explain all business logic |
| JIT compiler | Compiles selected bytecode into machine code at runtime | Does not necessarily compile every method |

### 1.2. Bytecode Is Not Machine Code

Bytecode is the abstract instruction set of the JVM. A class file can run on compatible JVM implementations across different CPU architectures. The JVM implementation is responsible for executing bytecode, either through an interpreter or by compiling to machine code.

Machine code depends on the architecture and runtime environment. One bytecode instruction does not necessarily correspond to one CPU instruction; the JIT can merge, eliminate, or transform multiple bytecodes into a sequence of machine instructions.

## 2. Lab Preparation

Create the directory:

~~~text
jvm-call-trace/
  src/
    lab/
      Greeter.java
      ConsoleGreeter.java
      Calculator.java
      Main.java
  out/
  evidence/
~~~

Use a full JDK so you have javac, java, javap, and jcmd. Record the versions:

~~~bash
java -version
javac -version
javap -version
~~~

It is best to use the same JDK distribution for both compilation and execution so results are easy to compare. A class file can be executed by another JVM if version and class-file compatibility match, but this lab fixes the runtime to reduce variables.

## 3. Writing the Sample Program

The program includes an interface, an implementation, a static method, an instance method, constructors, and an invocation through an interface type.

### 3.1. Interface Greeter

File src/lab/Greeter.java:

~~~java
package lab;

public interface Greeter {
    String greet(String name);
}
~~~

### 3.2. Implementation ConsoleGreeter

File src/lab/ConsoleGreeter.java:

~~~java
package lab;

public final class ConsoleGreeter implements Greeter {
    private final String prefix;

    public ConsoleGreeter(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public String greet(String name) {
        return prefix + ", " + name;
    }
}
~~~

### 3.3. Calculator

File src/lab/Calculator.java:

~~~java
package lab;

public final class Calculator {
    public static int add(int left, int right) {
        return left + right;
    }

    public int multiply(int left, int right) {
        return left * right;
    }
}
~~~

### 3.4. Main

File src/lab/Main.java:

~~~java
package lab;

public final class Main {
    public static void main(String[] args) {
        Greeter greeter = new ConsoleGreeter("Hello");
        Calculator calculator = new Calculator();

        int sum = Calculator.add(2, 3);
        int product = calculator.multiply(sum, 4);
        String message = greeter.greet("JVM");

        System.out.println(message);
        System.out.println("product = " + product);
    }
}
~~~

The program prints a greeting and the multiplication result. The goal is not to optimize the application, but to create different kinds of method invocations to trace.

## 4. Compiling with javac

From the jvm-call-trace directory:

~~~bash
javac -g -d out src/lab/*.java
~~~

Meaning:

- javac invokes the JDK compiler.
- -g requests generating debug information such as line number and local variable tables when supported by the compiler.
- -d out places class files into the out directory according to the package structure.
- Each top-level class/interface in the example produces a corresponding class file.

Verify the files:

~~~text
out/
  lab/
    Greeter.class
    ConsoleGreeter.class
    Calculator.class
    Main.class
~~~

### 4.1. What Does javac Do?

At a high level, javac:

1. Reads source files and handles encoding.
2. Parses syntax.
3. Checks names, types, access, and language rules.
4. Performs semantic analysis and type checking.
5. Lowers Java expressions into an internal representation.
6. Generates bytecode and class-file metadata.

The compiler may perform bytecode-level optimizations, but bytecode remains a format for the JVM rather than CPU machine code.

### 4.2. Class-File Version

A class file contains major and minor versions. A JVM can only run class-file versions within the range supported by the runtime. Use javap -verbose to inspect the version.

If you compile with a newer JDK and run on an older JRE/JDK, you may encounter UnsupportedClassVersionError. Use the --release option of javac to compile for a target Java platform release when API and bytecode compatibility is needed.

Example:

~~~bash
javac --release 17 -g -d out src/lab/*.java
~~~

--release controls the language/API target and class-file version according to the selected release; it does not automatically make all native dependencies or runtime behaviors compatible.

## 5. Inspecting Class Files with javap

View disassembly:

~~~bash
javap -classpath out -c lab.Main
~~~

View private members, descriptors, the constant pool, and attributes:

~~~bash
javap -classpath out -c -p -s -verbose lab.Main
~~~

Commonly used options:

| Option | Description |
|---|---|
| -c | Disassembles method bytecode |
| -p | Shows private members as well |
| -s | Prints JVM descriptors |
| -v | Prints verbose metadata and constant pool |
| -l | Prints line and local variable tables if present |
| -classpath | Specifies where to locate class files |

### 5.1. Reading the Header

In verbose output, look for:

- Class/interface name.
- Access flags.
- This class and superclass.
- Interfaces.
- Major/minor version.
- Constant pool.
- Fields and methods.
- Attributes.

This is class file metadata. It is not a snapshot of runtime object state.

### 5.2. Constant Pool

The constant pool stores constants and symbolic references needed by the class file, for example:

- String constants.
- Numeric constants.
- Class references.
- Field references.
- Method references.
- Interface method references.
- Method handles and invokedynamic-related entries.

An invoke instruction typically references an entry in the constant pool. The JVM uses that symbolic reference to locate the appropriate class/member according to resolution and access checking rules.

## 6. Tracing the main Method

Inspect bytecode:

~~~bash
javap -classpath out -c -p -s lab.Main
~~~

Exact output depends on the JDK/compiler version. One section conceptually looks like:

~~~text
public static void main(java.lang.String[]);
  descriptor: ([Ljava/lang/String;)V
  Code:
     0: new           #...  // class lab/ConsoleGreeter
     3: dup
     4: ldc           #...  // String Hello
     6: invokespecial #...  // ConsoleGreeter."<init>"
     9: astore_1
    10: new           #...  // class lab/Calculator
    13: dup
    14: invokespecial #...  // Calculator."<init>"
    17: astore_2
    18: iconst_2
    19: iconst_3
    20: invokestatic  #...  // Calculator.add
    23: istore_3
    24: aload_2
    25: iload_3
    26: iconst_4
    27: invokevirtual #...  // Calculator.multiply
    30: istore        ...
~~~

Constant pool indices may differ across compilations. Use the actual output from your lab for comparison.

### 6.1. Descriptor of main

Descriptor:

~~~text
([Ljava/lang/String;)V
~~~

Interpretation:

- Parentheses enclose the parameter list.
- [ denotes an array.
- Ljava/lang/String; denotes the reference type java.lang.String.
- V denotes the void return type.

A descriptor is the JVM format used in class files and linkage; it differs from how a method signature is written in Java source.

### 6.2. Local Variable Slots

Because main is a static method, slot 0 holds args. Subsequent local variables are assigned slots by the compiler based on liveness and layout:

- greeter.
- calculator.
- sum.
- product.
- message.

Slot numbers and slot reuse may vary by compiler. Do not assume local variable names are always stored in the class file; debug tables can provide names when compiled with debug information.

### 6.3. Operand Stack

JVM bytecode uses an operand stack to pass operands between instructions. For example:

~~~text
iconst_2
iconst_3
invokestatic Calculator.add:(II)I
~~~

Before invokestatic, the stack holds two int values. The method invocation instruction pops the arguments from the operand stack, executes the method, and pushes the return value onto the stack if the method returns a value.

This is the bytecode model. The JIT may move values into CPU registers or eliminate stack operations in optimized machine code.

## 7. Understanding Key Instructions

### 7.1. new

new creates an object instance that is not yet fully initialized by its constructor. This instruction references a class in the constant pool and may require class loading/linking/initialization according to JVM rules before the object is allocated.

In bytecode you commonly see:

~~~text
new lab/ConsoleGreeter
~~~

### 7.2. dup

dup duplicates the top value on the operand stack. The compiler commonly uses dup in the new + invokespecial constructor sequence to retain the object reference after the constructor completes.

### 7.3. invokespecial

invokespecial is used for several special invocations, commonly:

- Constructors via the <init> method.
- Instance initialization/private method calls according to JVM rules.
- Superclass method calls via super.

Do not interpret invokespecial simply as every non-virtual method; examine the method reference and the instruction's dispatch rules.

### 7.4. invokestatic

invokestatic invokes a static method. No receiver object is needed on the operand stack.

Example:

~~~text
invokestatic lab/Calculator.add:(II)I
~~~

Two int arguments are popped from the operand stack and the int return value is pushed back onto the stack.

### 7.5. invokevirtual

invokevirtual typically invokes an instance method using dynamic dispatch based on the actual runtime class of the receiver, following JVM method resolution and selection rules.

Example:

~~~text
invokevirtual lab/Calculator.multiply:(II)I
~~~

The receiver object and arguments reside on the operand stack. The JVM selects the appropriate implementation based on the receiver's runtime type and method lookup rules.

### 7.6. invokeinterface

invokeinterface represents a method invocation through an interface reference. The JVM selects the implementation matching the actual class of the receiver.

In the example:

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

The variable has declared type Greeter, while the actual object is ConsoleGreeter. The bytecode typically has an invokeinterface instruction targeting Greeter.greet; the implementation that runs is ConsoleGreeter.greet.

### 7.7. invokedynamic

invokedynamic supports call sites linked through a bootstrap method and a method handle. The Java compiler uses this instruction for certain language constructs such as lambda expressions and many cases of string concatenation depending on the JDK.

invokedynamic does not mean the JVM calls a dynamically named method via ordinary reflection. It uses the call site linkage mechanism described in the class file and the bootstrap method.

## 8. Tracing an Interface Invocation

Inspect the bytecode of ConsoleGreeter and Main:

~~~bash
javap -classpath out -c -p lab.ConsoleGreeter
javap -classpath out -c -p lab.Main
~~~

In Main:

1. Create ConsoleGreeter.
2. Store the reference into a local variable of type Greeter.
3. Load the receiver and argument onto the operand stack.
4. Call the interface method via invokeinterface.
5. Receive the String return value.

### 8.1. Declared Type vs. Runtime Type

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
~~~

The declared type determines which members source code can access at compile time. The object's runtime type participates in dynamic dispatch for virtual and interface calls.

### 8.2. Dispatch Does Not Mean No JIT Inlining

invokeinterface describes the call semantics at the bytecode level. Once the runtime knows the receiver profile, the JIT can optimize and inline the method if conditions are suitable.

If receiver types change or an assumption no longer holds, the JVM can use guards, deoptimization, or different compiled code to preserve semantics.

Therefore, bytecode still contains invokeinterface even though the machine code generated by the JIT may no longer contain a direct interface call.

## 9. Class Loading, Linking, and Initialization Before Invocation

When the launcher starts the application, the JVM needs to load the class containing main and related classes as execution requires. Before a method is executed, the runtime may need to load and link referenced classes and members.

### 9.1. Loading

The class loader locates bytecode and defines the class. The source can be a directory, JAR, module, or custom loader.

### 9.2. Linking

Linking consists of:

- Verification: checks that the class file and bytecode are valid according to JVM rules.
- Preparation: allocates static fields and sets default values.
- Resolution: converts symbolic references into runtime references; this may be lazy.

### 9.3. Initialization

Initialization runs static field initializers and static blocks in <clinit>. It is triggered by active use such as creating an instance, calling a static method, or reading/writing a static field that is not a compile-time constant.

### 9.4. Constructor Is Not the Class Initializer

The constructor <init> runs for each created object. The class initializer <clinit> runs once per class identity. These two are distinct:

| Component | When | How Many Times |
|---|---|---|
| <clinit> | When the class identity is initialized | Once |
| <init> | When creating each instance | Each new or corresponding constructor chaining |

## 10. Running the Program on the JVM

From the lab directory:

~~~bash
java -cp out lab.Main
~~~

The launcher identifies the runtime, creates the JVM process or uses the appropriate launch mechanism, configures the classpath/module path, and instructs the JVM to invoke the main class.

### 10.1. Classpath

-cp or -classpath specifies where to locate application classes and resources for the corresponding class loader. The classpath is not a list of all loaded classes; a class is only loaded when the runtime needs it or a loader explicitly requests it.

~~~bash
java -cp out:lib/example.jar lab.Main
~~~

On Windows, the path separator is usually a semicolon:

~~~powershell
java -cp "out;lib\example.jar" lab.Main
~~~

### 10.2. Main Method

The launcher locates a valid entry point according to Java launcher rules and calls main. In the example:

~~~java
public static void main(String[] args)
~~~

main is static, so no instance of Main needs to be created. The JVM passes a String array containing command-line arguments.

### 10.3. Runtime Exceptions

If a class cannot be found, you may see ClassNotFoundException or NoClassDefFoundError depending on the API and timing. If a class file is incompatible, you may see UnsupportedClassVersionError. If linkage or access constraints are violated, you may see specific LinkageError subtypes.

Read the exception type, cause, class name, and loader context. Do not lump every startup error together as "JVM cannot find the class".

## 11. Interpreter and JIT Compiler

Bytecode can be executed by an interpreter or compiled machine code. Details depend on the JVM implementation and flags.

### 11.1. Interpreter

The interpreter reads bytecode instructions and executes their corresponding semantics. This is a flexible execution path suited for methods not yet hot enough to compile.

The interpreter does not necessarily translate each bytecode into exactly one machine instruction. An implementation may use a template/interpreter dispatch mechanism and internal optimizations.

### 11.2. JIT Compiler

The JIT observes runtime behavior and compiles methods or code regions deemed hot into machine code. Compilation may apply:

- Inlining.
- Constant propagation.
- Dead code elimination.
- Loop optimizations.
- Escape analysis and scalar replacement when applicable.
- Devirtualization based on profiling and assumptions.

JIT optimizations based on assumptions can be guarded. If an assumption is invalidated, the JVM can deoptimize back to the correct execution path.

### 11.3. Tiered Compilation

HotSpot commonly uses tiered compilation in many server configurations. Code may progress through the interpreter and different compilation levels, using profiling to decide on more aggressive optimizations.

Do not assume every JVM implementation has the exact same tiers or thresholds. Check the flags and logs of the exact runtime in use.

### 11.4. Warmup

Running a program once is usually insufficient to measure steady-state performance. The JIT needs time to gather profiles and compile code. Benchmarks should separate:

- Startup latency.
- First invocation latency.
- Warmup period.
- Steady-state throughput/latency.

If the target is startup, do not accidentally include warmup in one run while excluding it from another.

## 12. Observing Class Loading and JIT Compilation Logs

### 12.1. Class Loading

Run:

~~~bash
java -Xlog:class+load=info -cp out lab.Main
~~~

The log can show where each class was loaded from. Tags and log levels may vary by JDK; check with:

~~~bash
java -Xlog:help
~~~

### 12.2. JIT Compilation

On HotSpot, you can use:

~~~bash
java -XX:+PrintCompilation -cp out lab.Main
~~~

Or unified logging:

~~~bash
java -Xlog:jit+compilation=debug -cp out lab.Main
~~~

Supported flags and tags depend on the JDK. Output shows selected compilation events, not all internal optimization decisions.

### 12.3. Inlining Decisions

Some HotSpot builds provide diagnostic flags such as PrintInlining, which typically require compilation logging to be enabled and can produce large output. Use them in labs or diagnostic environments; do not treat diagnostic flags as stable application APIs.

### 12.4. Distinguishing Compilation from Execution

A method appearing in a compilation log does not prove every invocation of that method ran compiled code from the beginning. The method may have executed before compilation, then switched to the compiled version; deoptimization may also occur.

## 13. Using JFR to Connect Methods with Runtime

JFR can collect CPU samples, method profiling, compilation, class loading, GC, and thread events depending on the JDK and settings.

### 13.1. Capturing a Recording

~~~bash
java -XX:StartFlightRecording=filename=evidence/run.jfr,settings=profile,dumponexit=true -cp out lab.Main
~~~

For a running process:

~~~bash
jcmd <pid> JFR.start name=trace settings=profile duration=2m filename=evidence/trace.jfr
~~~

### 13.2. Questions to Answer

- Which methods consume the most CPU?
- Which call paths appear in hot samples?
- Which methods were compiled during the measurement window?
- Was there any class loading or allocation burst?
- Which threads executed the method?
- Did GC pauses or blocking events affect the invocation?

The JFR profile preset has overhead, and the event set depends on the JDK and settings. For accurate benchmarks, keep settings consistent or separate performance runs from diagnostic runs.

### 13.3. JFR Does Not Replace javap

javap shows what bytecode the compiler generated in the class file. JFR shows what happened at runtime over a time window. The two sources complement each other:

- javap: static structure and instructions.
- JFR: dynamic behavior, CPU, compilation, allocation, GC, and threads.

## 14. A Method Invocation End-to-End

Consider:

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

You can trace it as follows:

1. javac verifies that ConsoleGreeter implements Greeter and that greet has a matching signature.
2. javac emits class files and constant pool entries for class, interface, and method references.
3. Main bytecode allocates ConsoleGreeter via new and invokespecial <init>.
4. The reference is stored in a local variable.
5. When calling greet, bytecode typically loads the receiver and argument onto the operand stack.
6. invokeinterface references Greeter.greet in the constant pool.
7. The JVM resolves the symbolic reference and selects the implementation based on the receiver's runtime type.
8. ConsoleGreeter.greet runs via the interpreter or compiled code.
9. The String result is pushed onto the operand stack and stored into a local variable.
10. If the method becomes hot, the JIT may compile and inline the call on subsequent executions.

Steps 7–10 describe general semantics and runtime behavior; the JVM may optimize and transform the execution path while preserving observable results per the specification.

## 15. Practice: Comparing Bytecode Across Source Changes

Replace Main with:

~~~java
public static void main(String[] args) {
    Calculator calculator = new Calculator();
    System.out.println(calculator.multiply(2, 3));
}
~~~

Recompile and inspect:

~~~bash
javac -g -d out src/lab/*.java
javap -classpath out -c -p lab.Main
~~~

Compare with the previous version:

- How the instruction count changed.
- Whether the static call is still present.
- Whether interface dispatch is present.
- How local variable slots changed.
- How constant pool entries changed.

Bytecode offsets do not need to remain identical between two compilations. The compiler can change the instruction sequence when source code changes or across different JDK/compiler versions.

## 16. Practice: Replacing an Interface Call with a Concrete Call

Change:

~~~java
Greeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

to:

~~~java
ConsoleGreeter greeter = new ConsoleGreeter("Hello");
String message = greeter.greet("JVM");
~~~

Recompile and disassemble again.

The compiler may emit invokevirtual instead of invokeinterface because of the concrete declared type. However, changing the declared type in source does not always mean faster machine code. The JIT can devirtualize and inline an interface call as well if profiling shows a monomorphic receiver and optimization conditions are satisfied.

Measure performance with benchmarks that include warmup and multiple runs; do not draw conclusions from bytecode instruction counts alone.

## 17. Tracing Constructors and Class Initializers

Inspect:

~~~bash
javap -classpath out -c -p lab.ConsoleGreeter
~~~

A constructor typically contains:

- aload_0 to load this.
- invokespecial calling the superclass constructor.
- putfield to assign instance fields.
- return.

Inspect a class with a static initializer:

~~~java
public class Config {
    static final int LIMIT = 10;
    static final Integer BOXED_LIMIT = 10;

    static {
        System.out.println("Config initialized");
    }
}
~~~

Disassemble:

~~~bash
javap -classpath out -c -p -verbose lab.Config
~~~

The compiler can represent a constant variable with a ConstantValue attribute; object fields or static blocks typically generate a <clinit> method. Reading an inlined primitive/String constant does not necessarily trigger initialization; reading BOXED_LIMIT is an actual static field access and can trigger initialization.

The constructor <init> runs every time an object is created, whereas <clinit> runs once per class identity. Do not confuse these two methods.

## 18. Limitations When Reading javap

- Bytecode is compiler output, not the original source code.
- Local variable names may be absent if debug information is missing.
- Constant pool indices are not stable across compilations.
- Bytecode instructions do not map one-to-one to machine instructions.
- javap does not show which methods are hot in a workload.
- javap does not directly show all optimizations performed by the JIT.
- A method may be inlined so no corresponding call instruction remains in machine code.
- The JIT may deoptimize when assumptions no longer hold.
- Runtime resolution may be lazy; not every symbolic reference is resolved at load time.

For a complete picture, combine class file inspection with runtime logs, JFR, profilers, and benchmarks.

## 19. Common Errors in the Lab

| Symptom | Possible Cause | How to Check |
|---|---|---|
| javac cannot find symbol | Missing source/dependency or wrong package | Check source path and classpath |
| java cannot find main class | Wrong classpath or fully qualified name | Check -cp and package |
| UnsupportedClassVersionError | Class file is newer than runtime supports | Compare javac/java versions and --release |
| NoClassDefFoundError | Missing dependency or linkage error | Check classpath, loader, and cause |
| javap cannot find class | Wrong javap classpath | Point -classpath to the output directory |
| Local variable names missing | Compiled without debug info | Compile with -g |
| No JIT compilation seen | Program too short / not hot enough | Create a repeated workload and check flags/logs |
| No class load log seen | Unsupported tag/log option or class already loaded earlier | Check -Xlog:help and use a fresh process |
| Interface call missing in machine code | JIT inlined/devirtualized it | Distinguish bytecode from compiled code |

## 20. Trace Report Template

~~~text
Environment:
  JDK vendor/version/build:
  OS / architecture:
  javac version:
  java version:
  Application classpath:

Build:
  javac command:
  Output class files:
  Class-file major version:

Bytecode:
  Main descriptor:
  Constructor instructions:
  Static call instruction:
  Virtual/interface call instruction:
  Relevant constant pool references:

Runtime:
  Class loading evidence:
  Initialization evidence:
  Interpreter/JIT evidence:
  JFR recording:
  Hot methods / CPU samples:

Interpretation:
  Source expression:
  Bytecode instruction:
  Runtime receiver type:
  Selected implementation:
  Optimization observed:
  Limitations / uncertainty:
~~~

Record actual output from the JDK in use. If a log or event is absent, record N/A rather than guessing.

## 21. Completion Checklist

- Recorded JDK and javac versions.
- Compiled source with javac.
- Verified the class file layout.
- Inspected Main with javap -c -p -s -verbose.
- Read method descriptors and constant pool references.
- Traced new, dup, invokespecial, and constructor execution.
- Traced invokestatic and invokevirtual.
- Observed invokeinterface in the call through Greeter.
- Distinguished the operand stack from local variable slots.
- Explained loading, linking, and initialization.
- Ran the application with java and verified the output.
- Observed class loading logs.
- Checked JIT compilation evidence when the workload became hot.
- Used JFR or runtime telemetry to supplement dynamic behavior.
- Distinguished bytecode from machine code.
- Documented limitations of javap and measurements.

## Conclusion

To trace a Java program, start from source and javac, then use javap to inspect the class file, descriptors, constant pool, and bytecode instructions. From the instructions, identify the operand stack, local variables, receiver, and invocation kind. At runtime, the JVM loads classes, links required references, initializes classes upon active use, and executes bytecode via the interpreter or compiled code.

Bytecode reveals the semantics generated by the compiler; runtime logs and JFR reveal how the JVM executed the program under a specific workload. The JIT can inline or transform calls, so never infer machine code directly from a single javap instruction. Combining javac, javap, class loading/compilation logs, JFR, and controlled measurements builds an end-to-end trace from source to actual invocation on the JVM.
