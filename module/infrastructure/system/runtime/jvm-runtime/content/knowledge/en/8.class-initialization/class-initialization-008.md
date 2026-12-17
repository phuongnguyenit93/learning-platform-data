# Object Initialization, Constructor Invocation, and Reference Publication

## 1. Object Creation Involves Multiple Steps

In Java, the expression `new SomeClass(...)` is often briefly described as "creating an object." At the JVM level, this process involves several steps: the class must be ready for use, memory for the instance is allocated, fields receive default values, the constructor chain is invoked, field initializers and instance initializers execute in order, and then the constructor completes. Only after that is the reference returned to the calling expression.

This process involves three concepts that should be kept distinct:

- **Allocation:** reserving memory to represent the instance.
- **Initialization:** establishing the initial state of the instance via field initializers, initializer blocks, and constructors.
- **Publication:** making the reference to the instance observable to other code, especially other threads.

An object can already be allocated while its constructor has not yet finished. If the reference escapes during that interval, other code may observe an incompletely initialized object. This is the root of many hard-to-reproduce bugs in multithreaded systems.

```mermaid
flowchart TD
    A["Expression new Type(args)"] --> B["Ensure class initialization"]
    B --> C["Allocate memory for instance"]
    C --> D["Set fields to default values"]
    D --> E["Run constructor chain: super / this"]
    E --> F["Field initializers and instance initializers"]
    F --> G["Constructor body completes"]
    G --> H["Return reference to caller"]
    H --> I["Publication to other code"]
```

The diagram shows the general sequence. The JIT may optimize allocation or transform execution, yet must preserve the Java semantics observable by the program.

## 2. Allocation and Default Field Values

### 2.1. The JVM Allocates the Instance

When executing the expression:

```java
Customer customer = new Customer("C-100");
```

the JVM needs to create an instance of `Customer`. On HotSpot, the common allocation path can use a Thread-Local Allocation Buffer (TLAB), a small allocation region reserved per thread. If fast allocation inside a TLAB is unsuitable, the JVM can use another allocation path with synchronization or special handling.

A typical object on the heap generally includes components such as:

- An object header containing runtime metadata, such as lock/mark state and class information depending on the implementation.
- The instance fields of the class and its superclasses.
- Padding/alignment to satisfy memory alignment requirements.

Object layout details depend on the JVM, version, architecture, garbage collector, and runtime flags. The Java Language Specification does not mandate how many header bytes every object must have or that fields must reside at fixed offsets. Applications should not depend on this internal layout.

### 2.2. Fields Receive Default Values Before Initializers Run

Before a constructor sets specific values, instance fields are set to their type's default values:

| Field type | Default value |
|---|---|
| Integer types (byte, short, int, long) | 0 |
| Floating-point types (float, double) | 0.0 |
| char | U+0000 character |
| boolean | false |
| Reference types | null |

Example:

```java
public class Account {
    int balance;
    boolean active;
    String owner;

    void printState() {
        System.out.println(balance); // 0
        System.out.println(active);  // false
        System.out.println(owner);   // null
    }
}
```

When `new Account()` runs, fields already hold default values before the constructor body executes. Afterward, field initializers and constructors can change those values.

Do not confuse default values of instance fields with local variables. Local variables in a method must be definitely assigned before being read; the compiler rejects reading an uninitialized local variable along any valid control path.

### 2.3. Allocation Can Be Optimized Off the Heap

At the language level, `new` creates an object with identity and behavior per Java rules. However, the JIT can use escape analysis and scalar replacement to eliminate physical allocation if it proves the object does not escape and does not require observable identity at relevant points.

Example:

```java
final class Coordinates {
    final int x;
    final int y;

    Coordinates(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

final class CoordinateCalculator {
    static int sum(int x, int y) {
        Coordinates point = new Coordinates(x, y);
        return point.x + point.y;
    }
}
```

