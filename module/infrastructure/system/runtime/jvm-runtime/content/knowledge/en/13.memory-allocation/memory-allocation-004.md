# Default Value Initialization and Data Visibility Guarantees

When Java creates an object or array, its fields and elements receive default values before the program uses them. This rule ensures the program never reads an unassigned instance field as though it contained random data. However, having a default value does not mean that all subsequent changes are automatically visible to other threads.

To understand memory allocation properly, two guarantees must be distinguished:

- **Default initialization:** fields and array components receive type-specific default values before being used.
- **Visibility / safe publication:** when one thread initializes an object and then shares its reference with another thread, an appropriate synchronization relationship is required so the receiving thread observes the initialized state.

The Java Memory Model (JMM) specification defines how reads and writes are observed across threads. The JVM can optimize how data is allocated and stored, but it must preserve these semantic guarantees. This lesson belongs to the **Memory Allocation** chapter of module `RUNTIME_JVM_RUNTIME`, focusing on initialization order, default values, happens-before, and safe object publication.

After this lesson, you will be able to:

- List default values of fields and arrays for each data type.
- Distinguish default-initialized fields from local variables requiring definite assignment.
- Describe the order of object allocation, constructor invocation, field initializers, and static initializers.
- Explain why default initialization does not replace safe publication.
- Identify data races and visibility issues when sharing objects across multiple threads.
- Choose `volatile`, `synchronized`, class initialization, `Thread.start()`, or concurrent utilities to publish data.
- Explain the special guarantee of `final` fields and the risk of `this` escape in constructors.

## 1. Default Values of Fields and Arrays

Java specifies default values by data type. These values apply to instance fields, static fields, and array elements.

| Type | Default value |
|---|---|
| `boolean` | `false` |
| `byte` | `0` |
| `short` | `0` |
| `int` | `0` |
| `long` | `0L` |
| `char` | `\u0000` (null character, numeric value 0) |
| `float` | `0.0f` |
| `double` | `0.0d` |
| Reference types, including class, interface, and array references | `null` |

Example:

```java
class Defaults {
    boolean enabled;
    int count;
    long total;
    char marker;
    String name;
    Object payload;
}

Defaults value = new Defaults();

System.out.println(value.enabled); // false
System.out.println(value.count);   // 0
System.out.println(value.total);   // 0
System.out.println(value.marker == '\u0000'); // true
System.out.println(value.name);    // null
System.out.println(value.payload); // null
```

Array components also receive default values:

```java
int[] numbers = new int[3];
String[] names = new String[2];

System.out.println(numbers[0]); // 0
System.out.println(names[0]);   // null
```

There is no need to write a loop assigning `0` or `null` to every newly created element. The default-value rule already guarantees that initial state.

### 1.1. Default Values Are Not Business Initial Values

Default values are only type-level initial states. They are not necessarily valid application states.

For instance, `balance = 0` may be valid for a new account, whereas `port = 0`, `customerId = 0`, or `config = null` may represent an incomplete configuration. If a field is required to have a value, initialize it explicitly or validate invariants in the constructor.

```java
class ServerConfig {
    private final int port;

    ServerConfig(int port) {
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port: " + port);
        }
        this.port = port;
    }
}
```

Here, `port` cannot be left at its default value `0` in an object successfully constructed via this constructor.

### 1.2. The JVM Guarantees the Value, Not a Specific Physical Write Operation

When describing allocation, we often say the JVM "zeroes memory" before using an object. This is a helpful mental model for the observable effect: fields must have default values. JVMS/JLS specify the results a program is allowed to observe, not that every implementation must perform a physical zero write to every memory cell in every situation.

The JVM can reuse pre-cleaned memory, use TLABs, eliminate allocations, or optimize values as long as Java semantics are preserved. Therefore, state it accurately as **fields have default values per Java rules**, rather than claiming every allocation must invoke a specific `memset` operation.

## 2. Fields and Local Variables Have Different Rules

Object/class fields and array components are default-initialized. Local variables inside methods are not.

```java
class Example {
    int field; // defaults to 0

    void run() {
        int local;
        // System.out.println(local); // compile error
        System.out.println(field);   // valid, prints 0 if unassigned
    }
}
```

The compiler checks **definite assignment**: before every read of a local variable, the compiler must prove that the variable has been assigned on every path that can reach that read.

```java
int result;

if (condition) {
    result = 10;
} else {
    result = 20;
}

System.out.println(result); // valid: both branches assign
```

