# The Path of a Class from Discovery to Method Invocation

## 1. The Big Picture

When a Java program needs to use a class, the JVM must locate the class definition, load it into the runtime, verify and link the required references, and then initialize the class upon first active use. Afterward, when bytecode invokes a method, the JVM resolves the method reference and selects an execution strategy appropriate to the invocation kind.

This is a sequence of related but non-synonymous operations:

- **Loading:** locating bytecode and creating the class definition in the JVM.
- **Linking:** verifying bytecode, preparing class data, and resolving symbolic references.
- **Initialization:** running the class's static initializers.
- **Method invocation:** executing the call instruction, selecting the target method, creating an execution frame, and returning a result or propagating an exception to the caller.

```mermaid
flowchart TD
    A[Program needs a class] --> B[Class Loader locates definition]
    B --> C[Loading: load bytecode and create class]
    C --> D[Linking]
    D --> E[Verification: verify]
    E --> F[Preparation: prepare data]
    F --> G[Resolution: resolve references]
    G --> H[Initialization: run clinit when needed]
    H --> I[Bytecode executes method invocation instruction]
    I --> J[Resolve and select target method]
    J --> K[Create frame and execute]
    K --> L[Return result or throw exception]
```

Not all classes are loaded as soon as the JVM starts. Classes are typically loaded on demand, and some references may only be resolved when the corresponding bytecode instruction actually needs them. Therefore, the time you observe class-loading logs, the time static initializers run, and the time methods are called can be separated.

## 2. Where Does the JVM Find Classes?

Every Java class has a binary name, such as `com.example.payment.PaymentService`. When source code is compiled, references to types and members are usually recorded in the `.class` file's constant pool as symbolic information. When the runtime needs the class, the class-loading mechanism locates the bytecode according to the environment and class loader rules.

Common class lookup sources include:

- **Classpath:** directories of compiled classes and JAR files used by the application.
- **Module path:** locations containing Java modules, either packaged as JARs or exploded directories.
- **Sources provided by custom class loaders:** such as plugins, application servers, frameworks, or environments loading classes from a custom repository.

The JVM does not automatically scan the entire disk for `.class` files. Class loaders are responsible for determining where to obtain class definitions. Misconfigured classpath/module path, missing JARs, or using the wrong class loader can prevent a class from being found even if the file exists elsewhere on the machine.

### 2.1. Class Loaders and the Delegation Mechanism

In Java, `ClassLoader` is the API used to load classes. Commonly referenced built-in class loaders include:

- **Bootstrap Class Loader:** loads Java's core foundational classes.
- **Platform Class Loader:** loads classes belonging to the Java platform.
- **Application Class Loader:** loads application classes from the corresponding classpath or module path.

Applications can create custom class loaders by extending `ClassLoader` or using class-loading mechanisms suited to their architecture. For instance, an application server may use separate loaders to isolate libraries for each application or plugin.

The common model is **parent delegation**: a loader checks whether the class is already loaded, asks its parent loader first, and only searches its own definitions if the parent cannot find it. This ensures foundational classes are loaded uniformly and prevents applications from accidentally replacing core classes. However, some frameworks or containers may apply a child-first strategy or custom rules for certain packages.

```mermaid
flowchart TD
    A[Application Class Loader] --> B{Class already loaded?}
    B -->|Yes| C[Return loaded Class]
    B -->|No| D[Ask Platform Class Loader]
    D --> E{Parent loader found it?}
    E -->|Yes| F[Use parent definition]
    E -->|No| G[Search own sources]
    G --> H{Bytecode found?}
    H -->|Yes| I[Define Class]
    H -->|No| J[ClassNotFoundException]
```

The diagram illustrates the general delegation idea; actual details depend on the loader, modules, and implementation. `ClassLoader.loadClass()` may return an already loaded class or request finding a new definition. Loading and linkage resolution are distinct concepts, although a loader may ask the JVM to resolve a class during processing.

### 2.2. Identity of a Class

A class in the JVM is identified by **its binary name and its defining class loader** (the class loader that defined that class). Consequently, two different class loaders can define two classes with the same name, yet the JVM still treats them as two distinct types.

This is critical in applications with plugins or independently deployed modules. An object created from `com.example.Plugin` defined by loader A cannot be cast to `com.example.Plugin` defined by loader B. The error may surface as `ClassCastException` even though the class names in the message are identical.

When investigating class-loading issues, inspect both the class name and the defining class loader. Merely finding a JAR with the right name is not sufficient to prove the application is using the right class definition.

