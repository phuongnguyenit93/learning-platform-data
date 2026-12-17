# Path of the `new` Operation from Class Verification to Object Initialization

## 1. What Does a `new` Instruction Actually Do?

In Java code, the expression `new Customer()` looks like a simple operation: create an object and call its constructor. At runtime, this process goes through multiple steps with distinct responsibilities:

1. The JVM resolves the class referenced in the bytecode and ensures that the class can be used.
2. If the class has not been initialized yet, the JVM performs class initialization according to Java rules.
3. The JVM allocates memory for the instance and sets its fields to default values.
4. The JVM sets up the object's internal information according to the runtime implementation.
5. The bytecode invokes the constructor via `invokespecial`; superclass constructors and instance initializers are executed in order.
6. When the constructor completes, the `new` expression returns a reference to the initialized object.

A key distinction: the `new` bytecode allocates the instance; the constructor call is a separate instruction, typically `invokespecial`. The constructor does not allocate the object again. It sets up the state for an already allocated object.

```mermaid
flowchart TD
    A[Java: new Customer] --> B[Bytecode new: resolve class]
    B --> C{Is class initialized?}
    C -->|No| D[Initialize superclass and class]
    C -->|Yes| E[Allocate instance on heap]
    D --> E
    E --> F[Set fields to default values]
    F --> G[Set up object header per JVM]
    G --> H[invokespecial Customer.<init>]
    H --> I[Superclass constructor]
    I --> J[Instance field initializers and blocks]
    J --> K[Constructor body]
    K --> L[Return object reference]
```

This diagram describes the conceptual path. Some internal steps are combined or optimized by the JVM, but observable behavior must follow Java semantics and the JVM specification.

## 2. From Java Source Code to Bytecode

Consider this example:

```java
class Customer {
    private final String name;

    Customer(String name) {
        this.name = name;
    }
}

public class NewDemo {
    public static void main(String[] args) {
        Customer customer = new Customer("Lan");
        System.out.println(customer);
    }
}
```

The compiler typically translates the object creation expression into a bytecode sequence of the form:

```text
new           #...  // class Customer
dup
ldc           #...  // String "Lan"
invokespecial #...  // Customer.<init>(String)
astore_1            // store reference into local variable
```

Meaning:

- `new` instructs the JVM to create an instance of the class referenced in the constant pool.
- `dup` duplicates the reference on the operand stack so that one copy is consumed by the constructor and the other remains as the expression result.
- `ldc` pushes the string argument onto the operand stack.
- `invokespecial` invokes the `<init>` constructor on the newly allocated instance.
- `astore_1` stores the initialized reference into the corresponding local variable.

The actual instruction sequence can vary depending on the compiler and expression context. For example, the reference may be stored in a local variable, passed as an argument to a method, or used as the receiver of the next call.

### 2.1. Inspecting Bytecode with `javap`

Compile and inspect the instructions:

```bash
javac NewDemo.java
javap -c -p NewDemo
```

The `-c` option displays bytecode; `-p` also shows non-public members. To view the constant pool, descriptors, and more detailed metadata:

```bash
javap -c -v -p NewDemo
```

Look for `new`, `dup`, and `invokespecial`. If a constructor calls `super()` or `this()`, inspect the bytecode of the corresponding constructor to understand the instance initialization order.

## 3. Step 1: Resolving the Class Reference

The `new` instruction contains a reference to a `CONSTANT_Class` entry in the class file's constant pool. The JVM needs to determine the actual class corresponding to that binary name.

Resolution may include:

- Asking the appropriate class loader to find the class definition.
- Reading bytecode from the classpath, module path, or a source provided by a custom loader.
- Verifying the class file structure and bytecode constraints during linking.
- Checking access permissions and required linkage constraints.
- Determining the superclass, interfaces, and runtime metadata of the class.

Resolution can be performed eagerly or deferred until the reference is used, depending on the JVM implementation. Consequently, missing-dependency errors may surface when the application executes the code branch containing `new`, rather than immediately at JVM startup.

### 3.1. The Class Must Be Instantiable

`new` is used to create an instance of a concrete class. If the reference resolves to an interface or an abstract class, the instruction cannot create an instance and the JVM throws `InstantiationError`. Arrays are created using separate instructions such as `newarray`, `anewarray`, or `multianewarray`, not `new`.

Access permissions must also be valid. A class cannot be instantiated directly from a bytecode location that lacks appropriate access rights. A class may be found and still fail at linking or access checks.