The following case is invalid:

```java
int result;

if (condition) {
    result = 10;
}

System.out.println(result); // error: condition may be false
```

Definite assignment is a static language/compiler check. It is not a cross-thread synchronization mechanism and does not replace the JMM.

## 3. Instance Initialization Order

When creating an object, Java guarantees that instance fields have default values before the object's constructor body runs. Thereafter, constructors and initializers execute according to inheritance order.

For a simple class, you can picture it as:

1. The JVM allocates storage for the instance in an implementation-dependent way.
2. All instance fields of the object receive default values.
3. The superclass constructor runs; during this, superclass field initializers and instance initializers run in specified order.
4. Once the superclass constructor completes, the subclass's field initializers and instance initializers run in textual order within the class.
5. The remainder of the subclass constructor body executes.

With a multi-level inheritance hierarchy, the process proceeds from the topmost superclass down to the subclass. Invoking a constructor via `this(...)` chains constructors within the same class; that class's instance initializers run only once in the final constructor path that calls `super(...)`.

Example:

```java
class Base {
    Base() {
        System.out.println("Base constructor");
    }
}

class Child extends Base {
    int value = 42;

    {
        System.out.println("Child initializer: " + value);
    }

    Child() {
        System.out.println("Child constructor: " + value);
    }
}
```

Output:

```text
Base constructor
Child initializer: 42
Child constructor: 42
```

The default value of `value` is `0` before `Child`'s initializers run. The field initializer `value = 42` executes after `Base`'s constructor completes and before `Child`'s constructor body.

### 3.1. Calling Overridable Methods from a Superclass Constructor

A common design bug is a superclass constructor calling a method that subclasses can override. When the overridden method runs, the subclass's field initializers may not have executed yet.

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    int value = 42;

    @Override
    void printState() {
        System.out.println(value);
    }
}

new Child();
```

The call inside `Base()` dispatches to `Child.printState()`, but at that moment `Child.value` still holds its default value `0`. `Child`'s field initializer `= 42` has not run yet.

Avoid calling overridable methods from constructors. If complex initialization logic is needed, use a factory or an explicit initialization method after the object is fully constructed.

## 4. Static Field and Class Initialization Order

Static fields also receive default values before static initializers run. Class initialization then executes static field initializers and static initializer blocks in textual order.

```java
class RuntimeSettings {
    static int retries = 3;
    static String mode;

    static {
        mode = "production";
    }
}
```

Conceptually:

1. During the preparation phase of linking, static fields receive default values (`retries = 0`, `mode = null`). A static field with a `ConstantValue` attribute in the class file—typically a compile-time constant variable—is assigned its constant value per preparation rules.
2. When the class is initialized, remaining static field initializers and static initializer blocks run in textual order.
3. After initialization completes successfully, subsequent active uses observe the initialized state under JMM rules.

Class initialization is synchronized by the JVM. One thread performs initialization; other threads needing to use the class wait for that process to complete per specification rules. Successful completion of class initialization establishes a happens-before relationship with subsequent uses of the class.

### 4.1. Active Uses That Can Trigger Initialization

Situations that typically trigger class initialization include:

- Creating an instance via `new`.
- Invoking a static method of the class.
- Reading or writing a static field that is not a constant variable under active-use rules.
- Certain reflection operations or APIs that require initializing the class.

Merely referencing a class to obtain metadata does not necessarily run static initializers. For example, `Class.forName(name, false, loader)` requests loading the class without initializing it.

A `static final` primitive or `String` that is a compile-time constant variable may be inlined by the compiler into the using class. Reading the inlined value does not necessarily trigger initialization of the class declaring that constant. Therefore, do not use reading a constant to test when a static initializer runs.

### 4.2. Static Initialization and Errors

If a static initializer throws an exception that is not an `Error`, the first initialization attempt usually surfaces as `ExceptionInInitializerError`. The JVM records that class initialization failed; subsequent active uses may receive `NoClassDefFoundError` with a message like `Could not initialize class ...`.

This means static initializers should be simple and predictable. Avoid placing environment-dependent operations such as opening network connections, reading secrets, or performing complex I/O in static blocks when possible. Move them to an application startup step with clear error handling.

## 5. What Does Default Initialization Guarantee in the JMM?

The JMM specifies that default initialization of an object happens before the first action of every thread; in JMM terminology, default initialization synchronizes-with the first action in every thread. You can think of this as ensuring that field/array default values cannot be observed by another thread as uninitialized garbage data.

However, that guarantee applies only to **default initialization**. It does not automatically publish values written later by constructors or assignments to all threads.

Example:

```java
class Settings {
    int port;
    String host;