Under an appropriate workload, the compiler can replace the object with two numeric values and avoid a normal heap allocation. This is a runtime optimization; code must still adhere to Java object semantics.

Therefore, do not infer heap object counts merely by counting `new` expressions in source code. When measuring allocations, use JFR, a profiler, or appropriate heap tools for the target JVM.

## 3. Sequence of Field Initializers, Initializer Blocks, and Constructors

### 3.1. General Rules

For an object of a subclass, the initialization sequence can be understood as follows:

1. Instance memory is allocated and all instance fields receive default values.
2. The subclass constructor begins and transfers control to a superclass constructor via `super(...)`, directly or indirectly.
3. Superclasses are initialized along the inheritance chain; for each class, its field initializers and instance initializers run in source order before that class's corresponding constructor body.
4. After the superclass constructor completes, the subclass's field initializers and instance initializers run in source order.
5. The remainder of the subclass constructor body executes and completes.

For a class without an explicit `extends` clause, Java implicitly inherits from `Object`. A constructor that does not write another constructor invocation has an implicit `super()` call where language rules permit.

### 3.2. Example Observing Initialization Order

```java
class Parent {
    private int parentValue = logValue("Parent field");

    {
        System.out.println("Parent initializer block");
    }

    Parent() {
        System.out.println("Parent constructor");
    }

    private int logValue(String message) {
        System.out.println(message);
        return 10;
    }
}

class Child extends Parent {
    private int childValue = logValue("Child field");

    {
        System.out.println("Child initializer block");
    }

    Child() {
        System.out.println("Child constructor");
    }

    private int logValue(String message) {
        System.out.println(message);
        return 20;
    }
}
```

When running `new Child()`, the observable order is:

```text
Parent field
Parent initializer block
Parent constructor
Child field
Child initializer block
Child constructor
```

Field initializers and instance initializer blocks of the same class execute in textual order within that class. They do not run before the superclass constructor.

In the example, each class's `logValue` method is `private`, so calls inside each class's initializers are resolved separately. Avoid examples with overridden methods here because dynamic dispatch inside constructors carries a separate risk covered later.

### 3.3. Multiple Constructors and `this(...)`

A constructor can delegate to another constructor in the same class using `this(...)`:

```java
public final class Account {
    private final String id;
    private final long createdAt;

    public Account(String id) {
        this(id, System.currentTimeMillis());
    }

    public Account(String id, long createdAt) {
        this.id = id;
        this.createdAt = createdAt;
    }
}
```

The constructor `Account(String id)` delegates initialization to `Account(String id, long createdAt)`. The constructor chain must ultimately invoke a superclass constructor. The current class's field initializers and instance initializers run only once along that constructor chain, at the constructor that proceeds to `super(...)`; they do not re-run in each constructor using `this(...)`.

This prevents an object from running the same initializers multiple times merely because constructors are chained.

### 3.4. Class Initialization and Instance Initialization Are Separate Phases

Java also has **class initialization**, typically associated with static field initializers and static initializer blocks. It is not the same as per-instance initialization.

Example:

```java
import java.util.HashMap;
import java.util.Map;

public class Cache {
    static final Map<String, String> DEFAULTS = loadDefaults();

    private static Map<String, String> loadDefaults() {
        System.out.println("Class initialization");
        return new HashMap<>();
    }

    private final String name = createName();

    private String createName() {
        System.out.println("Instance initialization");
        return "cache";
    }

    public Cache() {
        System.out.println("Constructor body");
    }
}
```

Class initialization takes place upon an active use under JVM rules, such as creating the first instance, invoking a static method, or reading/writing a non-constant static field. The JVM synchronizes class initialization so other threads cannot observe a class in a half-initialized state under normal circumstances.

Each instance still undergoes its own allocation and instance initialization. A class may be initialized once while creating millions of objects.

## 4. What Does a Constructor Do?

### 4.1. Constructors Initialize Instance State

A constructor has the same name as its class and declares no return type. It can accept parameters, invoke a superclass constructor, assign fields, validate invariants, and throw exceptions if arguments are invalid.

