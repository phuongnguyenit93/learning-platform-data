# Eager Linking, Lazy Linking, and When Errors Surface

A Java class can be loaded successfully while still containing references to a class, field, or method that the JVM has not resolved yet. When the program actually needs to use that reference, the JVM must determine which component it points to, check access permissions, and verify compatibility. If that cannot be completed, a linkage error appears.

A key point when investigating runtime errors is that **the moment the JVM performs linking work and the moment an error is thrown do not necessarily coincide**. A JVM implementation may resolve references eagerly or defer them until needed. The JVM specification permits both approaches, while requiring that a resolution error be surfaced at the point where the program directly or indirectly uses the invalid reference.

This lesson belongs to the **Class Loading and Linking** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder data to explain errors and optimize the runtime.

After this lesson, you will be able to:

- Distinguish loading, linking, and initialization in the class lifecycle.
- Explain verification, preparation, and resolution within the linking phase.
- Distinguish eager resolution from lazy resolution.
- Explain why an application can start up successfully yet only fail when a specific code branch executes.
- Recognize errors such as VerifyError, NoSuchMethodError, NoSuchFieldError, IllegalAccessError, and BootstrapMethodError.
- Distinguish linking errors from class initialization errors such as ExceptionInInitializerError.
- Use class loading logs, javap, and runtime tools to isolate when an error occurs.

## 1. Loading, Linking, and Initialization Are Three Different Things

In the JVM, bringing a class to a usable state is typically described in three phases:

1. **Loading:** locating bytecode, creating the class/interface representation in the JVM, and creating the corresponding Class object.
2. **Linking:** checking the class file, preparing class data, and resolving symbolic references.
3. **Initialization:** executing class initializers, consisting of static assignments and static blocks gathered by the compiler into the `<clinit>` method.

~~~text
.class file / bytecode source
          |
          v
       Loading
          |
          v
       Linking
       /   |   \
      /    |    \
 Verification  Preparation  Resolution
      \    |    /
       \   |   /
          |
          v
    Initialization
          |
          v
   Class ready for
   runtime operations
~~~

The diagram illustrates the logical components of linking. In practice, the JVM may interleave loading dependencies and resolving references during execution. Resolution can occur early or be deferred; therefore, you should not interpret the diagram as a mandatory physical sequence happening once in a simple linear order.

### Loading Does Not Mean Resolving All References

A class file can contain many symbolic references in its runtime constant pool, for example:

- Class/interface names.
- Field names and field descriptors.
- Method names and method descriptors.
- Method handles, method types, dynamic constants, or `invokedynamic` call sites.

When loading a class, the JVM creates runtime structures to represent the class and its constant pool. Having a symbolic reference in the constant pool does not mean the JVM has already resolved all those references to concrete runtime entities.

Some dependencies must be located early so the JVM can create or verify the class, such as the superclass or interfaces declared in the class header. Other dependencies are only needed when a specific instruction is executed.

### Linking Is Not Initialization

Linking handles the validity and meaning of the class file. Initialization executes static initialization code.

~~~java
class Settings {
    static {
        System.out.println("Settings initialized");
    }

    static int timeout = 500;
}
~~~

The JVM can load, verify, and prepare `Settings` before running the static block. The printed message only appears when the class is initialized under active-use rules. The fact that a class has been loaded or linked does not mean `<clinit>` has executed.

## 2. Three Parts of Linking

According to the JVM model, linking consists of verification, preparation, and resolution.

### 2.1. Verification: Checking Valid Bytecode

Verification checks that the class file and bytecode satisfy JVM constraints. For example:

- The class file structure and attributes must be valid.
- Instructions must use the correct operand types.
- Local variables and the operand stack must maintain compatible type states.
- Method calls and return values must match descriptors.
- Control flow and stack map frames must be consistent.
- Rules for using uninitialized objects must be obeyed.

If bytecode violates verification conditions, the JVM may throw **VerifyError**. This error differs from **NoSuchMethodError**: one indicates invalid bytecode, while the other indicates a symbolic reference to a method cannot be resolved against the runtime structure.

### 2.2. Preparation: Allocating Class Data and Assigning Default Values

Preparation creates the static data structures required for the class and assigns default values to static fields.

~~~java
class Limits {
    static int maxUsers = 100;
    static Object cache = new Object();
}
~~~

During preparation, static fields are allocated and receive default values by type:

- `maxUsers` receives `0`.
- `cache` receives `null`.