### 3.2. Which Class Loader Defines the Class?

A class is identified by its binary name and its defining class loader. Therefore, two different class loaders can define two classes with the same name, yet the JVM treats them as two distinct types.

This matters when an application uses plugins, application servers, or multiple versions of a library. When executing `new` on a class, the JVM must use the definition within the namespace of the executing class. If an API and its implementation are loaded from incompatible loaders, you may encounter `ClassCastException`, `LinkageError`, or class-not-found errors.

## 4. Step 2: Class Initialization Happens Before Allocation

According to the semantics of the `new` instruction, if the referenced class has not yet been initialized, the JVM performs initialization before creating the instance. Initialization executes static field initializers and static blocks in order, after processing the superclass and relevant superinterfaces according to JVM rules.

Example:

```java
class Account {
    static {
        System.out.println("Account class initialized");
    }

    Account() {
        System.out.println("Account constructor");
    }
}

public class InitBeforeNewDemo {
    public static void main(String[] args) {
        System.out.println("before new");
        new Account();
        System.out.println("after new");
    }
}
```

Output:

```text
before new
Account class initialized
Account constructor
after new
```

The static initializer runs before the constructor. If `Account` has already been initialized earlier, the static block does not run again; subsequent `new` operations only perform instance allocation and initialization.

### 4.1. Superclass and Interface Order

When initializing a class, the JVM ensures its superclass has been initialized first. Superinterfaces that declare default methods are processed in the specified order before the current class's initializer runs.

Example:

```java
class Parent {
    static {
        System.out.println("Parent static");
    }

    Parent() {
        System.out.println("Parent constructor");
    }
}

class Child extends Parent {
    static {
        System.out.println("Child static");
    }

    Child() {
        System.out.println("Child constructor");
    }
}

public class ParentChildNewDemo {
    public static void main(String[] args) {
        new Child();
    }
}
```

Output:

```text
Parent static
Child static
Parent constructor
Child constructor
```

Static initialization and instance construction are two distinct sequences. Static initialization runs once per class definition; constructors run every time an instance is created.

### 4.2. If Static Initialization Fails

If a static initializer throws an exception, the JVM does not proceed to allocate the instance via that `new` instruction. The first time, the error typically surfaces as `ExceptionInInitializerError` if the original cause is not an `Error`. The class definition is marked erroneous; subsequent active uses may receive `NoClassDefFoundError`.

When seeing `new` fail, do not assume by default that the heap is out of memory. Check class loading, linking, and class initialization as well.

## 5. Step 3: Calculating Size and Allocating the Instance

After the class has been resolved and initialized successfully, the JVM needs to allocate enough memory for the object. The size depends on the class's layout at runtime:

- Implementation-specific object header.
- Instance fields declared in the class.
- Instance fields inherited from superclasses.
- Field sizes and alignment.
- Padding to satisfy object alignment.

Exact object size cannot be deduced simply by summing Java type sizes. For example, a reference field may occupy a different size depending on compressed oops; object headers and padding also depend on HotSpot, architecture, and JVM flags.

### 5.1. Fast Allocation Path: TLAB

In HotSpot, many small objects are allocated through a **Thread-Local Allocation Buffer (TLAB)**. Each thread has its own allocation region inside the Java heap. If an object fits in the remaining free space, the JVM can typically allocate by checking the boundary and advancing the allocation pointer (bump-pointer allocation).

```text
Java heap
┌─────────────────────────────────────────────────────┐
│ Eden / allocation region                            │
│                                                     │
│  Thread A's TLAB                Thread B's TLAB     │
│  ┌────────────────────┐         ┌────────────────┐  │
│  │ used | free space  │         │ used | free    │  │
│  │       ^ top        │         │       ^ top    │  │
│  └────────────────────┘         └────────────────┘  │
└─────────────────────────────────────────────────────┘
```

TLAB reduces contention between threads because each thread can allocate in its own region. However, a TLAB still resides in the heap, and objects allocated from a TLAB are still managed by the garbage collector.

### 5.2. Slow Path When the TLAB Is Insufficient

If the TLAB does not have enough space left, the JVM may:

1. Allocate a new TLAB for the thread.
2. Allocate the object via the shared path in the heap.
3. Perform GC if needed to reclaim space.
4. If the allocation request cannot be satisfied, throw `OutOfMemoryError`.