## 3. Loading: Loading and Defining a Class

During the **loading** phase, the JVM obtains class definition data from a class loader and creates a runtime representation for that class. For ordinary classes, the source data is bytecode in a `.class` file; a custom class loader may also generate bytecode or retrieve it from another source.

A `.class` file contains a magic number, class file version, constant pool, access flags, superclass, interfaces, fields, methods, and attributes. The JVM reads this structure to construct a class definition usable by the runtime.

Loading a class does not mean executing all of the class's static code. For example, requesting a `Class` object via `Class.forName(name, false, loader)` can load the class without requesting its initialization. This is useful when you want to inspect the existence or metadata of a plugin before actually using it.

Example:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();

// Request class loading without running static initializers.
Class<?> type = Class.forName("com.example.Plugin", false, loader);

System.out.println(type.getName());
```

The single-argument `Class.forName(String)` overload requests class initialization by default. The three-argument overload lets you explicitly specify whether to initialize and which class loader to use.

## 4. Linking: Verification, Preparation, and Resolution

After a class is loaded, the JVM performs **linking**. The JVM specification divides linking into three main activities: verification, preparation, and resolution. Some resolution steps may be deferred until a reference actually needs to be used.

### 4.1. Verification – Verifying Bytecode

The JVM checks whether the class file and bytecode are valid according to the specification. Verification ensures bytecode instructions obey constraints on types, stack usage, access permissions, and control-flow structure before execution.

For example, invalid bytecode might attempt to use a value as if it had an incompatible type, manipulate the stack improperly, or violate class file format rules. If an error is detected, the JVM can reject the class and throw an error in the `LinkageError` family, such as `VerifyError`.

Bytecode verification does not replace business logic testing. A class with valid bytecode can still contain calculation bugs, concurrency bugs, or functionally incorrect behavior.

### 4.2. Preparation – Preparing Class Data

The JVM allocates storage for class (`static`) variables and sets default values based on data type. For instance, a `static int count` field receives a default value of `0`, and a reference field receives a default value of `null`.

Initial values written in source code, such as `static int count = 10`, are generally applied during the initialization phase via static initialization code. There is an important exception: `static final` fields with compile-time constant values represented by a `ConstantValue` attribute may be assigned during preparation according to the specification.

Preparation does not execute `static { ... }` bodies and does not construct application objects for ordinary static assignments. It sets up initial data state so the initialization phase can proceed.

### 4.3. Resolution – Resolving Symbolic References

The constant pool of a class file may contain symbolic references to classes, fields, or methods. For example, the bytecode of `orderService.save()` must represent information about the class/interface, method name, and descriptor (describing parameters and return type).

**Resolution** converts symbolic references into direct references usable by the runtime. The JVM inspects the target class or interface, locates the matching member, and enforces access rules. If a member is not found or access permissions are invalid, a linkage error may occur when the reference is resolved.

Resolution may be performed eagerly or lazily. Thus, an application might start successfully and only encounter `NoSuchMethodError` when a rarely executed branch calls for the first time a method that was changed or missing in a runtime dependency.

Resolving a reference does not equate to selecting every implementation of a polymorphic call. For virtual or interface invocations, the JVM must still select the implementation based on the actual runtime class of the receiver object at invocation time.

## 5. Initialization: When Does Static Code Run?

**Initialization** is the phase in which the JVM executes the static initializers of a class or interface. Source code such as `static { ... }` and ordinary static assignments are compiled into a class initialization method specially named `<clinit>` if needed.

A class is typically initialized immediately before its first active use. Operations that commonly trigger initialization include:

- Creating an instance with `new`.
- Invoking a static method of the class (`invokestatic`).
- Reading or writing a non-compile-time-constant static field (`getstatic`, `putstatic`).
- Certain reflection operations or Java APIs that require class initialization.

Conversely, merely referencing a class literal such as `SomeType.class`, or reading a compile-time constant inlined into calling code, does not necessarily trigger initialization of the class. Class loading and class initialization can therefore happen at different times.

Example:

```java
class Settings {
    static {
        System.out.println("Settings initialized");
    }

    static void printMode() {
        System.out.println("mode=production");
    }
}

