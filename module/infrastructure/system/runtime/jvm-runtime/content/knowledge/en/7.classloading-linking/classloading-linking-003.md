# Preparation and Allocating Static Data with Initial Values

When the JVM loads a class, it does not immediately run the static initialization statements in the source code. The class linking process includes a **preparation** step, where the JVM allocates storage for static fields and assigns them default values. Afterward, during the **initialization** step, the JVM executes the class initialization code, typically represented by the special **<clinit>** method.

Distinguishing these two steps helps explain why a static field can exist and hold a value before a static block runs, why some constants are assigned early through class file metadata, and why reading a static field can trigger class initialization. This is foundational for understanding the class lifecycle, investigating initialization errors, analyzing bytecode, and explaining JVM runtime behavior.

## Objectives

After this lesson, you will be able to:

- Place preparation accurately within the class loading, linking, and initialization cycle.
- Explain how the JVM allocates data for static fields and assigns default values.
- Distinguish default values in preparation from assignments performed by static initializers.
- Identify the role of the ConstantValue attribute and the <clinit> method.
- Explain initialization order, compile-time constants, and common errors when accessing static data.
- Use javap to observe traces of preparation and initialization in a class file.

## 1. Where Does Preparation Sit in the Class Lifecycle?

Processing a class can be described across three groups of tasks:

1. **Loading:** finding the binary representation of the class, creating the class structure in the JVM, and creating the required runtime representation.
2. **Linking:** verifying bytecode (verification), preparing class data (preparation), and resolving symbolic references (resolution).
3. **Initialization:** executing the static initializers of the class or interface according to Java rules.

Overview diagram:

~~~text
Loading
   |
   v
Linking
   |
   +--> Verification
   |
   +--> Preparation
   |
   +--> Resolution
   |
   v
Initialization
   |
   v
Class ready for subsequent uses
~~~

These tasks have dependencies, yet they are not necessarily implemented as strictly separate operations executed in a rigid physical sequence in every situation. The JVM specification allows certain references to be resolved lazily (lazy resolution), provided the observable behavior still satisfies specification requirements.

Preparation is part of linking. It prepares static data and the structures needed so the class can be initialized. Preparation **does not execute** the body of static initializers from source code.

## 2. How Does the JVM Allocate Static Data?

Static fields belong to the class or interface that declares them, rather than being duplicated in each instance. When a class is prepared, the JVM creates storage for its static fields and assigns default values according to their data types.

Default values:

| Field Type | Default Value |
|---|---|
| byte, short, int, long | 0 |
| char | character with code 0, written as U+0000 |
| float | 0.0f |
| double | 0.0d |
| boolean | false |
| Reference types | null |

Example:

~~~java
public class RuntimeSettings {
    static int retryCount;
    static boolean enabled;
    static String endpoint;
    static double timeoutSeconds;
}
~~~

Immediately after preparation, static data holds default values:

~~~text
retryCount      = 0
enabled         = false
endpoint        = null
timeoutSeconds  = 0.0
~~~

These values are established before the class's static initialization code runs. This ensures static fields have a well-defined state when the JVM enters initialization.

### 2.1. Static Data Differs from Instance Data

For instance fields, storage belongs to each allocated object. Each time a new instance is created, instance fields are initialized to default values before the constructor executes.

For static fields, storage is tied to the declaring class. Whether the program creates one instance or a million instances, a static field remains a single shared data area for that class.

~~~java
class Counter {
    static int total;
    int local;
}

Counter first = new Counter();
Counter second = new Counter();
~~~

Here, `first.local` and `second.local` are two separate instance fields. `Counter.total` is a single static field shared at the class level.

If a subclass inherits a static field, that field still belongs to the superclass that declared it. Accessing it using the subclass name does not create a new copy of the static field in the subclass.

### 2.2. Where Does the Storage Reside?

The JVM specification describes the **method area** as a logical memory area containing per-class structures, the runtime constant pool, field data, and method code. The specification does not mandate every JVM to use a specific physical structure or allocation algorithm.