    Settings() {
        port = 8080;
        host = "api.internal";
    }
}
```

When the object is allocated, `port` starts as `0` and `host` starts as `null`. The constructor writes `8080` and `"api.internal"`. If another thread obtains the reference through a shared variable without proper synchronization, the JMM does not guarantee that thread will observe all constructor writes in the intended state.

Distinguish:

| Guarantee | What is guaranteed |
|---|---|
| Default initialization | Fields/array components start with type-specific default values. |
| Safe publication | The receiving thread has an appropriate happens-before relationship with the initialization writes to be published. |
| Thread safety after publication | Subsequent mutations are coordinated to avoid data races or inconsistent states. |

These three concerns are related, not interchangeable.

## 6. Data Races and Visibility Failures

A data race occurs when two threads access the same variable, at least one access is a write, the accesses are not ordered by happens-before, and they are not protected by appropriate synchronization under the JMM.

Example of unsafe publication:

```java
class Config {
    int port;
    String host;

    Config() {
        port = 8080;
        host = "api.internal";
    }
}

class UnsafePublication {
    static Config shared;

    static void publish() {
        shared = new Config();
    }

    static void read() {
        Config current = shared;
        if (current != null) {
            System.out.println(current.port + " " + current.host);
        }
    }
}
```

If `publish()` and `read()` run on two threads without synchronization, there is a data race on `shared`. The reading thread might not see the new reference; and even if it sees the reference, regular fields might not be observed in the state the programmer expects. There is no guarantee that the output will always be `8080 api.internal`.

Key points:

- Reads/writes of references or certain primitive types may be atomic under Java rules, but atomicity does not imply visibility.
- A write may not be observed by another thread on time if happens-before is missing.
- The compiler and CPU may reorder operations within the limits permitted by the JMM.
- A program running correctly in one test run does not prove it is free of data races.

## 7. Happens-Before: Foundation of Safe Publication

Happens-before is an ordering relationship in the JMM. If action A happens-before action B, the effects of A are guaranteed to be observable under memory rules at B.

Several key relationships:

| Mechanism | Happens-before relationship |
|---|---|
| `volatile` | A write to a volatile field happens-before every subsequent read of the same field in the synchronization order. |
| `synchronized` | Unlocking a monitor happens-before every subsequent lock on the same monitor. |
| `Thread.start()` | Actions before calling `start()` happen-before actions in the newly started thread. |
| `Thread.join()` | Actions in a thread happen-before another thread successfully returns from `join()` on that thread. |
| Class initialization | Completion of class initialization happens-before subsequent active uses per JLS rules. |
| Concurrent utilities | APIs such as `BlockingQueue`, `ConcurrentHashMap`, and `Future` have documented memory consistency effects. |

Visualization:

```mermaid
flowchart LR
    subgraph Writer[Writer thread]
        A[Initialize object]
        B[Set fields]
        C[Write reference to volatile]
        A --> B --> C
    end
    subgraph Reader[Reader thread]
        D[Read same volatile]
        E[Read object fields]
        D --> E
    end
    C -. happens-before .-> D
```

When the writer thread performs a volatile write and the reader thread subsequently reads the same volatile field, the writes prior to the volatile write are published to the reads following the volatile read. That is why a volatile reference can be used for safe publication.

## 8. Ways to Safely Publish Objects

No single mechanism fits every situation. Choose synchronization based on object lifecycle and how threads exchange data.

### 8.1. Using a `volatile` Reference

```java
class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class VolatilePublication {
    private static volatile Config shared;

    static void publish() {
        shared = new Config(8080, "api.internal");
    }

    static Config read() {
        return shared;
    }
}
```

The writer thread completes constructing `Config` before writing the reference to the volatile field. Threads reading the reference from the same volatile field will observe the prior initialization writes.

`volatile` suits publishing/replacing a single reference or simple state. It does not make all operations on a mutable object thread-safe. If multiple threads mutate `Config` or its child objects after publication, synchronization, immutability, or concurrent data structures are still required.

### 8.2. Using `synchronized`

```java
class SynchronizedPublication {
    private static Config shared;

    static synchronized void publish(Config value) {
        shared = value;
    }