public class Main {
    public static void main(String[] args) throws Exception {
        System.out.println("before");
        Class.forName("Settings", false, Main.class.getClassLoader());
        System.out.println("after load request");
        Settings.printMode();
    }
}
```

Assuming `Settings` is found by the chosen loader, the illustrative message order is:

```text
before
after load request
Settings initialized
mode=production
```

Calling `Class.forName(..., false, ...)` requests loading the class without initializing it. The call `Settings.printMode()` is a static usage and triggers initialization before the method body runs.

### 5.1. Initialization Order of Superclasses and Subclasses

When initializing a class, the JVM ensures its superclass has been initialized first. For a subclass, the typical order is:

1. Initialize the superclass.
2. Initialize relevant superinterfaces declaring default methods in the specified order.
3. Run the static initializers of the current class.

For interfaces, initialization rules differ from classes; you should not infer that initializing an interface always initializes all of its superinterfaces. When working with interfaces that have default methods and complex module hierarchies, rely on the rules of the Java Language Specification.

The JVM ensures class initialization is synchronized: one thread performs the initialization while other threads must wait until that process completes. If initialization fails, the class can enter an erroneous state; subsequent uses may receive `NoClassDefFoundError`. The first failure is typically reported via `ExceptionInInitializerError` if the original exception is not an `Error`.

## 6. From a Call in Source Code to Bytecode

Before the JVM executes a method call, the Java compiler has already performed part of the work. For example, when source code calls `printer.print("hello")`, the compiler determines which overload fits based on declared types, argument types, and Java's overload resolution rules. Invocation information is written into bytecode alongside symbolic references in the constant pool.

Here is a distinction to keep clear:

- **Overloading:** selecting a method based on parameter signatures at compile time.
- **Overriding:** for virtual/interface instance calls, selecting the implementation at runtime based on the receiver's actual class.

Example:

```java
class Printer {
    void print(Object value) {
        System.out.println("Object");
    }

    void print(String value) {
        System.out.println("String");
    }
}

class FancyPrinter extends Printer {
    @Override
    void print(String value) {
        System.out.println("Fancy String");
    }
}

public class OverloadDemo {
    public static void main(String[] args) {
        Printer printer = new FancyPrinter();
        printer.print("hello");
    }
}
```

The compiler selects the `print(String)` overload because the argument is a `String`. At runtime, the actual receiver is `FancyPrinter`, so the virtual call selects the `FancyPrinter.print(String)` implementation. The output is `Fancy String`.

If you replace the argument with a variable whose declared type is `Object`, the compiler may select the `print(Object)` overload even when the actual object is a `String`. Runtime dispatch only selects the overriding implementation of the signature chosen by the compiler; it does not re-run overload resolution based on runtime argument types.

## 7. Bytecode Instructions Used to Invoke Methods

The JVM has multiple instructions for different kinds of calls. When inspecting `javap -c` output, the following instructions commonly appear:

| Bytecode Instruction | Use Case | Interpretation |
|---|---|---|
| `invokestatic` | Calling a static method | No receiver object; the method is identified via a class/interface reference |
| `invokevirtual` | Calling an instance method via virtual dispatch | Selects implementation based on the receiver's runtime class, following dispatch rules |
| `invokeinterface` | Calling a method through an interface type | The JVM selects the matching implementation from the receiver's runtime class |
| `invokespecial` | Constructors, private calls, or special calls like `super` | Does not perform standard virtual dispatch |
| `invokedynamic` | Call site with dynamic linkage | The JVM uses a bootstrap method to link the call site; common in lambdas and modern string concatenation |

Key points to note:

- Constructors have the special name `<init>` and are called via `invokespecial` after the object is allocated.
- Static methods are **hidden** (method hiding) between superclass and subclass, rather than overridden like virtual instance methods.
- `final` methods cannot be overridden, giving the JVM extra opportunities to optimize calls; bytecode must still obey Java's method invocation semantics.
- `invokedynamic` is not a reflection call. It is a flexible call-site mechanism bootstrapped and linked according to the JVM protocol.

Lambda example:

```java
public class LambdaDemo {
    public static void main(String[] args) {
        Runnable task = () -> System.out.println("run task");
        task.run();
    }
}
```

Modern compilers typically represent lambda creation using `invokedynamic` and an appropriate bootstrap method, commonly involving `LambdaMetafactory`. Exact bytecode details may vary across compiler versions, but observable Java behavior must conform to the language specification.

## 8. Runtime Dispatch: Which Implementation Is Selected?

For virtual or interface calls, the JVM must determine the actual method to run based on the receiver. Example:

```java
interface Payment {
    void pay();
}

class CardPayment implements Payment {
    @Override
    public void pay() {
        System.out.println("pay by card");
    }
}

class WalletPayment implements Payment {
    @Override
    public void pay() {
        System.out.println("pay by wallet");
    }
}

