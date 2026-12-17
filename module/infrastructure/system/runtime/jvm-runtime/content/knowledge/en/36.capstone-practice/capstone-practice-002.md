# Experimenting with Class Loading, Linking, and Static Initialization Timing

When a class is used for the first time, the JVM does not necessarily perform all work in a single step. The class lifecycle consists of loading, linking, and initialization. Linking comprises verification, preparation, and resolution; part of resolution may be performed lazily when the runtime needs a symbolic reference. Initialization executes static field initializers and static blocks compiled into the special <clinit> method.

Distinguishing these phases explains why a class can be loaded while its static block has not yet run, why a verification error can surface before a method is called, why reading a compile-time constant does not necessarily trigger initialization, and why two threads touching the same class simultaneously can cause one thread to wait. This lab uses logs, reflection, and timestamps to observe these milestones, while also checking initialization order and behavior when initialization fails.

This lesson belongs to the Capstone Practice section of the RUNTIME_JVM_RUNTIME module. The content focuses on repeatable experiments, reading class loading/initialization logs, and the limits of inferring linking duration from logs.

## Objectives

After this lesson, you can:

- Distinguish loading, linking, and initialization in the JVM class lifecycle.
- Explain verification, preparation, and resolution.
- Identify which operations trigger class initialization.
- Distinguish compile-time constants from static fields that require initialization.
- Observe the ordering of static field initializers, static blocks, superclasses, and interfaces with default methods.
- Use Class.forName with the initialize flag to control experiments.
- Read class loading, class initialization, and verification logs.
- Understand synchronization when multiple threads initialize the same class concurrently.
- Recognize ExceptionInInitializerError, NoClassDefFoundError, and deadlocks caused by cyclic initialization dependencies.
- Write conclusions from timestamps and logs without equating class loading with class initialization.

## 1. Three Phases in the Class Lifecycle

The lifecycle of a class is commonly described in three major phases:

~~~text
                  Class requested
                         |
                         v
                    LOADING
              locate bytecode and define
                         |
                         v
                    LINKING
              +---------------------+
              | Verification        |
              | Preparation         |
              | Resolution          |
              +---------------------+
                         |
                         v
                 INITIALIZATION
              run static field init
              and static initializers
                         |
                         v
                 Class initialized
~~~

This is a conceptual model. The JVM may defer some linking work, especially resolution, until a symbolic reference needs to be used. Classes may also be loaded and linked at different times depending on the execution path.

### 1.1. Loading

Loading is the process by which the JVM locates the bytecode representation of a class/interface and creates its runtime representation. A class loader determines the bytecode source, reads the bytes, and invokes a class definition mechanism such as defineClass.

Loading answers:

- What is the binary name of the class?
- Which loader is requesting the class?
- Does the bytecode come from a JAR, directory, module, or custom source?
- Has the class already been loaded by that loader?

Loading does not mean static field initializers have run.

### 1.2. Linking

Linking prepares the class so the JVM can execute it safely. Under the JVM model, linking includes:

1. Verification.
2. Preparation.
3. Resolution.

Steps may be performed incrementally or lazily depending on the implementation and when the runtime needs the information.

### 1.3. Initialization

Initialization executes the class's initializers:

- Assigns values to static fields in declaration order.
- Runs static initializer blocks in textual order.
- Executes code compiled into the special <clinit> method.

Initialization occurs only once per class identity within a class loader. Two classes with the same binary name defined by two different defining loaders are two distinct class identities; each identity has its own initialization.

## 2. What Does Linking Include?

### 2.1. Verification

Verification checks whether bytecode obeys the JVM's safety constraints. Checks include:

- Valid class file and constant pool structure.
- Consistent data types on the operand stack and in local variables.
- Proper usage of bytecode instructions.
- Consistent control flow and stack map frames.
- Access rules and certain class file constraints.

Verification helps the JVM detect invalid bytecode before or during class usage. It does not prove business logic correctness and does not replace application security checks.

### 2.2. Preparation

Preparation creates static fields and sets default values according to their data types. At this stage, the JVM has not yet executed static assignment expressions from the source code.