    static synchronized Config read() {
        return shared;
    }
}
```

Both writer and reader use the same class monitor. Unlocking after writing happens-before the reader's subsequent lock on the same monitor.

If using instance synchronized methods or blocks, ensure both sides actually lock on the exact same object monitor. Locking two different objects does not establish the desired happens-before relationship.

### 8.3. Publishing via Static Initialization

Class initialization is synchronized by the JVM. A common holder idiom:

```java
class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
```

`Holder` is initialized only when `instance()` first accesses `Holder.INSTANCE`. The JVM guarantees initialization completes before threads proceed with active use of the class; thus the instance is safely published without writing manual locks for this initialization.

### 8.4. Publishing via `Thread.start()`

Actions performed before `Thread.start()` happen-before actions in the new thread.

```java
Config config = new Config(8080, "api.internal");

Thread worker = new Thread(() -> {
    System.out.println(config.port + " " + config.host);
});

worker.start();
```

If the object is completely initialized before calling `start()` and the reference is passed to the new thread, that thread can observe the initialization writes prior to `start()` via happens-before.

### 8.5. Publishing via Concurrent Utilities

Constructs in `java.util.concurrent` define memory consistency effects. For example, actions prior to placing an object into a `BlockingQueue` happen-before taking/receiving that object on another thread per the API contract.

```java
BlockingQueue<Config> queue = new LinkedBlockingQueue<>();

// Writer thread
queue.put(new Config(8080, "api.internal"));

// Reader thread
Config config = queue.take();
System.out.println(config.port);
```

Similarly, executors, `Future`, concurrent collections, and other concurrency APIs have documented publication rules. Rely on the API's memory consistency contract rather than assuming every collection is thread-safe.

## 9. `final` Fields and Properly Constructed Objects

The JMM grants special guarantees to `final` fields. If a constructor finishes without letting `this` escape during construction, another thread observing the object can rely on the initialization safety guarantee for `final` fields.

```java
final class ImmutableConfig {
    private final int port;
    private final String host;

    ImmutableConfig(int port, String host) {
        this.port = port;
        this.host = host;
    }

    int port() {
        return port;
    }

    String host() {
        return host;
    }
}
```

The `final` fields are assigned in the constructor and the object does not suffer `this` escape. This is a strong foundation for immutable objects.

However:

- `final` does not replace safe publication rules for non-final fields.
- A `final` reference does not make the referenced object immutable.
- Mutations occurring after the constructor still require synchronization if shared across threads.
- The special guarantee of `final` fields cannot save an object if the constructor lets `this` escape before completing.

Example of a `final` reference to a mutable object:

```java
final class Registry {
    final Map<String, String> values = new HashMap<>();
}
```

The `values` reference cannot be reassigned after the constructor, but the contents of the `HashMap` can still be modified. Multiple threads mutating the map without synchronization can still cause a data race.

## 10. Avoiding `this` Escape in Constructors

`this` escape happens when an object's reference is exposed externally before its constructor completes. Another thread or callback may access the object while field initializers and the constructor body have not finished running.

Dangerous example:

```java
class Listener {
    Listener(EventBus bus) {
        bus.register(this);
        // Constructor still has work to do.
    }

    void onEvent(Event event) {
        // Might be called before the object is fully constructed.
    }
}
```

If `EventBus` dispatches an event immediately upon registration, a callback can invoke a method on the partially initialized object. Similarly, starting a thread via `new Thread(this::run).start()` inside a constructor can let the object escape before the constructor finishes.

Common forms of `this` escape:

- Registering a listener/callback with `this` inside a constructor.
- Storing `this` into a static field or global cache.
- Starting a thread/task referencing `this` before the constructor finishes.
- Calling an overridable method from a superclass constructor.
- Passing `this` into external code without controlling when callbacks can execute.

How to handle it:

1. Keep constructors focused on setting up internal state.
2. Complete construction before registering listeners or inserting the object into a registry.
3. Use a factory method to create the object first and only then publish/subscribe.
4. Prefer immutable objects with `final` fields.
5. Never call overridable methods in a constructor if the method can observe subclass state.

Safer example:

```java
Listener listener = new Listener();
bus.register(listener); // After constructor completes
```

## 11. Safe Publication Does Not Automatically Make Subsequent Mutations Safe

Suppose an object is published through a `volatile` reference. The receiving thread will see fields written before the volatile write. However, if a writer subsequently modifies a plain field while a reader reads concurrently, a data race can still occur.

```java
class MutableConfig {
    int timeout;
}