public class DispatchDemo {
    public static void main(String[] args) {
        Payment payment = new WalletPayment();
        payment.pay();
    }
}
```

The variable `payment` has declared type `Payment`, while the runtime object is `WalletPayment`. Bytecode may use `invokeinterface`; the JVM selects `WalletPayment.pay()` as the matching implementation. If the object were `CardPayment`, the corresponding implementation would be called.

```mermaid
flowchart TD
    A[invokeinterface Payment.pay] --> B[Read receiver from operand stack]
    B --> C[Determine runtime class of object]
    C --> D[Find matching implementation]
    D --> E[WalletPayment.pay or CardPayment.pay]
    E --> F[Execute selected method]
```

For `invokestatic`, there is no receiver for polymorphic dispatch. For `invokespecial`, the JVM applies special invocation rules instead of override selection like `invokevirtual`. Therefore, when reading bytecode, inspect both the opcode and the reference type and receiver.

## 9. Creating a Stack Frame and Executing a Method

When a method is invoked, the JVM creates a **stack frame** on the executing thread's JVM stack. A frame holds data serving the call, including:

- **Local variables:** parameters and local variables. For instance methods, the first slot typically holds `this`; subsequent slots hold parameters.
- **Operand stack:** where bytecode pushes, pops, and manipulates intermediate values.
- **Dynamic linking and runtime support data:** supports returning to the caller, exception handling, and related execution mechanisms.

Example of a simple calculation:

```java
class Calculator {
    static int add(int a, int b) {
        int result = a + b;
        return result;
    }
}
```

The method's bytecode may load `a` and `b` onto the operand stack, perform addition, store the result in a local variable, and then return the value to the caller. Exact instruction layout depends on the compiler and class file version.

When a method completes normally, its frame is popped and any return value is passed back to the caller. If a method throws an exception, the JVM searches for a matching exception handler across frames on the call stack; if no handler is found, the exception continues propagating to the caller and frames are unwound one by one.

Each thread has its own JVM stack, so method invocation frames belong to that thread. Class definitions and metadata are shared at the class loader/JVM scope, whereas local variables of each invocation belong to its own frame. This is an important part of understanding which data is shared across threads and which data belongs to a single call.

### 9.1. Interpreter, JIT, and Call Optimizations

Initially, the JVM may execute bytecode using the interpreter. Once it detects that a method or execution path is used frequently, the JIT compiler can compile it into machine code and apply optimizations such as method inlining, redundant check elimination, or profile-based branch optimization.

Consequently, a method call in source code does not necessarily become a separate machine function call. JIT can **inline** the method body into the caller to reduce call overhead. The JVM must still preserve Java semantics; metadata and debug/runtime information enable observability tools to reconstruct appropriate stack traces in many cases.

This also explains why performance measurements must distinguish the warm-up phase from the steady-state phase. Short benchmark results may reflect the interpreter or under-optimized code, whereas sustained load may run through JIT-compiled code.

## 10. Example Observing the Entire Flow

Create the following three classes in the same package `demo`:

```java
// Service.java
package demo;

public interface Service {
    void execute();
}
```

```java
// FileService.java
package demo;

public class FileService implements Service {
    static {
        System.out.println("FileService initialized");
    }

    @Override
    public void execute() {
        System.out.println("execute file service");
    }
}
```

```java
// Main.java
package demo;