The assignments `100` and `new Object()` belong to initialization, not preparation. Therefore, distinguish default values from preparation from final values after `<clinit>` runs.

There is an important exception to keep in mind: a static field with a `ConstantValue` attribute (typically a primitive or `String` constant variable represented appropriately by the compiler) can be assigned its constant value during preparation per JVM rules. Do not assume every static field waits for `<clinit>` to receive any value.

### 2.3. Resolution: Turning Symbolic References into Runtime References

Class files typically store names and descriptors rather than runtime addresses of classes, fields, or methods. Resolution determines which component in the class loader environment a symbolic reference points to and checks related conditions.

Source example:

~~~java
User user = repository.findById(id);
~~~

Bytecode may contain references to class `Repository`, method `findById`, and class `User`. The JVM needs to resolve the relevant symbolic references to perform the invocation and check types.

Resolution may include:

- Locating the class or interface named in the reference.
- Locating the field by name and descriptor within the class/interface hierarchy per JVM rules.
- Locating the method by name and descriptor, considering class/interface kind and corresponding lookup rules.
- Checking access permissions.
- Checking compatibility between the compiled reference and the class structure present at runtime.

If a class was compiled against one API but encounters a binary-incompatible API version at runtime, resolution can fail.

## 3. Eager Resolution and Lazy Resolution

### Eager Resolution: Resolving Early

Eager resolution is when the JVM performs resolution before the program actually reaches the instruction that needs that symbolic reference.

For example, the JVM might resolve certain references while linking the class, or during a preparation step prior to executing the method containing the reference.

Potential benefits:

- Early detection of some linking issues.
- Less work needed the first time a reference is used.
- Allows the implementation to organize and optimize runtime metadata conveniently.

However, resolving early does not mean all errors are allowed to be thrown the moment a class is loaded. The JVM specification sets rules on when resolution errors become observable; the next section explains this in detail.

### Lazy Resolution: Resolving Only When Needed

Lazy resolution defers resolving a symbolic reference until the program executes an operation that requires that reference.

For example, a class has three methods:

~~~java
class ReportService {
    void start() {
        System.out.println("Service started");
    }

    void exportPdf() {
        PdfEngine engine = new PdfEngine();
        engine.export();
    }

    void exportCsv() {
        CsvEngine engine = new CsvEngine();
        engine.export();
    }
}
~~~

If the application only calls `start()`, references needed exclusively on the `exportPdf()` or `exportCsv()` paths may not need to be resolved under a lazy strategy. A missing optional dependency may only surface when a user selects the corresponding feature.

Lazy resolution lets an application process only the dependencies needed for actual execution paths. However, it also makes errors depend on which code branch runs and when a user reaches that branch.

The ability to defer also depends on whether the verifier needs type information about that dependency to verify the class. A class mentioned in bytecode, descriptors, or stack maps may need to be loaded earlier to validate correctness. Thus, the export branch example only illustrates the idea of lazy resolution; you cannot conclude that every class mentioned in an uncalled method is guaranteed not to have been loaded or checked yet.

### The JVM Can Combine Both Approaches

Eager and lazy are two strategies at opposite ends of an implementation spectrum. A JVM implementation may resolve some references early and others when needed. Do not assume every class or every constant pool entry is resolved at the same time.

| Aspect | Eager Resolution | Lazy Resolution |
|---|---|---|
| When resolution work runs | Early, before the instruction needing the reference executes | When the reference is used |
| Work on first use | Potentially less if already resolved | May need additional lookup/linking |
| Error observability | JVM may detect issues early; throwing time still obeys JVM rules | Errors usually tied to the first path requiring the reference |
| Code-branch dependence | May resolve references in unexecuted branches | References in unexecuted branches may not be resolved yet |
| Goal | Prepare ahead and reduce first-use work | Defer unnecessary work |

There is no portable flag in Java to require every JVM to resolve all symbolic references using one specific strategy. This is an implementation detail within the semantic boundaries of the JVM specification.

## 4. Key Rule: Resolution Errors Are Thrown When the Program Uses the Reference

The JVM specification permits an implementation to resolve a symbolic reference early or late. However, if an error is detected during resolution, the error must be thrown at a point in the program that directly or indirectly uses the unresolvable symbolic reference.

This creates an important distinction to remember:

- The JVM may **detect** the issue earlier.
- Yet the **observable throwing time** must be tied to the program's use of that reference per specification rules.

Therefore, a class can be loaded and a method can exist in bytecode without immediately failing the application. If that method is not called, a symbolic reference inside the method might not yet produce an observable error. When execution reaches the instruction needing the reference, the error surfaces.