In modern HotSpot, class metadata (such as Klass structures and method info) is stored in Metaspace, which uses native memory. The values of static fields are attached to the class mirror, meaning the corresponding `java.lang.Class` object on the heap. This is a HotSpot implementation detail; you should not turn this physical placement into a universal rule for every JVM.

The key point to remember is that the logical lifecycle of static fields is tied to the class defined by a class loader. When the class is unloaded, its metadata and associated data can be reclaimed by JVM mechanisms. As long as the defining class loader remains reachable, the classes it defined generally cannot be unloaded; references held in static fields can also keep related objects alive longer than expected.

## 3. Default Values and Initialized Values Are Not the Same

Consider the following class:

~~~java
public class ServiceConfig {
    static int port = 8080;
    static String environment = System.getProperty("app.env");

    static {
        port = port + 1;
    }
}
~~~

During preparation, the JVM prepares the static fields with default values:

~~~text
port        = 0
environment = null
~~~

Then, when the class undergoes initialization, the code in static initializers executes in declaration order:

1. Assign `port` to `8080`.
2. Read the system property `app.env` and assign it to `environment`.
3. Run the static block, incrementing `port` by `1`.

After initialization completes successfully:

~~~text
port        = 8081
environment = value of System.getProperty("app.env")
~~~

If the property does not exist, `environment` receives `null`. Default values during preparation are only the initial state of the storage; they do not replace assignments performed by initialization code.

### 3.1. Declaration Order Matters

Static field initialization expressions and static blocks in a class execute in textual order when combined into the class initialization process.

~~~java
class Sequence {
    static int first = mark("first");

    static {
        mark("static block A");
    }

    static int second = mark("second");

    static {
        mark("static block B");
    }

    static int mark(String label) {
        System.out.println(label);
        return 1;
    }
}
~~~

When `Sequence` is initialized, the print order is:

~~~text
first
static block A
second
static block B
~~~

The static fields were already prepared earlier. The textual order here applies to the initialization operations executed during initialization.

### 3.2. Observing Default Values During an Initialization Cycle

A field can be read before an assignment placed lower down in the initialization code is executed:

~~~java
class ForwardReference {
    static int first = second + 1;
    static int second = 10;
}
~~~

The declaration above is illegal in Java because the simple name of a static variable is referenced before its declaration in a context prohibited by forward reference rules. You can observe the default state through a method call:

~~~java
class InitializationOrder {
    static int first = readSecond();
    static int second = 10;

    static int readSecond() {
        return second;
    }
}
~~~

When `first` is initialized, `second` has already been prepared with value `0`, while its assignment to `10` has not run yet. Therefore, `readSecond` returns `0` and `first` receives `0`. Afterward, `second` is assigned `10`.

This example shows why reading static fields during initialization requires paying attention to execution order, even though all fields already have storage and default values.

## 4. ConstantValue and Compile-Time Constants

A `static final` field can have its value written directly into the class file by the compiler using the **ConstantValue** attribute. This applies to a constant variable as defined by Java: a `final` variable of primitive type or `String` initialized with a constant expression.

Example:

~~~java
public class Protocol {
    public static final int VERSION = 3;
    public static final String NAME = "JVM";
    public static final Integer LIMIT = 100;
}
~~~

`VERSION` and `NAME` are constant variables because their types are primitive/`String` and their initialization expressions are compile-time constants. `LIMIT` is an `Integer`, which is not a constant variable under Java's definition.

In the class file:

- `VERSION` and `NAME` can have a `ConstantValue` attribute.
- `LIMIT` requires normal initialization in `<clinit>` code, because the boxing expression produces a reference value.

According to JVM rules, the value of a field with `ConstantValue` is assigned during preparation. Other static fields start with default values and receive values from initialization code when the class is initialized.

### 4.1. Why Does Reading a Constant Variable Not Trigger Initialization?