Example:

~~~java
public class Limits {
    static int retries = 5;
    static Object cache = new Object();
}
~~~

During preparation:

- retries receives the default value of int, which is 0.
- cache receives the default value of a reference, which is null.

When initialization runs, the assignment expressions are executed:

- retries becomes 5.
- cache points to a new object.

This distinction is critical when another class observes state during complex or recursive initialization scenarios.

### 2.3. Resolution

Resolution converts symbolic references in the runtime constant pool into concrete runtime references, such as identifying a referenced class, field, or method.

For example, bytecode may contain symbolic references to:

- Another class.
- A field.
- A method.
- An interface method.

The JVM may resolve some symbolic references eagerly or defer them until first use. Therefore:

- A loaded class does not imply every reference has been resolved.
- Logs do not necessarily show a single, contiguous resolution phase.
- Errors related to symbolic references may surface when a code path first touches that reference.

Related errors can include NoClassDefFoundError, NoSuchMethodError, NoSuchFieldError, IllegalAccessError, and IncompatibleClassChangeError. Read the specific cause; not every error in this group is caused solely by resolution.

## 3. What Triggers Initialization?

The Java Language Specification defines active-use operations that cause a class to be initialized when needed. Common cases:

- Creating an instance via new.
- Calling a static method declared in the class.
- Reading or writing a static field that is not a compile-time constant.
- Certain reflection operations requiring static values or instance creation.
- Class.forName with initialize=true.

Cases that typically do not trigger initialization on their own:

- Calling ClassLoader.loadClass.
- Class.forName with initialize=false.
- Obtaining a class literal such as Example.class.
- Reading a compile-time constant that the compiler inlined into the caller.
- Certain introspection operations, such as listing declared methods/fields, if no static value is read or instance created.

Do not infer initialization merely because a class name appears in source code. Determine the actual bytecode/runtime operation being executed.

### 3.1. new

~~~java
Example value = new Example();
~~~

Before creating the first instance of Example, the JVM ensures Example is initialized. Required superclasses are also initialized according to specification rules.

### 3.2. Calling a Static Method

~~~java
Example.run();
~~~

If Example is not yet initialized, the JVM performs initialization before the static method executes.

### 3.3. Reading a Non-Constant Static Field

~~~java
int timeout = Settings.DEFAULT_TIMEOUT;
~~~

If DEFAULT_TIMEOUT is not a compile-time constant variable, accessing the field triggers initialization of the class/interface declaring the field according to JVM rules.

### 3.4. Compile-Time Constants

A constant variable is a final variable of primitive type or String initialized with a constant expression. The compiler may inline its value into the caller's bytecode.

~~~java
public class Settings {
    public static final int RETRIES = 3;
    public static final String MODE = "safe";
    public static final Integer BOXED_RETRIES = 3;
}
~~~

RETRIES and MODE can be constant variables. BOXED_RETRIES is not a constant variable because its type is Integer, not a primitive or String.

Consequently, reading Settings.RETRIES or Settings.MODE does not necessarily initialize Settings. Reading Settings.BOXED_RETRIES is a real static field access and can trigger initialization.

### 3.5. Class Literal

~~~java
Class<?> type = Settings.class;
~~~

A class literal may cause the class to be loaded if needed, but it is not an active use that triggers class initialization. Do not treat a class literal as proof that the static initializer has run.

## 4. Static Initialization Order

Within a class, static field initializers and static blocks execute in the order they appear in source. They are combined into the logic of <clinit>.

~~~java
public class OrderDemo {
    static {
        System.out.println("static block A");
    }

    static int value = printAndReturn();

    static {
        System.out.println("static block B");
    }

    private static int printAndReturn() {
        System.out.println("field initializer");
        return 7;
    }
}
~~~

Observed order:

1. static block A.
2. field initializer.
3. static block B.

### 4.1. Default Values Before Initializers

Preparation sets default values before initialization executes. During initialization, field initializers and static blocks run in textual order.

If a static block reads a field declared below it, that field may still hold its default value at the time of the read.