### Example: Method Only Fails When Called

Suppose library version 1 has:

~~~java
public class Greeter {
    public void greet() {
        System.out.println("Hello");
    }
}
~~~

Client is compiled against version 1:

~~~java
public class Client {
    public static void call() {
        new Greeter().greet();
    }
}
~~~

Later, runtime replaces the library with version 2, in which `greet()` has been removed:

~~~java
public class Greeter {
    public void welcome() {
        System.out.println("Welcome");
    }
}
~~~

Application:

~~~java
public class Main {
    public static void main(String[] args) {
        System.out.println("Application started");
        Client.call();
    }
}
~~~

`Client.class` still contains the symbolic reference to `Greeter.greet()`. When run with version 2, the JVM may load `Main`, `Client`, and `Greeter`; however, when executing the call to the removed method, resolution cannot find a matching method and **NoSuchMethodError** is thrown.

If `Main` does not call `Client.call()`, the error in the `Greeter.greet()` reference may not surface on that execution path.

### Setting Up the Two-Library-Version Example

You can organize the compiled files into directories:

~~~text
demo/
+-- src-v1/
|   +-- Greeter.java
+-- src-v2/
|   +-- Greeter.java
+-- client-src/
|   +-- Client.java
|   +-- Main.java
+-- out-v1/
+-- app-classes/
+-- out-v2/
~~~

Compile library v1:

~~~bash
javac -d out-v1 src-v1/Greeter.java
~~~

Compile client against v1 API:

~~~bash
javac -cp out-v1 -d app-classes client-src/Client.java client-src/Main.java
~~~

Compile library v2:

~~~bash
javac -d out-v2 src-v2/Greeter.java
~~~

Run with library v2 placed before client classes on the classpath:

~~~bash
java -cp "out-v2:app-classes" Main
~~~

On Windows, the classpath separator is a semicolon:

~~~bat
java -cp "out-v2;app-classes" Main
~~~

The expected output is the line `Application started`, followed by `NoSuchMethodError` when `Client.call()` executes the `greet()` invocation. This demonstrates a binary compatibility error surfacing at the point where the method reference is used.

## 5. Not Every Dependency Can Wait Until a Method Call

Some dependencies are foundational to a class's structure. The JVM needs them early to create or verify the class.

Example:

~~~java
public class OrderService extends MissingBaseService {
}
~~~

If `MissingBaseService` is absent in the runtime environment, the JVM cannot create class `OrderService` as declared. The error can appear as soon as the program needs to load `OrderService`, even if none of its methods have been called.

Similarly, an interface declared by a class must be resolved to complete the class structure. Types appearing in method descriptors or bytecode may also need to be loaded during verification or compatibility checks.

Therefore, do not mechanically apply the rule "every missing dependency only errors when a method is called." Identify the kind of symbolic reference and the first operation that requires it.

| Dependency or Operation | When the Error May Surface |
|---|---|
| Missing superclass | When the JVM needs to load/link the subclass |
| Interface declared by a class is missing | When the JVM needs to determine the class structure |
| Method reference to a removed method | When the program needs to use that reference |
| Field reference to a removed field | When an instruction needs to read or write the field |
| Class used in an optional branch | Possibly only when that branch executes, if the class is not required earlier |
| Bytecode with invalid types or structure | During verification, potentially before the method is called |

Exact timing also depends on how the class is loaded, what information the verifier needs, and how the implementation conducts resolution. Use stack traces and runtime logs to identify the first operation that exposes the error.

## 6. Common Errors and Where They Arise

Many errors related to class loading/linking are `LinkageError` or subclasses of it. However, not every class-related exception is a resolution error.

| Error | Typical Meaning | Related Phase or Operation |
|---|---|---|
| ClassFormatError | Class file has an invalid format | Reading and checking class file structure |
| UnsupportedClassVersionError | Runtime does not support the class file version | When the JVM reads the class file |
| VerifyError | Bytecode failed verification | Verification |
| NoClassDefFoundError | JVM needs a class definition but cannot provide it | Loading/linking or certain uses after class initialization failed |
| NoSuchMethodError | Referenced method does not exist in runtime structure | Method resolution / first use of method reference |
| NoSuchFieldError | Referenced field does not exist in runtime structure | Field resolution / first use of field reference |
| IllegalAccessError | Compiled code no longer has runtime access to member | Resolution and access checking |
| IncompatibleClassChangeError | Runtime structure is incompatible with bytecode reference kind | Resolution / use of reference |
| BootstrapMethodError | Bootstrap method or linking of dynamic call site/constant failed | Resolution of dynamic constant or invokedynamic |