```java
public final class BankAccount {
    private final String accountId;
    private long balance;

    public BankAccount(String accountId, long openingBalance) {
        if (accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("accountId is required");
        }
        if (openingBalance < 0) {
            throw new IllegalArgumentException("openingBalance < 0");
        }

        this.accountId = accountId;
        this.balance = openingBalance;
    }

    public long balance() {
        return balance;
    }
}
```

The constructor guarantees that the created object satisfies invariants: `accountId` is valid and the opening balance is non-negative. The example uses `String.isBlank()`, available since Java 11. If validation fails, the constructor throws an exception and the `new` expression does not return a reference to a successfully initialized object.

### 4.2. `this` and `super`

- `this.field` explicitly identifies a field of the current instance, useful when a parameter shares the field's name.
- `this(...)` invokes another constructor in the same class.
- `super(...)` invokes a constructor of the superclass.
- `super.method()` invokes the superclass's implementation when needed.

Example:

```java
class Person {
    private final String name;

    Person(String name) {
        this.name = name;
    }
}

class Employee extends Person {
    private final int employeeId;

    Employee(String name, int employeeId) {
        super(name);
        this.employeeId = employeeId;
    }
}
```

In traditional constructor syntax, a `this(...)` or `super(...)` call is the constructor invocation at the beginning of a constructor. Java 25 standardized flexible constructor bodies, allowing a restricted prologue before this invocation; the prologue may not use `this` as an initialized object. Regardless of syntax, the superclass constructor must still execute before the subclass's field initializers and instance initializers. When writing libraries supporting multiple baselines, compile against the target Java version.

### 4.3. A Constructor Is Not a Factory Method

A constructor cannot return a different object. If you need to choose an implementation, reuse an instance, cache objects, or give a descriptive name to construction intent, use a static factory:

```java
import java.net.URI;

public final class Connection {
    private final URI endpoint;

    private Connection(URI endpoint) {
        this.endpoint = endpoint;
    }

    public static Connection fromEnvironment() {
        String value = System.getenv("SERVICE_ENDPOINT");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("SERVICE_ENDPOINT is missing");
        }
        return new Connection(URI.create(value));
    }
}
```

Static factories are also useful when validating configuration before allocation, selecting subclasses, returning shared instances, or keeping constructors private.

## 5. Bytecode and Constructor Invocation in the JVM

### 5.1. `new`, `dup`, and `invokespecial`

Consider the source code:

```java
Customer customer = new Customer("C-100");
```

Typical conceptual bytecode looks like:

```text
new           #Customer
dup
ldc           "C-100"
invokespecial #Customer.<init>(String)
astore_1
```

Meaning:

- `new` requests creation of an uninitialized instance and pushes its reference onto the operand stack.
- `dup` duplicates the reference so one copy is consumed by the constructor call and the other is kept as the expression result.
- `ldc` loads the constant argument onto the operand stack.
- `invokespecial` invokes the `<init>` constructor of the specified class.
- After the constructor completes, the remaining reference is stored into the local variable.

Actual bytecode varies with parameters, compiler, and context. You can inspect it with:

```bash
javac Customer.java
javap -c -v Customer
```

The constructor method name in the class file is `<init>`. This is a special name at the bytecode level; in Java source, developers write the class name.

### 5.2. Uninitialized References and the Verifier

The JVM verifier tracks the special state of a reference created by `new` before the appropriate constructor finishes. An uninitialized reference cannot be used arbitrarily like a normal object. Bytecode must adhere to rules on passing this reference to a constructor and using `this` inside constructors.

This mechanism helps catch invalid bytecode that might use an object before construction finishes in violation of JVM rules. Standard Java compilers generate compliant bytecode; verifier errors typically appear when bytecode is generated or transformed incorrectly by tools, bytecode generators, or agents.

### 5.3. Allocation and Constructors Can Have Different Costs