static volatile MutableConfig shared;

// Writer 1
shared = new MutableConfig();

// Writer 2 later
shared.timeout = 30;

// Another reader
int timeout = shared.timeout;
```

`volatile` on the `shared` reference does not make `timeout` volatile. Writing `timeout` after publication needs its own synchronization mechanism if concurrent access exists.

Options:

- Use immutable objects and replace the entire reference via `volatile` when updates are needed.
- Use `volatile` on individual fields if the semantics fit.
- Protect reads and writes with the same monitor.
- Use `AtomicInteger`, `AtomicReference`, or concurrent collections when appropriate.
- Use message passing via queues/executors so threads do not concurrently mutate shared state.

## 12. Observing and Verifying Visibility

Visibility bugs are often difficult to reproduce. A test running thousands of iterations does not prove a program is correct under the JMM; CPU, JIT, OS, and load can prevent the bug from manifesting in that run.

### 12.1. Using Controlled Stress Tests

You can write tests running tight writer/reader loops to look for anomalies. Keep in mind:

- A bug failing to appear does not mean no data race exists.
- Enabling/disabling JIT or switching CPUs is not a proper fix.
- `Thread.sleep()` does not create happens-before.
- Calling `System.gc()` does not create a visibility relationship between two threads.
- `println()` can alter timing and mask races; never use logging as synchronization.

### 12.2. Using jcstress

OpenJDK `jcstress` is a harness for concurrency/JMM testing. It executes many execution variants to test whether observed outcomes are valid under the memory model.

A `jcstress` test can model a writer publishing an object and a reader reading fields. Outcomes are categorized into expected, acceptable, and forbidden states. This tool is useful when testing concurrency libraries or code with strict memory-ordering requirements.

### 12.3. Role of Thread Dumps, JFR, and Debuggers

- **Thread dumps** show thread stacks and states at snapshot time; they do not prove a write was observed by another thread.
- **JFR** can reveal thread scheduling, lock contention, parking, and runtime events; it does not replace JMM proofs.
- **Debuggers** can alter timing and optimizations; local variables may not display accurately when JIT-optimized.
- **GC logs/heap dumps** help investigate lifecycle and reachability, but do not directly explain field visibility across two threads.

When suspecting a visibility bug, read the code to look for happens-before relationships first, then use appropriate tools to help reproduce and observe.

## 13. Hands-On Exercise: Publishing an Object to Another Thread

The goal is to distinguish default initialization, constructor writes, and safe publication.

### Step 1: Create an Object with Default Fields

```java
class Sample {
    int number;
    boolean ready;
    String label;
}

Sample sample = new Sample();
System.out.println(sample.number); // 0
System.out.println(sample.ready);  // false
System.out.println(sample.label);  // null
```

Record the default values. Try creating `int[]` and `String[]` to confirm array components are also initialized.

### Step 2: Check Local Variables

Declare a local `int value;` and read it before assigning. Observe the compile error. Assign a value on every control-flow branch and recompile.

### Step 3: Publish via `volatile`

```java
class PublishedState {
    final int id;
    int amount;

    PublishedState(int id, int amount) {
        this.id = id;
        this.amount = amount;
    }
}

public class PublicationDemo {
    private static volatile PublishedState shared;