~~~java
public class TextualOrder {
    static {
        System.out.println("first read = " + value);
    }

    static int value = 42;
}
~~~

The first read result can be 0 because the static block executes before the assignment value = 42. This is why static dependencies should be placed in clear order and subtle order-dependent logic avoided.

### 4.2. Superclass Initialization Before Subclass

When a class is initialized, its superclass must be initialized first. Only then does the initializer of the current class run.

~~~java
class Parent {
    static {
        System.out.println("Parent initialized");
    }
}

class Child extends Parent {
    static {
        System.out.println("Child initialized");
    }
}
~~~

On the first active use of Child, output shows Parent before Child.

### 4.3. Interfaces with Default Methods

When initializing a class, the JVM must also initialize required superinterfaces per Java rules, specifically superinterfaces that declare default methods. The traversal follows a defined recursive order per the specification.

Not every parent interface is initialized simply because a class implements it. An interface without default methods may remain uninitialized when the implementing class is initialized.

### 4.4. Direct Interface Initialization

When an interface undergoes active use per initialization rules, initializing that interface does not mean all of its superinterfaces are initialized. Distinguish class initialization rules from interface initialization rules.

## 5. Practice A: Controlling Initialization with Class.forName

Create the lab directory:

~~~text
class-init-lab/
  src/
    lab/InitTimingLab.java
    lab/Target.java
  out/
~~~

### 5.1. Target Class

File Target.java:

~~~java
package lab;

public class Target {
    public static final int COMPILE_TIME_VALUE = 42;
    public static final String COMPILE_TIME_TEXT = "constant";

    public static final Integer BOXED_VALUE = 42;
    public static int runtimeValue = mark("runtimeValue", 7);

    static {
        System.out.println("Target static block");
    }

    private static int mark(String label, int value) {
        System.out.println("initialize " + label);
        return value;
    }

    public static void run() {
        System.out.println("Target.run");
    }
}
~~~

### 5.2. Experiment Program

File InitTimingLab.java:

~~~java
package lab;

public final class InitTimingLab {
    public static void main(String[] args) throws Exception {
        String name = "lab.Target";
        ClassLoader loader = InitTimingLab.class.getClassLoader();

        System.out.println("1. before Class.forName(false)");
        Class<?> type = Class.forName(name, false, loader);
        System.out.println("2. after Class.forName(false)");
        System.out.println("class = " + type.getName());
        System.out.println("loader = " + type.getClassLoader());

        System.out.println("3. before reading compile-time constant");
        System.out.println(Target.COMPILE_TIME_VALUE);
        System.out.println("4. after reading compile-time constant");

        System.out.println("5. before reading boxed field");
        System.out.println(Target.BOXED_VALUE);
        System.out.println("6. after reading boxed field");

        System.out.println("7. before Class.forName(true)");
        Class.forName(name, true, loader);
        System.out.println("8. after Class.forName(true)");
    }
}
~~~

### 5.3. Compile and Run

~~~bash
javac -d out src/lab/Target.java src/lab/InitTimingLab.java
java -cp out lab.InitTimingLab
~~~

### 5.4. What to Observe

- Class.forName with initialize=false requests class loading without running the static initializer.
- Printing the class name and defining loader does not trigger initialization.
- Reading COMPILE_TIME_VALUE can be inlined by the compiler, so Target does not need to be initialized.
- Reading BOXED_VALUE is a static field access for a non-constant variable, so Target is initialized before returning the value.
- Class.forName with initialize=true does not run the initializer a second time if the class is already initialized.

Because BOXED_VALUE is read before the Class.forName(true) step, the lines initialize runtimeValue and Target static block appear before marker 6. The subsequent Class.forName(true) call only confirms the class is already initialized.

### 5.5. Inspecting Bytecode

Use javap:

~~~bash
javap -classpath out -c -verbose lab.InitTimingLab
~~~

Locate the bytecode reading COMPILE_TIME_VALUE. The compiler has typically substituted the constant value directly into the caller, so there is no getstatic to Target.COMPILE_TIME_VALUE. For BOXED_VALUE, bytecode typically contains getstatic.