Object creation cost is not just heap allocation. A constructor may:

- Validate and normalize parameters.
- Construct dependent objects.
- Read configuration or perform I/O.
- Register listeners/callbacks.
- Start threads or executors.
- Invoke virtual methods or external code.

The more side effects a constructor has, the less predictable, harder to test, and harder to recover object creation becomes if an exception occurs mid-way. Keep constructors short, establish initial state, validate inputs, and avoid I/O or long-running work inside constructors.

## 6. Risk When Constructors Invoke Overridable Methods

### 6.1. Dynamic Dispatch Happens Even Inside Superclass Constructors

A common mistake is a superclass constructor invoking an overridable method. Java still applies dynamic dispatch according to the object's actual runtime type, even while the superclass constructor is running.

Example:

```java
class BaseTask {
    BaseTask() {
        describe();
    }

    void describe() {
        System.out.println("Base task");
    }
}

class EmailTask extends BaseTask {
    private String recipient = "ops@example.com";

    @Override
    void describe() {
        System.out.println("Recipient: " + recipient);
    }
}
```

When running `new EmailTask()`, `BaseTask`'s constructor runs before `EmailTask`'s initializers. Calling `describe()` inside the parent constructor dispatches to `EmailTask.describe()`, yet the subclass's `recipient` field has not been assigned its initializer value. It still holds its default value `null`, so the output can be:

```text
Recipient: null
```

Only after the parent constructor completes does `EmailTask`'s initializer assign `"ops@example.com"`, followed by the subclass constructor body.

### 6.2. Safe Design Practices

- Avoid calling overridable methods from constructors.
- If internal behavior is needed, use `private` or `final` methods where appropriate.
- Split the process into two phases: the constructor establishes state, and a factory or lifecycle method invokes `start()`/`initialize()`.
- Do not invoke externally supplied callbacks before object initialization completes.
- If a class is designed for inheritance, document which methods may be invoked during construction.

Example separating construction from activation:

```java
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class EmailTask {
    private final String recipient;
    private ExecutorService executor;

    private EmailTask(String recipient) {
        this.recipient = Objects.requireNonNull(recipient);
    }

    public static EmailTask createAndStart(String recipient) {
        EmailTask task = new EmailTask(recipient);
        task.start();
        return task;
    }

    private void start() {
        executor = Executors.newSingleThreadExecutor();
        executor.submit(() -> sendTo(recipient));
    }

    private void sendTo(String address) {
        // Send email.
    }
}
```

Here the factory invokes `start()` only after the constructor has finished. In real applications, add an executor shutdown policy and startup error handling; the example merely illustrates the boundary between construction and activation.

## 7. Failed Constructors and Allocated Resources

### 7.1. Constructors Throwing Exceptions

If a constructor throws an exception, the `new` expression does not return a reference to the caller. However, side effects that already occurred before the exception are not automatically rolled back:

- Opened files still need to be closed.
- Created sockets still need to be released.
- Registered listeners may still retain a reference to the object.
- Transactions or remote operations may already have modified external state.
- A started thread may continue running.

Java does not automatically invoke a `close()` method on an object whose constructor failed. Nor is the garbage collector a deterministic mechanism for releasing native resources.

### 7.2. Avoid Having Constructors Own Hard-to-Recover Resources

Risky example:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

class FileProcessor {
    private final InputStream input;

    FileProcessor(Path path) throws IOException {
        this.input = Files.newInputStream(path);
        validateHeader(input); // May throw an exception.
    }
}
```

If `validateHeader` throws an exception, the caller receives no object on which to call `close()`, yet the stream is already open. Initialization can be guarded with try/catch inside the constructor, or better yet, resources can be managed in a factory:

```java
final class FileProcessor implements AutoCloseable {
    private final InputStream input;

    private FileProcessor(InputStream input) {
        this.input = input;
    }