### ClassNotFoundException vs. NoClassDefFoundError

`ClassNotFoundException` is a checked exception commonly seen when an application actively requests loading a class via `Class.forName()` or `ClassLoader.loadClass()` and the class loader cannot find the requested class.

`NoClassDefFoundError` is a `LinkageError` thrown by the JVM when it needs a class definition and cannot proceed because the class is unavailable. It commonly appears when running a compiled application whose runtime lacks a dependency. It can also appear on a later use after class initialization has already failed.

### NoSuchMethodError and NoSuchFieldError Often Signal Binary Incompatibility

Suppose a client compiles against a library containing:

~~~java
public int calculate(int value) {
    return value * 2;
}
~~~

But runtime substitutes a version that removed the method or changed its descriptor. Client bytecode still references the old method. When the JVM needs to resolve the reference, no method matches the name and descriptor, so `NoSuchMethodError` can occur.

Similarly, removing a field or changing a field descriptor can trigger `NoSuchFieldError`.

Some source-compatible changes are not binary-compatible and can cause errors. Thus, unchanged application source code does not guarantee old bytecode will run against a new library.

### IllegalAccessError and IncompatibleClassChangeError

These errors can occur when an API changes member visibility or structure:

- A formerly public method or field has its access reduced.
- A member changes from instance to static or vice versa.
- A class is expected to be an interface, yet runtime supplies another structure, or vice versa.
- Inheritance hierarchy or method declarations change in a way incompatible with client bytecode.

These are signs that you need to compare the compile-time API and class files with the actual runtime class files.

## 7. Distinguishing Resolution Failures from Initialization Failures

A common mistake is treating every error that appears when a class is first used as a linking error. In reality, the JVM can finish linking and then fail while running static initialization code.

~~~java
class DatabaseConfig {
    static final String URL = loadUrl();

    static String loadUrl() {
        throw new IllegalStateException("Missing database URL");
    }
}
~~~

When the class is initialized for the first time, `<clinit>` runs and throws an exception. If the exception is not an `Error`, the JVM typically wraps it in **ExceptionInInitializerError**.

After initialization fails, the class is marked as being in an erroneous state. Subsequent active uses can receive **NoClassDefFoundError** because the class could not be initialized successfully.

Conceptual path:

~~~text
Class is loaded and linked
          |
          v
Active use requests initialization
          |
          v
Run <clinit>
          |
          v
Initializer throws exception
          |
          v
ExceptionInInitializerError
          |
          v
Class enters erroneous state
          |
          v
Subsequent active use
          |
          v
NoClassDefFoundError
~~~

Distinguish three scenarios:

| Scenario | Example Error | Investigation Direction |
|---|---|---|
| Class dependency not found | NoClassDefFoundError or ClassNotFoundException depending on loading method | Classpath/module path, class loader, runtime artifact |
| Cannot resolve method/field | NoSuchMethodError, NoSuchFieldError | Compare compile-time and runtime APIs |
| Static initialization code failed | ExceptionInInitializerError, then possibly NoClassDefFoundError | Read root cause inside `<clinit>`, configuration, and initializer dependencies |

## 8. Dynamic Linking with invokedynamic and Dynamic Constants

Beyond traditional class, field, and method references, modern class files have dynamic linking mechanisms.

### invokedynamic

`invokedynamic` allows bytecode to invoke a call site linked via a bootstrap method. The bootstrap method returns a `CallSite`, which determines the invocation behavior for that instruction.

This mechanism is used in several language and runtime features, such as lambda expressions or string concatenation in certain compiler/JDK versions.

If the bootstrap method fails while linking the call site, the JVM may throw `BootstrapMethodError`. Once the call site is linked successfully, subsequent executions use the linked call site per JVM rules.

### CONSTANT_Dynamic

A dynamic constant allows a constant pool entry to be computed and linked via a bootstrap method when needed. If the bootstrap method cannot supply a valid value, resolution can fail and produce `BootstrapMethodError`.

### Why Pay Attention to This?

A stack trace containing `BootstrapMethodError` does not necessarily mean the class file is corrupted. Check:

- Which bootstrap method is specified in the `BootstrapMethods` attribute.
- Associated method handles and descriptors.
- The root cause (`cause`) of the `BootstrapMethodError`.
- Library, compiler, and runtime versions.
- Dependencies required by the bootstrap method at runtime.