The JLS specifies that using a constant variable does not cause initialization of the class that declares it. The compiler can substitute references to the constant with literal values directly in the caller's class file.

~~~java
class Constants {
    static {
        System.out.println("Constants initialized");
    }

    static final int PORT = 8080;
    static final Integer BOXED_PORT = 8080;
}

public class Client {
    public static void main(String[] args) {
        System.out.println(Constants.PORT);
    }
}
~~~

Reading `Constants.PORT` does not necessarily trigger `Constants`'s static block because `PORT` is a constant variable. The compiler can embed the number `8080` directly into `Client`'s bytecode.

Conversely, reading `Constants.BOXED_PORT` accesses a static field that is not a constant variable. This triggers initialization of `Constants` if the class has not been initialized yet.

### 4.2. Inlined Constants Can Cause Surprises During Library Upgrades

Suppose a library publishes:

~~~java
public class ApiVersion {
    public static final int CURRENT = 1;
}
~~~

An application compiles against this library. The compiler may inline the value `1` into the application's bytecode. Later, the library changes `CURRENT` to `2`, but if only the library JAR is replaced without recompiling the application, the already-compiled client code may continue using `1`.

Therefore, do not treat every `public static final` field as a value that can change independently of clients. If a value needs to be updated at runtime across library releases, consider using a non-constant-variable field or an accessor method.

## 5. Initialization and the <clinit> Method

The compiler generates a class initialization method with the special name `<clinit>` when a class needs to execute static initialization expressions or static blocks. This is not a constructor, and Java code cannot call this method directly.

Example:

~~~java
class CacheSettings {
    static int capacity = 128;
    static String label;

    static {
        label = "primary";
        capacity *= 2;
    }
}
~~~

The compiler can translate the assignments into bytecode inside `<clinit>` in order. An illustrative disassembly snippet might look like this:

~~~text
sipush 128
putstatic CacheSettings.capacity
ldc "primary"
putstatic CacheSettings.label
getstatic CacheSettings.capacity
iconst_2
imul
putstatic CacheSettings.capacity
return
~~~

This is an illustrative description omitting constant-pool indices. `javac` typically uses `sipush` for `128` and `iconst_2` for `2`; other compilers or versions may choose equivalent constant instructions. What to observe is that regular assignments execute inside `<clinit>`, whereas fields with `ConstantValue` can be handled directly from metadata.

### 5.1. Not Every Class Needs <clinit>

If a class has no static initialization expressions or static blocks to execute, the compiler may omit generating `<clinit>`. Allocating static data and assigning default values still belong to preparation.

This is why you should not use the existence of `<clinit>` as the sole condition to determine whether a class has static fields.

### 5.2. Constructors and <clinit> Have Different Lifecycles

`<clinit>` runs once for a class during initialization. A constructor `<init>` runs when creating an instance and can run many times.

~~~text
Class initialization:
    preparation
        |
        v
    execute <clinit> once

Object creation:
    allocate instance
        |
        v
    assign default values to instance fields
        |
        v
    execute instance initializers and constructor
~~~

A class can be initialized even when no instance has been created, for example when the program calls a static method or accesses a non-constant-variable static field.

## 6. When Does the JVM Initialize a Class?

Loading or preparation does not mean a class has undergone initialization. Under Java rules, initialization is typically triggered by active actions such as:

- Creating a new instance of the class with `new`.
- Calling a static method declared by the class.
- Assigning or reading a static field declared by the class, if that field is not a constant variable.
- Certain reflection operations that require class initialization.
- When a subclass is initialized, its superclass must be initialized first.

Operations that use a type only in certain ways do not necessarily trigger initialization. For example, obtaining a class literal such as `SomeType.class` is not by itself an active action that initializes `SomeType`.

### 6.1. Initializing the Superclass Before the Subclass

Before a class is initialized, its superclass must be initialized first. This ensures the superclass's static state is ready before the subclass runs its own initializers.