    static FileProcessor open(Path path) throws IOException {
        InputStream input = Files.newInputStream(path);
        try {
            validateHeader(input);
            return new FileProcessor(input);
        } catch (IOException | RuntimeException | Error e) {
            try {
                input.close();
            } catch (IOException closeFailure) {
                e.addSuppressed(closeFailure);
            }
            throw e;
        }
    }

    @Override
    public void close() throws IOException {
        input.close();
    }

    private static void validateHeader(InputStream input) throws IOException {
        // Validate header.
    }

    void process() throws IOException {
        // Process validated data.
    }
}
```

Callers can use:

```java
try (FileProcessor processor = FileProcessor.open(path)) {
    processor.process();
}
```

This factory pattern clarifies resource ownership: if the factory fails, the factory closes the stream; if it succeeds, the returned object owns the stream and the caller closes the object via try-with-resources.

### 7.3. Do Not Start Threads or Register Callbacks Too Early

Avoid starting a thread directly inside a constructor:

```java
import java.util.Objects;

class Worker {
    private final String name;

    Worker(String name) {
        this.name = Objects.requireNonNull(name);
    }

    void start() {
        new Thread(this::run, "worker-thread").start();
    }

    private void run() {
        System.out.println(name);
    }
}
```

The new thread could start executing `run()` before the constructor assigns `name`, in which case it might read `null`. Furthermore, `this` would escape the constructor while the object is still incomplete.

Construct the object first, then call the startup method:

```java
Worker worker = new Worker("worker-1");
worker.start();
```

This design lets the caller control when the object is published and when asynchronous activity begins.

## 8. Object Publication

### 8.1. What Is Publication?

Publication is the act of making a reference to an object usable by other code. In single-threaded programs, publication is straightforward: assigning the object to a variable or returning it from a method.

In multithreaded programs, publication also involves the Java Memory Model (JMM): whether threads receiving the reference observe the initialized fields, and in what order.

Common ways objects are published:

- Assigning to a `static` field or a shared field.
- Returning an object from a method and having the caller store it in a shared structure.
- Placing the object into a queue or collection designed for concurrency.
- Assigning to a `volatile` field.
- Writing the reference inside a `synchronized` block and reading it inside a `synchronized` block using the same monitor.
- Passing the object to a new thread before calling `Thread.start()`.

Not every way of sharing a reference is safe publication. An ordinary field read and written by multiple threads without a synchronization relationship can produce a data race.

### 8.2. `this` Escape in a Constructor

`this` escape occurs when a constructor allows a reference to the current object to escape before construction completes.

Common situations:

- Assigning `this` to a static variable or shared field.
- Passing `this` to a registry, event bus, or listener manager.
- Registering a callback that may be invoked immediately.
- Starting a thread with `this` as its target.
- Calling an external method that stores or publishes the reference.
- A superclass constructor calling an overridden subclass method, letting subclass code observe uninitialized state.

Example:

```java
final class UnsafeConfig {
    static UnsafeConfig shared;

    int port;

    UnsafeConfig() {
        shared = this; // Reference published prematurely.
        port = 8080;
    }
}
```

Another thread can read `shared` while the constructor is still running. Because the shared reference lacks an appropriate happens-before relationship, the reading thread is not guaranteed to observe `port` in its initialized state.

The issue is not merely the ordering of two lines inside the constructor. The JMM governs visibility and ordering between threads through synchronization relationships; code must establish a proper happens-before relationship.

### 8.3. Safe Publication via `volatile`

A simple approach is using a `volatile` field for the shared reference:

```java
final class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

public final class ConfigHolder {
    private static volatile Config current;

    public static void publish(Config config) {
        current = config;
    }