Large objects may not fit in a TLAB and take a different allocation path. With some garbage collectors, very large objects may be handled as humongous objects or use special heap regions; the details depend on the collector.

Not every `new` leads to the exact same allocation path. Object size, TLAB state, collector, heap occupancy, and JIT optimizations can all affect it.

### 5.3. TLAB Is Not Stack Allocation

The name "Thread-Local" sometimes leads learners to mistake a TLAB for part of a thread stack. A TLAB is an allocation buffer dedicated to one thread, but it belongs to the Java heap. Objects in a TLAB still have identity, can be referenced from multiple places, and are collected by GC when no longer reachable.

## 6. Step 4: Setting Default Values and Initializing the Object Header

Java guarantees that instance fields have default values before the constructor body uses them:

| Field type | Default value |
|---|---|
| `byte`, `short`, `int`, `long` | `0` |
| `float`, `double` | `0.0` |
| `char` | `\u0000` |
| `boolean` | `false` |
| Reference | `null` |

The JVM must ensure that the program cannot observe garbage values in instance fields. In HotSpot, object memory is typically zeroed before or during allocation; zeroing may be optimized depending on heap/TLAB management, but Java's default-value semantics are always preserved.

After obtaining the memory region, the runtime sets up the internal metadata needed for the object. In the traditional HotSpot layout, the object header typically contains:

- **Mark word:** runtime information such as lock state, identity hash code, or GC data depending on object state.
- **Klass pointer:** pointer to class metadata; may use a compressed class pointer.
- **Array length:** for arrays, a length field per implementation layout.

This is the HotSpot model, not a mandatory layout for every JVM. Newer versions and features may change header details.

Instance fields are set to their default values before initializers and constructors write business values. Therefore, if a constructor calls another method that reads an unassigned field, that method may see `0`, `false`, or `null`.

## 7. Step 5: Invoking the Constructor via `invokespecial`

After the `new` instruction, bytecode typically invokes `<init>` via `invokespecial`. `<init>` is the special method name in class files reserved for constructors. A constructor is neither a static method nor a regular method invoked via virtual dispatch.

Example:

```java
class Product {
    private String code;

    Product(String code) {
        this.code = code;
    }
}
```

The constructor `Product(String)` receives the reference to the allocated object and sets up its state. The bytecode verifier tracks the uninitialized reference between `new` and the corresponding constructor call. Bytecode cannot arbitrarily use the object as an initialized instance before the constructor completes under verifier rules.

## 8. Order of Constructors, Field Initializers, and Instance Blocks

When instantiating a subclass, the constructor chain runs from superclass to subclass. For each class, its constructor must invoke the superclass constructor (explicitly or implicitly) before executing the rest of the constructor body. The class's instance field initializers and instance initializer blocks execute after the superclass constructor completes and before the remaining body of the current class's constructor.

Example:

```java
class Parent {
    int parentValue = mark("Parent field initializer");

    {
        mark("Parent instance block");
    }

    Parent() {
        mark("Parent constructor body");
    }

    int mark(String message) {
        System.out.println(message);
        return 1;
    }
}

class Child extends Parent {
    int childValue = mark("Child field initializer");

    {
        mark("Child instance block");
    }

    Child() {
        mark("Child constructor body");
    }
}

public class InstanceOrderDemo {
    public static void main(String[] args) {
        new Child();
    }
}
```

Output:

```text
Parent field initializer
Parent instance block
Parent constructor body
Child field initializer
Child instance block
Child constructor body
```

The order within the same class is the textual order in which instance field initializers and instance initializer blocks appear in the source code. The constructor body continues after the superclass constructor and the current class's initializers have completed.

### 8.1. Constructor Calling `this()`

A constructor can invoke another constructor in the same class using `this(...)`. In that case, the delegated constructor executes the superclass call chain and instance initializers; the class's instance initializers do not run repeatedly in each intermediate constructor.

```java
class User {
    String role = log("field initializer");

    User() {
        this("guest");
        log("no-arg constructor body");
    }

    User(String role) {
        log("string constructor body");
        this.role = role;
    }

    static String log(String text) {
        System.out.println(text);
        return text;
    }
}
```

When calling `new User()`, the no-arg constructor delegates to `User(String)`. The instance initializer runs once in the delegated constructor chain; after the target constructor completes, the remainder of the constructor that called `this(...)` resumes.

## 9. When the Constructor Finishes, Where Does the Reference Go?