~~~java
class ParentConfig {
    static {
        System.out.println("Parent");
    }
}

class ChildConfig extends ParentConfig {
    static {
        System.out.println("Child");
    }
}

public class Main {
    public static void main(String[] args) {
        new ChildConfig();
    }
}
~~~

Output:

~~~text
Parent
Child
~~~

For interfaces, the rules are more complex: initializing a class does not mean every interface it implements is initialized immediately. Interfaces that declare default methods play a special role in initialization order under the JLS. When investigating initialization order involving interfaces, examine the exact inheritance hierarchy and default methods rather than mechanically applying class rules.

### 6.2. Thread-Safe Initialization

The JVM synchronizes the initialization process of a class. If multiple threads concurrently trigger initialization of a class, only one thread executes the initialization code; the remaining threads wait until the process completes or fails.

Once initialization completes successfully, other threads observe the established static state according to memory model rules. This forms the basis of the initialization-on-demand holder idiom:

~~~java
public class ServiceRegistry {
    private ServiceRegistry() { }

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
~~~

`Holder` is only initialized when `instance()` accesses `Holder.INSTANCE` for the first time. The class initialization mechanism enables creating a thread-safe singleton without writing double-checked locking manually.

### 6.3. What Happens If <clinit> Fails?

If static initialization code throws an exception, the class cannot complete initialization successfully. If the initial error is not an `Error`, the JVM typically wraps it in an `ExceptionInInitializerError`. The class is marked erroneous; subsequent active uses may fail with `NoClassDefFoundError` because the JVM does not re-initialize that class as if no error had occurred.

Example:

~~~java
class BrokenConfig {
    static final int PORT = Integer.parseInt("not-a-number");
}
~~~

When `BrokenConfig` is initialized, parsing throws `NumberFormatException`. The first access typically receives `ExceptionInInitializerError`; subsequent accesses may receive `NoClassDefFoundError` indicating that initialization failed.

When investigating this error, trace the root exception in the cause chain and identify the first operation that triggered initialization. An error appearing at a static field read may originate from a static initializer that ran earlier.

## 7. Observing Preparation and Initialization with javap

The JDK provides `javap` to inspect class file structure and bytecode. You can use a small example to compare `ConstantValue` with assignments in `<clinit>`.

### 7.1. Creating a Test Class

~~~java
public class InitExample {
    static int port = 8080;
    static final int VERSION = 3;
    static final String NAME = "runtime";
    static final Integer LIMIT = 100;