public class Main {
    public static void main(String[] args) {
        Service service = new FileService();
        service.execute();
    }
}
```

Compile and run:

```bash
javac -d out src/demo/Service.java src/demo/FileService.java src/demo/Main.java
java -cp out demo.Main
```

Main flow:

1. The launcher finds class `demo.Main` on the classpath and the JVM loads the required class to invoke `main`.
2. When executing `new FileService()`, the JVM needs the definition of `FileService`; the class loader locates the bytecode and loads the class if not already present.
3. The JVM verifies and links the class. References to interface `Service` and members are resolved as needed.
4. Before creating the instance, the JVM initializes `FileService` according to class initialization rules; the superclass and relevant superinterfaces are processed in specification order. The static initializer prints `FileService initialized`.
5. The JVM allocates the object, sets default values, and runs field/instance initializers and the constructor chain.
6. The call `service.execute()` is compiled into an interface call. The actual receiver is `FileService`, so the JVM selects `FileService.execute()`.
7. The JVM creates a frame for the method, executes it, and returns to `main`.

Illustrative output:

```text
FileService initialized
execute file service
```

If `FileService` was already loaded or initialized earlier, some steps do not repeat. A successfully initialized class runs its static initializer only once per class definition in the JVM.

## 11. Observing Class Loading and Bytecode

You can use JDK tools to inspect each part of the flow.

**View bytecode and constant pool:**

```bash
javap -c -v -classpath out demo.Main
```

The `-c` option displays bytecode; `-v` additionally displays the constant pool and metadata. Look for instructions such as `new`, `invokespecial`, `invokeinterface`, `invokevirtual`, or `invokestatic` to connect source code with actual instructions.

**Log class loading and class initialization on JDK 9 and later:**

```bash
java -Xlog:class+load=info,class+init=info -cp out demo.Main
```

Class loading logs show which source a class was loaded from as reported by the JVM; class initialization logs help identify when classes are initialized. Logs can be very verbose in large applications, so filter by class name or adjust log levels when analyzing.

On JDK 8, you can use:

```bash
java -verbose:class -cp out demo.Main
```

Options and log formats differ across JVM versions. You should not use output from one implementation to assert that every JVM has the same format or internal log ordering.

## 12. Common Errors Along the Path of a Class and Method

| Error | Common Timing or Cause | Where to Check |
|---|---|---|
| `ClassNotFoundException` | Application requests loading a class via API, but the loader cannot find the definition | Check binary name, classpath/module path, loader, and plugin source |
| `NoClassDefFoundError` | JVM needs a class that cannot be found or whose prior initialization failed | Check runtime dependencies, the first failure log, and class initialization state |
| `UnsupportedClassVersionError` | Class file was compiled with a newer version than the runtime supports | Check compile JDK, runtime JVM, and the `--release` option |
| `VerifyError` | Invalid bytecode or verification constraint failure | Check bytecode tools, transformed dependencies, and library versions |
| `NoSuchMethodError` | Bytecode references a method absent in the actual runtime dependency | Compare compile-time dependencies with the JAR loaded at runtime |
| `IllegalAccessError` | Member linkage violates access permissions or module boundaries | Check visibility, module exports/opens, and library versions |
| `ExceptionInInitializerError` | Static initializer code throws an exception during class initialization | Read the root cause and check configuration/resources used in the static initializer |
| `ClassCastException` despite identical class names | Two different class loaders defined two classes with the same name | Check the defining class loader and plugin/container boundaries |
| `AbstractMethodError` | Runtime class fails to provide an implementation matching the linked call | Check mismatches between interfaces, classes, and runtime dependencies |

Do not focus only on the final exception. With linkage or initialization errors, the root cause often appears earlier in the logs, during an earlier class load or initialization attempt.

## 13. Checklist When Investigating a Class That Misbehaves

1. Confirm the full class name (package + class name), class file version, and the artifact containing the class.
2. Confirm the process is using the expected JVM, classpath/module path, and class loader.
3. Check class-loading logs to see where the class was loaded from and by which loader.
4. Distinguish whether the class has been loaded, linked, and initialized.
5. If an error occurs during a method call, inspect bytecode with `javap -c -v` and compare signatures against runtime dependencies.
6. Identify the invocation opcode and the actual receiver to understand why that implementation was selected.
7. Read the full stack trace and root cause; check for errors occurring prior to the application failure.

## 14. Knowledge Self-Check

1. How do loading, linking, and initialization differ? Which phase runs `static { ... }`?
2. Why might a class already be loaded yet its static initializer has still not run?
3. What problem does class loader delegation solve? When might an application need a different loader strategy?
4. Why can two classes with the same name defined by two different defining class loaders be type-incompatible?
5. What do verification, preparation, and resolution check or prepare, respectively?
6. Distinguish compile-time overloading from runtime overriding.
7. When does bytecode use `invokevirtual`, `invokeinterface`, `invokestatic`, `invokespecial`, and `invokedynamic`?
8. When a method is invoked, what kinds of data does a stack frame contain?
9. Why might `NoSuchMethodError` appear only when a code branch executes for the first time?
10. What kind of evidence should you look for with `javap` and class-loading/class-initialization logs?

## 15. Takeaways

A class passes through multiple states before its methods execute: a class loader locates and defines the class; the JVM verifies, prepares, and resolves references; initialization runs static code upon first active use; and bytecode emits the appropriate invocation instruction. For virtual or interface calls, the implementation is chosen according to the receiver's runtime class. Understanding each stage helps distinguish missing-class errors, linkage errors, initialization errors, and dispatch errors when troubleshooting Java applications.