    public static void main(String[] args) throws InterruptedException {
        Thread writer = new Thread(() -> {
            shared = new PublishedState(7, 100);
        });

        Thread reader = new Thread(() -> {
            PublishedState current;
            while ((current = shared) == null) {
                Thread.onSpinWait();
            }
            System.out.println(current.id + " " + current.amount);
        });

        reader.start();
        writer.start();
        writer.join();
        reader.join();
    }
}
```

The volatile write/read establishes a happens-before relationship. The reader will observe the published reference and the fields written in the constructor prior to that write.

### Step 4: Try Removing `volatile`

Change `shared` to a regular field and run again. The test may still print the expected output across many runs; that does not prove the code is correct. Under the JMM, the writer and reader have a data race on `shared`, so the program has no visibility guarantee.

Do not use a test "failing to reproduce the bug" to conclude that omitting `volatile` is safe.

### Step 5: Test `this` Escape

Create a class that registers `this` with a callback inside its constructor, and allow the callback to execute immediately. Compare with creating the object first and registering the callback afterward. Identify which fields the callback can observe before the constructor finishes.

### Observation Table

| Experiment | Primary guarantee | What to observe |
|---|---|---|
| Newly created field/array | Default values | `0`, `false`, `null`, `\u0000` by type. |
| Unassigned local variable | No default initialization | Compiler rejects read before definite assignment. |
| Sharing via plain field | No publication guarantee | Data race present; results not guaranteed. |
| Sharing via volatile reference | Volatile write/read creates happens-before | Reader sees state initialized before volatile write. |
| Sharing via same monitor | Unlock/lock creates happens-before | Reader entering same monitor observes writes before unlock. |
| `this` escape in constructor | Incomplete object | Callback/thread may observe incomplete state. |

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Newly created fields contain random values if unassigned. | Instance/static fields and array components receive type-specific default values. |
| Local variables also get default values automatically. | Locals require definite assignment before reading; the compiler enforces this. |
| The JVM must always physically write zeros to every memory cell. | Java guarantees the observable values; implementations may optimize how this is achieved. |
| Default initialization guarantees constructor writes are always visible to other threads. | Default values have their own guarantee; subsequent writes require safe publication/happens-before. |
| Reference reads/writes are atomic, so sharing a reference is safe. | Atomicity does not replace visibility and ordering; a data race can still occur. |
| `Thread.sleep()` makes data published. | Sleep does not establish happens-before. |
| A `final` reference makes the target object immutable. | `final` only prevents reassigning the reference; the referenced object can still be mutable. |
| A `volatile` reference makes every field inside the object volatile. | `volatile` protects publication through that reference; subsequent mutations need separate synchronization. |
| Once a constructor runs, `this` escape is impossible. | A constructor can register `this`, start threads, or invoke callbacks before completing. |
| A static initializer is simply code that runs when a class is loaded. | Initialization happens upon active use per rules; loading/linking does not imply initialization. |
| If a test sees no stale values, the code has no data race. | Races might not manifest during tests; analyze happens-before and use specialized tools when needed. |

## 15. Checklist When Designing Shared Objects

Before publishing an object to other threads, check:

1. Have all required fields been assigned and invariants checked inside the constructor?
2. Does the constructor let `this` escape via listeners, threads, static fields, or callbacks?
3. Through which mechanism is the reference published: `volatile`, monitor, class initialization, thread start, or a concurrent utility?
4. Does the reader use the matching mechanism that establishes happens-before?
5. Is the object immutable? If mutable, how are post-publication reads and writes protected?
6. Are child objects in the graph published and synchronized under the same contract?
7. If using `final`, are `final` fields assigned in the constructor and is the object properly constructed?
8. Are there appropriate concurrency tests, and are conclusions grounded in the JMM rather than a single run's output?

## 16. Self-Check

**Scenario 1:** An `int count` field is not assigned in the constructor. What initial value is observed?

**Hint:** `0`, because instance fields receive default values before the constructor body runs.

**Scenario 2:** A local variable `int count;` is read before assignment. Why does the compiler reject it?

**Hint:** Local variables require definite assignment on every path reaching the read; they do not have default initialization like fields.

**Scenario 3:** Thread A creates an object and assigns it to a plain static field; Thread B reads that field. Why is B not guaranteed to see constructor writes?

**Hint:** There is no happens-before relationship between publication and read; there is a data race on the reference.

**Scenario 4:** What does replacing the shared field with `volatile` achieve?

**Hint:** A volatile write/read of the same field establishes a happens-before relationship, publishing initialization writes prior to the write to the reader after the read.

**Scenario 5:** A constructor registers `this` with an event bus before assigning field `state`. What is the risk?

**Hint:** A callback may execute before the constructor completes and observe the object in an incomplete state.

**Scenario 6:** A class has a `final Map` field. Is it safe for multiple threads to write into the map concurrently?

**Hint:** Not automatically. `final` protects reassigning the reference and provides initialization safety; the map's contents remain mutable and need synchronization.

**Scenario 7:** `Thread.sleep(100)` is called between writer and reader. Does it create happens-before?

**Hint:** No. Sleep only affects scheduling; it is not a memory synchronization mechanism.

## Conclusion

Java guarantees that instance fields, static fields, and array components have default values before being used; local variables must be explicitly assigned before being read. After a constructor writes business values, whether other threads observe those writes depends on happens-before relationships and how the object is published. Use `volatile`, a shared monitor, class initialization, thread lifecycle boundaries, or concurrent utilities for safe publication; favor immutable objects and avoid `this` escape. Default initialization makes the initial state deterministic, while the JMM governs how state is shared and observed across threads.