    static {
        port++;
    }
}
~~~

Compile:

~~~bash
javac -g -d out InitExample.java
~~~

### 7.2. Viewing ConstantValue and Class Initializer

~~~bash
javap -classpath out -p -v InitExample
~~~

In the output, look for these sections:

- Fields `VERSION` and `NAME` can show a `ConstantValue` attribute with values `3` and `runtime`.
- Field `LIMIT` is not a constant variable, so it has no corresponding `ConstantValue`.
- The `<clinit>` method contains bytecode assigning `port`, boxing the value `100` for `LIMIT`, and incrementing `port`.

For a more concise disassembly output:

~~~bash
javap -classpath out -p -c InitExample
~~~

The `-c` option displays the bytecode of `<clinit>`. It helps identify which assignments are executed during initialization.

### 7.3. Relating Back to Runtime

`javap` output allows correlating three layers of information:

| Information | Source | Role |
|---|---|---|
| Field default value | JVM rule during preparation | Initial state before static code runs |
| ConstantValue | Attribute in class file | Value of a constant variable assigned during preparation |
| Instructions in <clinit> | Bytecode of class initializer | Executes static assignments and static blocks during initialization |

`javap` shows what the class file recorded; it does not by itself prove that a class was initialized in a specific process. To know whether and when initialization occurs in an application, you need to combine logs, a debugger, breakpoints, or runtime observability tools.

## 8. Commonly Confused Scenarios

### 8.1. Do Static Fields Already Have Values Before Static Blocks?

Yes. All static fields are prepared with default values before initialization begins. Constant variables may already have received their compile-time values through `ConstantValue` during preparation.

### 8.2. Does Calling a Static Method Create an Instance?

No. Calling a static method can trigger initialization of the class declaring the method, but it does not automatically create an instance. Static data belongs to the class, not to a specific object.

### 8.3. Does Accessing a Static Field via an Object Variable Mean the Field Belongs to That Object?

No. Java permits syntax that accesses static members through a reference expression, yet the field still belongs to the declaring class. Writing it via the class name is usually clearer and avoids misunderstanding.

### 8.4. Is Every Final Field a Compile-Time Constant?

No. A field must have a primitive or `String` type and be initialized with a constant expression to be a constant variable under Java's definition. A `final` field of type `Integer`, `Object`, or a value computed by a method call is not a constant variable.

### 8.5. Are All Interfaces Initialized Along with Implementing Classes?

No. Interface initialization has its own rules. Do not deduce that all interfaces are initialized simply because a class implementing them is initialized.

## 9. Investigation Workflow for Static Initialization Errors

When an application encounters unexpected static values or `ExceptionInInitializerError`, follow this sequence:

1. Identify the class declaring the static field and the class loader defining that class.
2. Classify the field: primitive, reference, constant variable, or non-compile-time-constant final field.
3. Use `javap -p -v` to inspect `ConstantValue`, `Signature`, and related attributes.
4. Use `javap -p -c` to read the instructions in `<clinit>` and determine assignment order.
5. Find the first active action that triggered initialization, such as `new`, static method invocation, or static field access.
6. If an error occurred, read the cause chain of `ExceptionInInitializerError` and check subsequent uses after the class was marked erroneous.
7. If multiple threads are involved, identify which thread executed initialization and which threads were waiting.
8. Check class loader unloading if you suspect static data is retaining resources or objects longer than expected.

Do not diagnose the error merely by inspecting the final value of the field. Distinguish default values, `ConstantValue`, and assignments inside `<clinit>` to pinpoint the exact moment the state changed.

## 10. Common Misconceptions

1. **"Preparation runs static blocks."** Incorrect. Preparation allocates static data and assigns default values; static initializers run during initialization.
2. **"Static fields start with the values written in source code immediately upon loading."** Inaccurate. The class must pass through preparation and initialization; constant variables have a separate `ConstantValue` mechanism.
3. **"ConstantValue and <clinit> are the same thing."** Incorrect. `ConstantValue` is a class-file attribute used for constant variables; `<clinit>` contains initialization operations to be executed.
4. **"Every static final field is a compile-time constant."** Incorrect. Both the type and the initialization expression must satisfy the definition of a constant variable.
5. **"Reading any static field initializes the class."** Incorrect. Reading a constant variable does not trigger initialization of its declaring class.
6. **"Each instance has its own copy of a static field."** Incorrect. Static fields belong to the declaring class and are shared at the class level.
7. **"HotSpot must store all static data in Metaspace."** Incorrect. Class metadata resides in Metaspace, while static field values in modern HotSpot are attached to the class mirror on the heap; this is an implementation detail, not a general physical requirement of the specification.
8. **"If <clinit> fails, the JVM will retry running it on the next access."** Incorrect. The class is marked erroneous; subsequent uses may fail with `NoClassDefFoundError`.

## Conclusion

Preparation is the step in linking where the JVM allocates storage for static fields and sets default values. Constant variables can receive values via `ConstantValue` in the class file. Regular static assignments and static blocks execute during initialization, typically inside the `<clinit>` method.

When analyzing the class lifecycle, separate loading, linking, and initialization; also distinguish static data from instance data, default values from initialized values, and `ConstantValue` from `<clinit>` bytecode. `javap` helps inspect class file structure, while logs and runtime tools help determine when a class is actually initialized. This forms the basis for investigating initialization errors, static ordering, and class loader lifecycle issues in the JVM.