After the constructor completes normally, the reference from the `new` expression is delivered to its destination: a local variable, field, method argument, or larger expression.

```java
Customer customer = new Customer("Lan");
```

Here, the `customer` variable holds the reference. In the standard model, the object is allocated on the heap; the local variable belongs to the frame of the executing thread. When the method finishes, the frame is popped from the JVM stack, but the object continues to exist if another reference still holds it.

An object is not collected just because the method that created it has returned. The garbage collector relies on reachability from GC roots, not on the lexical scope of the variable that created the object.

## 10. Constructor Throwing an Exception and Partially Initialized Objects

If a constructor throws an exception, the `new` expression does not return a reference as a normal result. The object has been allocated, but the constructor did not finish. If the object was not published externally, it typically becomes unreachable and eligible for GC.

Dangerous example:

```java
class Listener {
    Listener(Registry registry) {
        registry.register(this); // this escapes before the constructor completes
        initializeMoreState();
    }

    void initializeMoreState() {
        // May throw an exception or set up additional fields.
    }
}
```

If `Registry` stores the reference or invokes a callback immediately inside `register`, other code may observe the object before the constructor completes. This is called **`this` escape**. The object may appear in an invalid state, or another thread may read fields that have not been set yet.

State setup should be completed before publishing the object. If registering a listener or callback is needed, do it after the constructor returns, via a factory or an explicit initialization method.

## 11. Errors That Can Occur Along the `new` Path

| Error | Typical phase | Causes to check |
|---|---|---|
| `ClassNotFoundException` | Explicit class loading API | Loader cannot find definition for the requested name |
| `NoClassDefFoundError` | Class resolution or usage | Missing dependency, linkage failure, or prior class initialization failure |
| `UnsupportedClassVersionError` | Reading/defining class file | Runtime is older than the class file version |
| `VerifyError` | Verification | Invalid bytecode or verifier rule violation |
| `IllegalAccessError` | Linking/access check | Code lacks permission to access the class or member at runtime |
| `InstantiationError` | Executing `new` | Resolved class is an interface or abstract class |
| `ExceptionInInitializerError` | Class initialization | Static initializer threw an exception that is not an `Error` |
| `OutOfMemoryError: Java heap space` | Instance allocation | Heap cannot satisfy the allocation request |
| `OutOfMemoryError: GC overhead limit exceeded` | Allocation/GC | JVM spends too much time in GC while reclaiming very little space, if this limit is enabled |
| Exception from constructor | `invokespecial <init>` | Instance initialization logic failed |

Not every failure observed at a `new` line is a heap allocation failure. Determine whether the error occurred during resolution, initialization, allocation, or constructor execution.

## 12. How Can the JIT Optimize the `new` Operation?

In bytecode, `new` describes the semantics of creating an object. When a method becomes hot enough, the JIT can analyze the object and optimize the allocation if doing so does not alter observable behavior.

Relevant techniques may include:

- **Escape analysis:** analyzing whether the object escapes the optimization scope.
- **Scalar replacement:** replacing the object with individual field values and eliminating the physical allocation.
- **Inlining:** embedding the method body into the caller so the compiler can see reference flow across calls.
- **Dead code elimination:** removing allocations and operations that do not affect observable results.

Example:

```java
class Size {
    int width;
    int height;
}

static int area(int width, int height) {
    Size size = new Size();
    size.width = width;
    size.height = height;
    return size.width * size.height;
}
```

If the `size` object does not escape and the JIT proves the operations can be replaced, the compiler can eliminate the allocation and compute `width * height` directly. This **does not mean the object was moved from the heap to the stack**. The object may not exist as a physical allocation at all in the optimized execution path.

Optimizations depend on the workload, compiler, profile, JVM version, and compilation state. Do not write code assuming every local object will be eliminated.

## 13. Observing the `new` Path with Tools

### 13.1. `javap`: Inspecting Instructions

```bash
javac NewDemo.java
javap -c -v -p NewDemo
```

Look for `new`, `dup`, `invokespecial`, `putfield`, and related method calls. This helps distinguish allocation from the constructor and field assignments.

### 13.2. Class Loading and Initialization Logs

On JDK 9 and later:

```bash
java -Xlog:class+load=info,class+init=info -cp . NewDemo
```

Logs help identify when classes are loaded and initialized. Format and details depend on the JVM; large applications can produce a lot of log output, so filter by the class under investigation.