    public static Config current() {
        return current;
    }
}
```

A thread writes `current` via a volatile write; a thread reading via a volatile read observes the corresponding write under JMM rules. Actions occurring before the volatile write happen-before actions after the volatile read that observes that value.

Keep in mind:

- `volatile` on a reference does not make every mutable field inside the object volatile.
- If the object continues to be mutated after publication, those mutations must be protected by appropriate synchronization mechanisms.
- A `volatile` reference field is well suited for versioned configuration swaps, especially when the underlying object is immutable.

### 8.4. Safe Publication via `synchronized`

Both writes and reads of the reference can be protected with the same monitor:

```java
public final class ConfigRegistry {
    private Config current;

    public synchronized void publish(Config config) {
        current = config;
    }

    public synchronized Config current() {
        return current;
    }
}
```

A monitor unlock happens-before a subsequent lock on the same monitor. Thus, a reader retrieving the reference after acquiring the lock will see initialization actions performed prior to the corresponding unlock.

Do not synchronize only the write side or only the read side and assume visibility is guaranteed. Synchronization relationships must match on both sides.

### 8.5. Safe Publication via Thread Start

Under the JMM, a call to `Thread.start()` happens-before any action in the started thread. Therefore, if an object is completely constructed before being passed to a thread and `start()` is invoked, the new thread can see the state established prior to `start()`:

```java
final class Task implements Runnable {
    private final String message;

    Task(String message) {
        this.message = message;
    }

    @Override
    public void run() {
        System.out.println(message);
    }
}

Task task = new Task("ready");
Thread thread = new Thread(task);
thread.start();
```

The condition is that the object finishes initialization before the thread starts and no other race mutates its state afterward. Do not start a thread inside a constructor if that thread could observe `this` before the constructor finishes.

### 8.6. Safe Publication via Concurrent Collections and Executors

Concurrency utilities in the Java library define memory consistency effects. For example, inserting an element into a concurrent collection and another thread retrieving that element establish visibility relationships per the collection's contract. `ExecutorService` specifies that actions prior to task submission happen-before the task begins execution.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Config config = new Config(8080, "api.internal");
Future<?> result = executor.submit(() -> {
    System.out.println(config.host);
    System.out.println(config.port);
});

result.get();
executor.shutdown();
```

These mechanisms enable safe publication when used according to their contracts. They do not make concurrent mutable modifications occurring after submission automatically thread-safe; subsequent updates still require synchronization.

## 9. Final Fields and Immutable Objects

### 9.1. Final Fields Have Special Visibility Guarantees

The JMM has special rules for `final` fields. If an object is properly constructed—meaning the constructor finishes without `this` escaping beforehand—threads seeing a reference to the object are guaranteed to observe the values of `final` fields assigned in the constructor under final-field semantics.

Example:

```java
import java.util.Objects;

public final class Endpoint {
    private final String host;
    private final int port;

    public Endpoint(String host, int port) {
        this.host = Objects.requireNonNull(host);
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        this.port = port;
    }
}
```

`host` and `port` are assigned in the constructor and never change afterward. The object is easier to share and easier to reason about than an object with many mutable fields.

### 9.2. Final Fields Do Not Replace All Safe Publication Mechanisms

Final-field semantics have a specific scope:

- They do not guarantee that other threads immediately see the reference itself.
- They do not automatically make mutable fields thread-safe.
- They do not protect modifications occurring after the constructor.
- If `this` escapes before the constructor finishes, the special guarantees for final fields may no longer apply as expected.
- A `final` reference does not make the referenced object immutable if that object itself can still be mutated.

Therefore, good design typically combines `final` fields, completing the constructor before publication, and an explicit publication mechanism such as `volatile`, `synchronized`, thread start, or concurrent collections.

### 9.3. Designing Immutable Objects

An immutable object typically has:

- A `final` class or controlled inheritance.
- `private` and `final` fields.
- A constructor that validates all inputs.
- No direct exposure of internal mutable objects.
- Defensive copies for mutable arrays/collections.
- No setters or state-mutating methods.

Example:

```java
import java.util.List;
import java.util.Objects;

public final class ServiceConfig {
    private final String host;
    private final int port;
    private final List<String> allowedOrigins;

    public ServiceConfig(
            String host,
            int port,
            List<String> allowedOrigins) {
        this.host = Objects.requireNonNull(host);
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        this.port = port;
        this.allowedOrigins = List.copyOf(allowedOrigins);
    }

    public String host() {
        return host;
    }

    public int port() {
        return port;
    }

    public List<String> allowedOrigins() {
        return allowedOrigins;
    }
}
```

`List.copyOf`, available since Java 10, creates a list that cannot be modified via the returned reference and disallows `null` elements. On older baselines, you can make a defensive copy and wrap it with `Collections.unmodifiableList`. If elements inside are also mutable, consider deep copying or using immutable element types.

Immutable objects reduce synchronization needs for reading state after publication, though object references and lifecycles still require proper management.

## 10. Constructors and Java Memory Model Rules

### 10.1. Happens-Before Is the Foundation of Visibility

The JMM does not require every thread to observe every write immediately in source-code order. It defines relationships such as program order, monitor lock/unlock, volatile read/write, thread start/join, and memory consistency effects of concurrency libraries.

Key relationships:

| Relationship | Meaning |
|---|---|
| Program order | Within a single thread, an earlier action happens-before a later action in program order |
| Monitor unlock -> lock | An unlock on a monitor happens-before a subsequent lock on the same monitor |
| Volatile write -> volatile read | A volatile write happens-before a corresponding volatile read that observes that value |
| `Thread.start()` | Actions prior to `start` happen-before actions in the new thread |
| Thread termination -> successful `join()` | All actions in a thread happen-before another thread successfully returns from `join()` |
| Executor submission | Actions prior to task submission happen-before the task begins execution per memory consistency contracts |
| Concurrent collection | Actions prior to inserting an element into a collection happen-before accessing/removing that element per collection contracts |

Without a happens-before relationship, a thread might observe a reference without observing fields in the order the author intended. This is why a regular static field should not be used to publish objects across multiple threads.

### 10.2. Publication and Mutation Are Separate Concerns

Suppose an object is safely published via `volatile`:

```java
private static volatile MutableConfig current;
```

Reading threads will observe state established prior to the corresponding volatile write. However, if thread A continues mutating `current.timeout` while thread B reads that field without synchronization, a data race still exists.

Safe publication solves observability of initial state. Thread safety of subsequent mutations must be designed separately: immutable replacement, volatile fields for single values, locks, atomic variables, or suitable concurrent structures.

### 10.3. Constructors Are Not Transaction Boundaries

Constructors can throw exceptions, yet side effects outside the heap do not automatically roll back. If a constructor writes to a database, creates files, sends network requests, or registers with external systems, a subsequent failure can leave partial state behind.

Prefer:

1. Validating and normalizing inputs before performing side effects.
2. Creating the object in a consistent internal state.
3. Performing activation/registration after the constructor via a factory or lifecycle method.
4. Using transactions or compensation for side effects that must be undone.
5. Publishing the object only after construction and activation have reached a valid state.

## 11. Practice Observing Constructors and Publication

### 11.1. Observing Constructor Order

Create a file `InitializationOrder.java`:

```java
class Parent {
    Parent() {
        System.out.println("Parent constructor");
    }
}

class Child extends Parent {
    private int value = printAndReturn();

    {
        System.out.println("Child initializer block");
    }

    Child() {
        System.out.println("Child constructor");
    }

    private int printAndReturn() {
        System.out.println("Child field initializer");
        return 42;
    }
}

public class InitializationOrder {
    public static void main(String[] args) {
        new Child();
    }
}
```

Compile and run:

```bash
javac InitializationOrder.java
java InitializationOrder
```

Output:

```text
Parent constructor
Child field initializer
Child initializer block
Child constructor
```

This experiment demonstrates that the superclass constructor executes before the subclass's field initializers and initializer blocks.

### 11.2. Inspecting Bytecode

Use `javap` to inspect constructor calls:

```bash
javap -c -v InitializationOrder
```