## 9. Class Loaders and Resolution Scope

Resolution takes place within the context of a class loader. The JVM does not look only at the class name; the identity of a runtime class is also tied to its defining class loader.

Two classes with the same binary name but defined by two different class loaders can be two distinct types in the JVM.

~~~text
Loader A
   |
   +-- com.example.Plugin
   |
Loader B
   |
   +-- com.example.Plugin
~~~

The two `com.example.Plugin` classes in the diagram do not necessarily share the same identity. This matters in plugin applications, application servers, module frameworks, or environments with multiple class loaders.

Typical symptoms:

- `ClassCastException` even though the message shows both types have the same name.
- `NoClassDefFoundError` because a class loader cannot see a dependency visible to another loader.
- `LinkageError` because the same type was loaded inconsistently or violated loader constraints.
- Different class versions loaded by two loaders resulting in differing behavior.

When investigating, you need to know which class was defined by which loader, each loader's classpath/module path, and how parent delegation is applied.

You can print class loaders from Java:

~~~java
System.out.println(MyService.class.getClassLoader());
System.out.println(Thread.currentThread().getContextClassLoader());
~~~

`Class.getClassLoader()` reports the class's defining loader. The thread context class loader is a separate mechanism commonly used by frameworks to look up classes in a thread's context; it is not necessarily the same as the defining loader.

## 10. Observing Class Loading, Linking, and Initialization

### Enabling Class Loading and Initialization Logs

On HotSpot JDK 9 and later, unified logging can help track loaded and initialized classes:

~~~bash
java -Xlog:class+load=info,class+init=info -jar application.jar
~~~

You can check available logging tags and levels on the JDK with:

~~~bash
java -Xlog:help
~~~

If HotSpot provides an appropriate resolution tag, you can enable more detailed logging:

~~~bash
java -Xlog:class+resolve=debug -jar application.jar
~~~

Available tags and detail levels vary by version or implementation. Run `java -Xlog:help` on the exact JDK running your workload to verify rather than assuming every runtime supports the same tag set.

On older JDKs, the `-verbose:class` option displays class loading information:

~~~bash
java -verbose:class -jar application.jar
~~~

### Using javap to Inspect Symbolic References

`javap -verbose` lets you inspect the constant pool and instructions in a class file:

~~~bash
javap -c -v -p com.example.Client
~~~

When investigating `NoSuchMethodError`, look for:

- Constant pool entries of type `Methodref` or `InterfaceMethodref`.
- Referenced class/interface name.
- Method name and descriptor.
- The `invoke` instruction using that constant pool entry.

Illustrative output example:

~~~text
#12 = Methodref #7.#13
     // com/example/Greeter.greet:()V

invokevirtual #12
     // Method com/example/Greeter.greet:()V
~~~

Descriptor `()V` means the method takes no parameters and returns `void`. If runtime supplies a `Greeter` that no longer has a method with a matching descriptor, resolution can fail when the instruction needing the method reference executes.

### Using jcmd to Inspect Class Loaders

On JDKs supporting the corresponding diagnostic commands:

~~~bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
~~~

These commands help inspect the class loader tree and related statistics. They do not replace checking individual symbolic references, yet they are useful when suspecting classes are loaded from multiple sources or loaders.

### Recording Essential Runtime Information

When reporting a linkage error, capture:

- JDK version and vendor.
- Actual launch command and classpath/module path.
- Compile-time and runtime artifact versions.
- The class loader that defined the involved classes.
- Full stack trace, including causes and suppressed exceptions.
- Class loading/initialization logs around the time of the error.
- Constant pool references and corresponding instructions from `javap -v`.

This data helps distinguish missing dependencies, incompatible APIs, verifier errors, and initializer failures.

## 11. Workflow for Investigating Errors That Only Appear When Running a Feature

Suppose a service starts cleanly and health checks pass, yet when a user selects PDF export, it throws `NoClassDefFoundError` or `NoSuchMethodError`.

You can investigate in this order:

1. **Identify the first instruction or operation in the stack trace.** Check which method is running and which dependency is requested.
2. **Classify the error type.** Distinguish missing class, unresolved method/field, access mismatch, verification failure, or initialization failure.
3. **Inspect the client's class file.** Use `javap -c -v` to find the symbolic reference and descriptor.
4. **Inspect runtime artifacts.** Identify the JAR or module actually containing the loaded class, not just dependencies declared in the build file.
5. **Inspect class loaders.** Identify the defining loader, parent loader, and lookup order.
6. **Inspect the execution path.** Determine why the error only appears when the PDF branch is called; check whether other branches use the same dependency.
7. **Check initialization.** If `ExceptionInInitializerError` or `NoClassDefFoundError` follows a first initialization, read the cause to find the error in `<clinit>`.
8. **Compare versions.** Compare compile-time API/descriptors against actual runtime class files.
9. **Fix dependencies or packaging.** Align binary versions, fix classpath/module path, or adjust class loaders.
10. **Re-test both startup and the failing feature.** A successful startup alone does not prove all lazy dependency branches are valid.

Do not fix it merely by adding another JAR with a similar name. If multiple versions coexist, the class loader may continue loading the unintended version. Verify the actual class source.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Loading a class means all references inside it are resolved. | Loading creates the class representation; resolution may occur early or late. |
| Linking and initialization are the same phase. | Linking includes verification, preparation, and resolution; initialization runs `<clinit>`. |
| Eager resolution always throws errors immediately when loading a class. | The JVM can detect early; resolution errors must be thrown where the program uses the reference per specification rules. |
| Lazy resolution means every dependency is only looked up on method invocation. | Superclasses, interfaces, and types needed for verification/class structure may be required earlier. |
| No errors at startup means dependencies are complete. | Unexecuted code branches may not have needed certain references yet. |
| NoClassDefFoundError always means a missing JAR. | It can be caused by a missing class definition or a class whose earlier initialization failed. |
| ExceptionInInitializerError is a resolution error. | It is an initialization error while `<clinit>` executes. |
| NoSuchMethodError is a compile error. | It typically occurs at runtime when bytecode references a method missing from the runtime API. |
| Two classes with the same name are always the same type. | Class identity is also tied to the defining class loader. |
| BootstrapMethodError means the class file is corrupted. | It may be a failure in the bootstrap method of a dynamic call site or dynamic constant. |

## 13. Self-Check Exercises

### Exercise 1: Distinguish the Three Phases

A class has a static initializer that writes a log line, yet the application only creates an instance of that class after handling a request.

**Question:** How do loading, linking, and initialization differ? In which phase does the static initializer log appear?

**Hint:** `<clinit>` belongs to initialization. A class can already be loaded/linked prior to active use.

### Exercise 2: API Changed Between Compile Time and Runtime

A client was compiled against a library with method `send(String)`. Runtime replaces it with a version that only has `send(Object)`.

**Question:** Why can unchanged client source code receive `NoSuchMethodError`? What role does the descriptor play?

**Hint:** Method resolution must match both name and descriptor per the bytecode reference.

### Exercise 3: Dependency Used in Only One Branch

An application starts and serves requests normally. When a user triggers the export feature, the JVM reports a missing class from the export library.

**Question:** Why can the error surface only at this moment? Under what circumstances might the dependency still have had to be loaded or checked earlier?

**Hint:** Distinguish dependencies inside an unexecuted method body from superclasses/interfaces or types needed for creating and verifying the class.

### Exercise 4: Distinguish Linking Errors from Initialization Errors

On the first use of `DatabaseConfig`, the JVM throws `ExceptionInInitializerError`. On the next use of this class, it receives `NoClassDefFoundError`.

**Question:** Why do the two errors appear consecutively? What information should you inspect to find the root cause?

**Hint:** The class can transition into an erroneous state after `<clinit>` fails.

### Exercise 5: Read the Constant Pool

Run `javap -c -v` on a class encountering `NoSuchMethodError`.

**Question:** Identify the `Methodref`, method name, descriptor, and the `invoke` instruction using that reference. Then identify the runtime JAR providing the target class.

**Hint:** The descriptor specifies parameter types and return type; compare against the actual runtime class file.

## 14. Takeaways When Analyzing Error Timing

When a Java application only fails after a specific action or on one code branch, separate three questions:

1. **Which classes have been loaded?** Check bytecode sources, defining class loaders, and mandatory dependencies.
2. **Which references have been resolved?** Identify symbolic references, descriptors, and instructions needing the references.
3. **Which classes have been initialized?** Check active uses and `<clinit>` execution results.

Eager and lazy resolution are implementation strategies permitted by the JVM specification. Resolution work can happen early or on demand; error throwing time must obey symbolic reference usage rules. Combining an understanding of verification, preparation, resolution, and initialization with stack traces, `javap`, and class loader logs will pinpoint exactly why an error surfaces only when the program reaches a particular execution path.