### 13.3. JFR and Allocation Profiling

With HotSpot supporting JFR, you can record allocations over an interval:

```bash
jcmd 24680 JFR.start name=new-path settings=profile duration=60s filename=new-path.jfr
```

Open the file with Java Mission Control to inspect allocation events and stack traces according to the recording configuration. Sampling-based allocation events do not necessarily record every object. If the JIT has eliminated an allocation, there will be no corresponding physical object to record.

### 13.4. Heap Dumps and Histograms

If you suspect the application creates too many instances of a class, you can use a histogram:

```bash
jcmd 24680 GC.class_histogram
```

Or take a heap dump when live objects need to be analyzed:

```bash
jcmd 24680 GC.heap_dump /tmp/app-heap.hprof
```

A heap dump shows the objects alive at snapshot time and their reference relationships; it does not record all allocations that happened in the past. To analyze allocation rate, combine it with JFR or an appropriate profiler.

## 14. Investigation Workflow When `new` Is Slow or Fails

1. **Identify the instruction and class:** use `javap -c -v` to inspect the class reference and constructor being called.
2. **Check class loading:** verify the defining loader, classpath/module path, and dependencies.
3. **Check class initialization:** look for static initializers, superclasses, and `<clinit>` failures if any.
4. **Separate allocation from constructor:** determine whether time/cost comes from allocation or logic inside the constructor.
5. **Inspect heap and TLAB:** check GC logs, allocation profiles, and heap state if allocation pressure is suspected.
6. **Inspect object layout:** use JOL when you need to understand headers, fields, alignment, and instance size on the exact JVM.
7. **Check JIT:** determine whether the method is hot yet and whether inlining or scalar replacement applies.
8. **Reproduce in a controlled manner:** keep the same JDK, heap, workload, and thread count for comparison.
9. **Read the root exception:** classify the failure as resolution, initialization, allocation, or constructor before changing configuration.

Do not immediately increase `-Xmx` when seeing `new` fail. If the error lies in the class loader, static initialization, or constructor, increasing heap will not solve the root cause.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Constructors allocate the object | `new` allocates the instance; the constructor sets up that instance's state |
| `new` only allocates memory | It also requires resolving the class and initializing it if not yet initialized |
| Static initializers run after constructors | Class initialization happens before `new` allocates the instance |
| `new` and `invokespecial <init>` are the same instruction | They are two separate instructions with different roles |
| TLAB is part of the thread stack | TLAB resides in the Java heap and is still managed by GC |
| Every object goes through the exact same allocation path | TLAB, shared allocation path, and large-object allocation paths can differ |
| Fields can contain garbage values before the constructor | Java guarantees instance fields have default values before initializers/constructors use them |
| When `main` finishes, local objects are definitely collected | Objects are collected by GC based on reachability, not when the method returns |
| An object whose constructor fails was never allocated | The instance may have been allocated; `new` just does not return a reference normally when the constructor throws |
| Not seeing allocations in JFR means the object is on the stack | The allocation may have been optimized away, already died, or not captured by sampling events |

## 16. Self-Check Questions

1. How do the `new` bytecode and `invokespecial <init>` differ?
2. Why must the JVM resolve the class before creating an instance?
3. Under what circumstances does `new` trigger class initialization?
4. Why do static initializers run before instance allocation?
5. What is a TLAB, and why does it still belong to the Java heap?
6. What information affects object size?
7. When does the JVM use the slow allocation path or need GC?
8. Are instance field default values set before or after the constructor body?
9. What is the order of superclass constructor, instance field initializers, instance blocks, and subclass constructor body?
10. Why should a constructor not publish `this` before completing?
11. Distinguish `InstantiationError`, `ExceptionInInitializerError`, `OutOfMemoryError`, and exceptions thrown by a constructor.
12. Why does scalar replacement not mean an object was moved onto the stack?

## 17. Key Takeaways

The path of `new` starts from the class reference in bytecode: the JVM resolves and verifies the class, performs class initialization if needed, allocates the instance on the heap, sets fields to default values, and sets up object metadata. Then `invokespecial <init>` runs the constructor chain from superclass to subclass, interleaved with instance field initializers and instance blocks in order. TLAB is a fast allocation path located inside the heap; the JIT can eliminate allocations via scalar replacement, which is not stack allocation. When diagnosing, separate class loading, class initialization, allocation, and constructor failures to pinpoint the true cause.