Look for `new`, `dup`, and `invokespecial`. In the subclass constructor, look for the call to `Parent.<init>` before instructions setting `Child`'s fields.

### 11.3. Comparing Unsynchronized and Synchronized Publication

A data race test is not guaranteed to reproduce a failure on every run. The following example illustrates a flawed publication design:

```java
final class SharedState {
    static SharedState shared;
    int value;

    SharedState() {
        shared = this;
        value = 42;
    }
}
```

Another thread reading `SharedState.shared` without synchronization may fail to observe the expected state. Do not run a test that "always prints 42" and conclude the code is safe; the JMM permits multiple observable outcomes when a data race exists.

Fix using a `volatile` reference and publishing after the constructor finishes:

```java
final class SharedState {
    final int value;

    SharedState(int value) {
        this.value = value;
    }
}

final class SharedStateHolder {
    private static volatile SharedState shared;

    static void publish() {
        SharedState state = new SharedState(42);
        shared = state;
    }

    static SharedState read() {
        return shared;
    }
}
```

In real applications, determine when readers are permitted to run and handle the case where `read()` returns `null` before the first publication.

## 12. Common Bugs and How to Investigate

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Subclass method sees field as `0` or `null` during parent constructor | Parent constructor called an overridden method before subclass initializers ran | Find virtual calls in constructors; move logic to a post-construction step |
| Another thread sees reference but fields lack expected values | `this` escape or publication lacking happens-before | Check static/shared fields, callbacks, thread starts, `volatile`/locks |
| Constructor throws exception yet file/socket remains open | Resource allocated before constructor failed | Use a factory managing resources and try-with-resources |
| Constructor appears called multiple times through overload chain | Unclear `this(...)` delegation flow or initializers placed in multiple locations | Trace constructor chain; remember instance initializers run only once |
| `final` field not assigned | Constructor does not assign along all normal completion paths | Check conditional branches and constructor delegation |
| Thread starts running before object is ready | Thread started inside constructor or `this` passed out | Separate `create` and `start`; publish after constructor |
| More objects allocated than expected in profiler | Allocation depends on workload/JIT, or object actually escapes | Use JFR allocation events or a profiler; do not just count `new` |
| Constructor output differs from expected order | Confusing field initializers, initializer blocks, and superclass constructors | Compare source order in each class and the constructor chain |

## 13. Design Principles for Constructors and Publication

- Keep constructors short, readable, and focused on establishing invariants.
- Validate parameters before assigning state or performing side effects.
- Prefer `final` fields for state that does not change after construction.
- Avoid invoking overridable methods from constructors.
- Do not publish `this`, register callbacks, or start threads before the constructor completes.
- Move complex I/O and resource ownership into factories or lifecycle methods with clear closing rules.
- Use `volatile`, `synchronized`, thread start, executors, or concurrent collections to establish proper publication.
- Distinguish safe publication of initial state from thread safety of subsequent mutations.
- Do not rely on object layout, TLABs, or whether allocation occurs as language guarantees.
- When investigating, combine bytecode (`javap`), thread dumps, JFR, and JMM analysis rather than relying on a single execution.

## 14. Key Takeaways

When executing `new`, the JVM allocates the instance, sets fields to default values, invokes constructors along the inheritance chain, runs field initializers and instance initializers in order, and completes the constructor. Class initialization is a separate phase, normally occurring once per class per class loader; instance initialization occurs for every object.

Constructors are where invariants are established, but they should not become places that bootstrap an entire system. Calling overridden methods, registering callbacks, starting threads, or passing `this` outward before a constructor finishes can expose an incomplete object to other code.

After an object is constructed, publication must obey the Java Memory Model. Use immutable objects, `final` fields, and happens-before mechanisms such as `volatile`, `synchronized`, thread start, or concurrent collections to ensure other threads observe the required state. Finally, remember that a failed constructor does not automatically roll back side effects and garbage collection does not replace deterministic resource closing.