Bytecode provides strong evidence to explain why a source expression does not cause active use at runtime.

## 6. Practice B: Superclass, Interface, and Static Block Ordering

Create the classes:

~~~java
package lab;

class Base {
    static {
        System.out.println("Base <clinit>");
    }
}

interface Marker {
    int VALUE = InitLog.print("Marker field");
}

interface WithDefault {
    int VALUE = InitLog.print("WithDefault field");

    default void execute() {
        System.out.println("default execute");
    }
}

class InitLog {
    static int print(String message) {
        System.out.println(message);
        return 1;
    }
}

class Derived extends Base implements Marker, WithDefault {
    static {
        System.out.println("Derived <clinit>");
    }
}
~~~

Create main:

~~~java
package lab;

public final class OrderLab {
    public static void main(String[] args) throws Exception {
        System.out.println("before Derived");
        Class.forName("lab.Derived", true, OrderLab.class.getClassLoader());
        System.out.println("after Derived");
    }
}
~~~

Compile and run:

~~~bash
javac -d out src/lab/*.java
java -cp out lab.OrderLab
~~~

Results should be interpreted according to the rules:

- Base is initialized before Derived.
- A superinterface declaring a default method may need to be initialized before the implementing class.
- Marker declares no default methods; do not assume it was initialized merely because Derived was initialized.
- If Marker.VALUE is read directly, that operation can trigger initialization of the Marker interface.

To observe more clearly, add static blocks to interfaces or test direct active use of an interface. Note that fields in an interface are implicitly public static final; if an initializer is not a constant expression, field initialization remains part of interface initialization.

## 7. Practice C: Observing Class Loading and Initialization Logs

HotSpot unified logging provides tags related to class loading and initialization. For example:

~~~bash
java \
  -Xlog:class+load=info,class+init=info,verification=info \
  -cp out lab.InitTimingLab
~~~

You can write logs to a file:

~~~bash
java \
  -Xlog:class+load=info,class+init=info,verification=info:file=/evidence/class-lifecycle.log:time,uptime,level,tags \
  -cp out lab.InitTimingLab
~~~

Tags and log levels depend on the JDK. Verify on the target runtime with:

~~~bash
java -Xlog:help
~~~

### 7.1. class+load

The class+load log helps observe classes being loaded, their source, and some loader details. Use it to determine whether a class appears before or after an application milestone.

A class load log does not prove the static initializer has run.

### 7.2. class+init

The class+init log helps observe events related to class initialization. Cross-reference with markers in static blocks to confirm order and timing.

A class may appear in class+load earlier and only be initialized when active use occurs.

### 7.3. verification

Verification logging can provide evidence of the bytecode verification process. Detail level and formatting vary by JDK. Not every linking step has a single easily identifiable log line.

### 7.4. Resolution

Resolution can be performed lazily. Some JDKs provide logs related to class resolution; check available tags via -Xlog:help. Do not assume there is a single event marking all of linking complete.

## 8. Timing Each Milestone

You can use System.nanoTime to measure elapsed time between operations within the same process.

~~~java
long start = System.nanoTime();
Class<?> type = Class.forName("lab.Target", false, loader);
long loaded = System.nanoTime();

Class.forName("lab.Target", true, loader);
long initialized = System.nanoTime();

System.out.printf(
        "load request elapsed=%.3f ms%n",
        (loaded - start) / 1_000_000.0);
System.out.printf(
        "init request additional=%.3f ms%n",
        (initialized - loaded) / 1_000_000.0);
~~~

### 8.1. Do Not Call This an Exact Linking Measurement

The Class.forName(false) duration measures the path of that call: finding the class, loading if necessary, and whatever runtime work is required at that moment. It does not guarantee all verification, preparation, and resolution have completed.

The Class.forName(true) duration may include initialization as well as deferred linking/resolution work. Therefore, do not attribute the entire delta solely to <clinit> without additional evidence.

### 8.2. Measuring <clinit> Separately

In a lab, you can record System.nanoTime markers at the start and end of a static block or helper invoked from a field initializer. This measures application-controlled code, though logging and runtime overhead still apply.

Do not use System.out.println in high-precision benchmarks. Console I/O can take longer than the initialization work being measured. Use minimal markers or JFR/event instrumentation and run multiple trials in fresh processes.

### 8.3. Class Initialization Happens Only Once

A class identity is initialized only once. If you run Class.forName(true) multiple times in the same process, subsequent calls do not re-measure static initialization. To compare cold initialization, each trial requires a fresh JVM process or a new class identity in a separate class loader.

## 9. Synchronization When Multiple Threads Initialize the Same Class

The JVM guarantees class initialization is synchronized. One thread performs initialization; other threads must wait until that process completes.

### 9.1. Model

~~~text
Thread A: active use Target
       |
       v
   starts <clinit>
       |
       +------------------+
       |                  |
       v                  v
Thread B: active use   Thread C: active use
Target                 Target
       |                  |
       v                  v
   waits init          waits init
       |                  |
       +--------+---------+
                |
                v
       Thread A completes init
                |
                v
       B and C proceed
~~~

Other threads observe the initialized state under JVM memory synchronization rules. You do not need to write your own synchronized block around static initializers to ensure once-only initialization.

### 9.2. Long-Running Static Initializers

If <clinit> performs I/O, makes network calls, waits on locks, or initializes heavy dependencies, the first thread is held up. Other threads making active use of the class may also have to wait.

Avoid placing blocking work or external system dependencies inside static initializers. Prefer lazy initialization with explicit lifecycle APIs and timeouts.

### 9.3. Deadlocks from Dependency Cycles

Two classes can create an initialization dependency cycle:

- Thread A begins initializing ClassA and then needs ClassB.
- Thread B begins initializing ClassB and then needs ClassA.
- Each thread holds initialization progress for its own class while waiting on the other class.

This can cause a class initialization deadlock. A thread dump can show threads waiting in code paths related to class initialization.

Design away cross-subsystem static initializer calls. Moving the dependency graph into an explicit bootstrap step is usually easier to control.

## 10. Failures When Static Initialization Throws

If code inside a class initializer throws an exception, the class can enter an erroneous state within that class loader.

### 10.1. ExceptionInInitializerError

If a non-Error exception escapes an initializer, the JVM typically wraps it in ExceptionInInitializerError on the first failed initialization attempt.

~~~java
public class BrokenConfig {
    static {
        if (System.getProperty("lab.fail") != null) {
            throw new IllegalStateException("configuration unavailable");
        }
    }
}
~~~

Run:

~~~bash
java -Dlab.fail=true -cp out lab.BrokenConfigDemo
~~~

The first active use can throw ExceptionInInitializerError with IllegalStateException as its cause.

### 10.2. NoClassDefFoundError on Subsequent Uses

After class initialization fails, that class identity is not considered successfully initialized. Subsequent active uses typically throw NoClassDefFoundError indicating the class could not be initialized.

This is why logs may show ExceptionInInitializerError on the first attempt and NoClassDefFoundError on subsequent requests. Always look for the root failure in the first initialization attempt.

### 10.3. Recovering with a New Class Loader?

The class identity is marked erroneous within the current defining loader. Another defining loader can define a new class identity from the corresponding bytecode, though this is not a normal recovery pattern for applications.

Do not create new loaders merely to hide static initialization failures. Fix the root cause and manage lifecycle explicitly.

## 11. Lazy Initialization and the Initialization-on-Demand Holder

One way to defer singleton creation is the initialization-on-demand holder:

~~~java
public final class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
~~~

Holder is initialized only when instance() first accesses Holder.INSTANCE. The JVM guarantees class initialization synchronization, so this pattern can create a thread-safe lazy singleton when the constructor has no dangerous side effects.

### 11.1. When Is Holder Unsuitable?

- Initialization requires runtime parameters.
- Retries are needed when a dependency is temporarily unavailable.
- Explicit close/shutdown is required.
- Initialization can fail and needs a recovery policy.
- Multiple configurations or per-tenant instances exist.

In those cases, a lifecycle manager or dependency injection container is usually more appropriate than a static initializer.

## 12. Distinguishing Class Loading from Class Initialization in Logs

A class can be loaded early due to:

- Another class referencing it in its constant pool.
- Framework classpath scanning.
- Reflection or service discovery.
- Verification/resolution of an execution path.
- Explicit loading by a class loader.

However, static initialization only runs when active use occurs per the rules.

### 12.1. Example

~~~text
10.000 ms  class lab.Target loaded
10.005 ms  application continues bootstrap
10.100 ms  endpoint becomes ready
12.500 ms  first request accesses Target.BOXED_VALUE
12.501 ms  Target initialization begins
12.503 ms  Target initialization completes
~~~

In this example, Target is loaded before readiness but only initialized when the first request touches a static field. If you only measure startup up to readiness, initialization cost is missed and shows up in first-request latency.

### 12.2. Why Frameworks Can Cause Early Class Loading

Frameworks may scan annotations, read metadata, or generate proxies during startup. These operations can load many classes. Not every reflection operation initializes a class, though frameworks may actively instantiate objects or read static fields, causing initialization to occur.

During investigation, distinguish:

- Class loaded to read metadata.
- Class verified/linked.
- Class initialized due to active use.
- Instance created and constructor executed.

## 13. Measuring Startup and First-Use Latency

If your goal is optimizing startup, determine whether initialization happens before or after readiness.

### 13.1. Milestones to Record

- Process start.
- JVM bootstrap complete per chosen milestone.
- Class loaded.
- Class initialized.
- Application ready.
- First request start/end.

### 13.2. Analyzing Cost Shifting

A lazy initialization change can make readiness faster while increasing first-request latency. Conversely, eager initialization lengthens startup while reducing first-request latency.

Evaluate both:

| Strategy | Readiness | First Request | Failure Visibility |
|---|---|---|---|
| Eager initialization | May be slower | Usually less initialization work | Errors surface at startup |
| Lazy initialization | May be faster | First call may be slower | Errors surface when feature is used |

No single choice fits every system. The decision depends on SLOs, traffic patterns, readiness semantics, and retry capability.

## 14. Investigation Tools

### 14.1. Unified Logging

~~~bash
java -Xlog:class+load=info,class+init=info -jar application.jar
~~~

Check tags with java -Xlog:help on the exact JDK.

### 14.2. javap

~~~bash
javap -c -verbose -classpath out lab.InitTimingLab
javap -c -verbose -classpath out lab.Target
~~~

Look for:

- getstatic/putstatic.
- invokestatic.
- new.
- Method <clinit>.
- ConstantValue attribute.

Bytecode helps explain active use and compile-time constant inlining.

### 14.3. JFR

JFR can provide a timeline of class loading, thread starts, allocation, CPU, and GC. Available events depend on the JDK and recording settings. Use the same JDK and settings when comparing.

~~~bash
jcmd <pid> JFR.start name=class-init settings=profile duration=5m filename=/evidence/class-init.jfr
~~~

JFR does not necessarily provide a complete event for every verification/preparation/resolution step. Combine it with unified logs and application markers.

### 14.4. Thread Dump

If startup or the first request hangs during class initialization:

~~~bash
jcmd <pid> Thread.print
~~~

Look for threads waiting in or executing static initializers. Correlate stack traces with class dependencies and lock ownership. A single thread dump is a snapshot; take additional snapshots after an interval if you need to distinguish temporary waiting from a deadlock.

## 15. Repeatable Experiment Procedure

1. Verify JDK vendor/version/build and classpath.
2. Compile the lab from clean source.
3. Run each experiment in a fresh process so the class has not been initialized previously.
4. Enable class+load and class+init logs.
5. Record markers before/after Class.forName(false).
6. Inspect class metadata without creating an instance.
7. Read a compile-time constant and inspect caller bytecode.
8. Read a non-constant static field to trigger initialization.
9. Test superclass/interface ordering.
10. Test initializer failure in a separate process.
11. Test multiple threads performing concurrent active use of a class.
12. Save logs, output, JDK version, and command line.
13. Repeat runs to separate startup cost from filesystem/JIT/cache noise.

Do not run multiple variants in the same process if the goal is measuring first initialization, because a class identity is initialized only once.

## 16. Common Misconceptions

1. **"Once a class is loaded, its static block has run."** False. Loading and initialization are distinct phases.
2. **"Class.forName(name, false, loader) initializes the class."** False. The false flag requests not initializing the class.
3. **"ClassLoader.loadClass always runs <clinit>."** False. Loading does not imply initialization.
4. **"Linking always completes immediately after loading."** False. Resolution can be lazy.
5. **"Preparation executes static assignment expressions from source."** False. Preparation sets default values; assignment expressions run during initialization.
6. **"Reading any static final never initializes."** False. Only eligible constant variables can be inlined; object/reference fields or non-constant expressions still require field access.
7. **"A class literal triggers initialization."** False. A class literal is not an active use that triggers initialization.
8. **"A subclass's static block runs before its superclass."** False. The superclass is initialized first.
9. **"Initializing a class always initializes all parent interfaces."** False. Special rules apply to superinterfaces declaring default methods; interfaces without default methods are not automatically initialized just because a class implements them.
10. **"Static initializers run again on every static method call."** False. Each class identity is initialized only once.
11. **"All threads execute the static initializer concurrently."** False. The JVM synchronizes initialization; other threads wait.
12. **"ExceptionInInitializerError is the root error."** Not necessarily. Inspect its cause and the first active use.
13. **"NoClassDefFoundError always means a missing class file."** False. It can also appear when the class previously failed initialization.
14. **"Class.forName(false) duration equals total linking time."** False. The runtime can defer resolution and other work.
15. **"A class+load log proves the class was initialized."** False. You need class+init or a corresponding marker.

## 17. Experiment Report Template

~~~text
Experiment:
JDK vendor/version/build:
OS / architecture:
Classpath / module path:
JVM flags:
Process run ID:

Class under test:
Defining loader:

Observed events:
  Load request start/end:
  Initialization start/end:
  Static field/block order:
  Superclass/interface order:
  First active use:

Evidence:
  class+load log:
  class+init log:
  verification/resolution evidence:
  javap output:
  JFR recording:

Result:
  Which operation triggered initialization?
  Which work was deferred?
  Any failure or waiting thread?
  Readiness vs first-use impact:

Limitations:
  Instrumentation overhead:
  Resolution not directly isolated:
  Other environmental noise:
~~~

Specify time units, whether the process was fresh or already running, and whether the class identity had been initialized previously.

## 18. Completion Checklist

- Read all three phases correctly: loading, linking, and initialization.
- Distinguished verification, preparation, and resolution.
- Ran Class.forName with initialize=false and true.
- Verified the defining loader.
- Observed class loading occurring before class initialization.
- Inspected a compile-time constant using javap.
- Triggered initialization via a non-constant static field.
- Observed the execution order of static field initializers and static blocks.
- Tested superclass and interface with default method ordering.
- Tested multiple threads performing concurrent active use of a class.
- Observed ExceptionInInitializerError and subsequent-use errors.
- Read unified class loading/initialization logs.
- Distinguished JVM startup, readiness, and first-use latency milestones.
- Documented measurement limitations and deferred resolution.

## Conclusion

Loading, linking, and initialization are distinct stages in the class lifecycle. Loading finds and defines bytecode; linking consists of verification, preparation, and resolution; initialization executes static field initializers and static blocks in <clinit>. Resolution can be performed lazily, so a class load event should not be treated as proof that all linking has finished.

Experimenting with Class.forName, compile-time constants, javap, and unified logging demonstrates that a class can be loaded early yet initialized only upon active use. Initialization runs once per class identity, follows superclass and required superinterface ordering, and is synchronized across threads by the JVM. When an initializer fails, the first attempt can throw ExceptionInInitializerError and subsequent uses can throw NoClassDefFoundError. Measure readiness and first-use latency separately to catch cases where an application simply shifts initialization cost from startup to the first request.
