# Avoiding Letting `this` Escape When an Object Is Incomplete

While a Java object is being created, its fields may still hold default values such as `null`, `0`, or `false`, or the steps establishing the class's invariants may not yet be complete. If a constructor exposes the `this` reference externally too early, another object or another thread can access the object in an unfinished state. This bug is called *this escape*.

`this` escape often happens when a constructor registers a callback, puts the object into a shared registry, starts a thread, submits a task to an executor, or calls an external method passing `this` as an argument. The fact that the object has had memory allocated or some fields already have values does not mean initialization is complete.

Java 25 standardized Flexible Constructor Bodies (JEP 513), allowing certain operations before a `super(...)` or `this(...)` invocation while still strictly restricting access to the object being created. This mechanism helps validate parameters and prepare data safely before constructing the superclass. It does not automatically prevent all cases of `this` escape occurring after the superclass constructor call; developers must still control when the object is published.

## 1. What Is `this` Escape?

Inside a constructor, `this` refers to the object currently being initialized. This reference escapes when it is exposed outside the current initialization scope before the constructor completes. From that point onward, external code can retain the reference and invoke methods on the object, even if the constructor later throws an exception.

Simple example:

```java
final class Service {
    static Service current;

    private String name;
    private boolean ready;

    Service(String name) {
        current = this;       // Exposes this externally too early.
        this.name = name;
        this.ready = true;
    }
}
```

Another thread could read `Service.current` after the first assignment runs but before `name` and `ready` are set. That thread could observe `name == null` or `ready == false` even though the constructor is still running.

Declaring `current` as `volatile` does not fix this incorrect ordering. Writing a reference to a `volatile` field only establishes visibility for operations that happened before that write. The assignments to `name` and `ready` after the write are not guaranteed to be visible to threads reading the reference. The proper way is to finish initialization first, and only then publish the reference via a mechanism that guarantees thread safety.

`this` escape can also occur without assigning directly to a static variable. Any external API that retains a received reference can cause the object to escape.

## 2. Common Ways `this` Escapes

### Registering listeners or callbacks in a constructor

This is a common bug in event systems, user interfaces, observers, and notification handlers:

```java
import java.util.Objects;

interface EventBus {
    void subscribe(Runnable callback);
}

final class Subscriber {
    private final String name;
    private String state;

    Subscriber(EventBus bus, String name) {
        bus.subscribe(this::onEvent); // The callback holds a reference to this.
        this.name = Objects.requireNonNull(name);
        this.state = "READY";
    }

    private void onEvent() {
        System.out.println(name + ": " + state);
    }
}
```

The method reference `this::onEvent` retains a reference to the current object. If `EventBus` fires an event immediately during subscription or another thread fires an event before the constructor finishes, `onEvent()` can read `name` or `state` while they are still unset.

Even if the current API only stores the callback and does not invoke it immediately, registering it still causes the object to escape. A later implementation change could cause the callback to be invoked concurrently with initialization.

### Starting threads or submitting tasks

```java
import java.util.Objects;
import java.util.concurrent.ExecutorService;

final class Worker {
    private final String taskName;
    private boolean initialized;

    Worker(ExecutorService executor, String taskName) {
        executor.execute(this::runTask); // Task could run immediately.
        this.taskName = Objects.requireNonNull(taskName);
        this.initialized = true;
    }

    private void runTask() {
        if (!initialized) {
            throw new IllegalStateException("Worker is not ready");
        }
        System.out.println("Running: " + taskName);
    }
}
```

`this::runTask` passes a reference to the object to the executor. A thread pool can begin running the task before the constructor finishes, causing the method to read uninitialized state. Directly creating `new Thread(this::runTask).start()` in a constructor has the same problem.

### Putting the object into a registry or shared structure

Calls such as `Registry.register(this)`, `Cache.put(key, this)`, or `Application.setCurrent(this)` can all publish the object. If the API keeps the reference or provides it to another thread, the object has escaped initialization.

### Creating an inner class and exposing it

A non-static inner class holds an implicit reference to the enclosing object. If a constructor creates an inner class and passes it to an external component, the reference to the outer `this` can also escape.

```java
import java.util.concurrent.ExecutorService;

final class Controller {
    private String state;

    Controller(ExecutorService executor) {
        executor.execute(new Runnable() {
            @Override
            public void run() {
                System.out.println(state);
            }
        });
        state = "READY";
    }
}
```

The anonymous inner class here holds a reference to `Controller.this`. Using a lambda or method reference does not make the problem disappear if the callback is still stored or executed before the constructor finishes.

## 3. Completing the Constructor Before Registering Callbacks

A clear approach is to let the constructor only establish internal state. Callback registration is moved to a factory method, which runs after the `new` expression has returned a fully initialized object.

```java
import java.util.Objects;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.List;

final class EventBus {
    private final List<Runnable> listeners = new CopyOnWriteArrayList<>();

    void subscribe(Runnable listener) {
        listeners.add(Objects.requireNonNull(listener));
    }

    void publish() {
        for (Runnable listener : listeners) {
            listener.run();
        }
    }
}

final class Subscriber {
    private final String name;
    private final EventBus bus;
    private String state;

    private Subscriber(EventBus bus, String name) {
        this.bus = Objects.requireNonNull(bus);
        this.name = Objects.requireNonNull(name);
        this.state = "READY";
    }

    static Subscriber create(EventBus bus, String name) {
        Subscriber subscriber = new Subscriber(bus, name);
        bus.subscribe(subscriber::onEvent);
        return subscriber;
    }

    private void onEvent() {
        System.out.println(name + ": " + state);
    }
}
```

`new Subscriber(...)` completes before `create()` calls `bus.subscribe(...)`. The callback is registered only when `name`, `bus`, and `state` already have values. `CopyOnWriteArrayList` also provides visibility guarantees between adding a listener and accessing listeners per its API contract; if using a different registry, verify its synchronization and safe publication mechanisms.

A factory method is especially useful when initialization requires multiple steps: creating the object, checking configuration, registering listeners, and returning the result to the caller. If registration fails, the factory can handle the error or clean up resources before returning.

## 4. Using a `start()` Method to Separate Initialization and Activation

For a worker, scheduler, or service that needs to start asynchronous processing, separate the two phases: the constructor sets up data; `start()` submits the task to the executor.

```java
import java.util.Objects;
import java.util.concurrent.ExecutorService;

final class ReportWorker {
    private final ExecutorService executor;
    private final String reportName;

    ReportWorker(ExecutorService executor, String reportName) {
        this.executor = Objects.requireNonNull(executor);
        this.reportName = Objects.requireNonNull(reportName);
    }

    void start() {
        executor.execute(this::generateReport);
    }

    private void generateReport() {
        System.out.println("Generating report: " + reportName);
    }
}

class Application {
    public static void main(String[] args) {
        ExecutorService executor = java.util.concurrent.Executors.newSingleThreadExecutor();
        try {
            ReportWorker worker = new ReportWorker(executor, "Monthly Revenue");
            worker.start();
        } finally {
            executor.shutdown();
        }
    }
}
```

Here `worker.start()` is called only after the constructor returns. `ExecutorService` specifies that actions in a thread prior to submitting a task happen-before actions taken by that task. Therefore, state established before `execute()` is visible to the task. In a real application, manage the executor lifecycle appropriately for the whole application; the example above only illustrates when the worker starts.

Do not call `start()` from the constructor. If the startup method is invoked automatically before the constructor ends, splitting the method name yields no benefit.

## 5. Flexible Constructor Bodies: Restricting Object Access Before `super(...)`

In stable Java prior to Java 25, explicit `super(...)` or `this(...)` constructor invocations had to appear at the beginning of a constructor. Java 22, 23, and 24 successively provided previews of Flexible Constructor Bodies; starting in Java 25, this feature became official. It allows placing certain statements before that call. The statements before the call form the *prologue*; the statements after the call form the *epilogue*.

The prologue and the arguments of the constructor invocation lie in the *early construction context*. In this region, source code cannot access the object being created: it cannot read instance fields, call instance methods, use `this` to pass the object out, or access `super` members. This rule prevents using the object before the superclass constructor finishes running.

Valid example: validating parameters and preparing values to pass to the superclass.

```java
import java.math.BigInteger;
import java.util.Objects;

public final class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(String value) {
        String normalized = Objects.requireNonNull(value).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Value must not be blank");
        }
        super(normalized);
    }
}
```

The operations above use only parameters and local variables. If the data is invalid, the constructor throws an exception before the `BigInteger` constructor is invoked.

Trying to pass `this` out in the prologue is invalid:

```java
class Parent { }

interface Registry {
    void register(Object value);
}

class Child extends Parent {
    Child(Registry registry) {
        registry.register(this); // Compilation error: early construction context cannot use this.
        super();
    }
}
```

There is one narrow exception: the prologue can directly assign an instance field declared in the current class itself if the field has no initializer. Reading that field's value before `super(...)` is disallowed.

```java
import java.util.Objects;

class Parent {
    Parent() {
        describe();
    }

    void describe() {
        System.out.println("Parent");
    }
}

final class Child extends Parent {
    private final String label;

    Child(String label) {
        this.label = Objects.requireNonNull(label); // Assigning a field without an initializer.
        super();
    }

    @Override
    void describe() {
        System.out.println(label);
    }
}
```

In the example, `Parent()` invokes `describe()` via dynamic dispatch. If `Child` only assigned `label` after `super()`, the overridden version could see `null`. Java 25 allows assigning the `label` field without an initializer in the prologue to avoid this specific case.

However, calling an overridable method from a constructor remains an error-prone design. If you control the superclass, avoid calling overridden methods in the constructor; you can use `private` or `final` methods, or move that operation to a later initialization step. Assigning a field in the prologue is a useful workaround when needing compatibility with a superclass you cannot change, not a reason to deliberately invoke callbacks on an object under construction.

### Flexible Constructor Bodies Do Not Replace Rules Against `this` Escape

The restrictions of the early construction context only protect the phase before the `super(...)` or `this(...)` call. After that call completes, the epilogue can still access `this`; therefore, a developer can still accidentally register a callback or publish the object too early.

The following example still carries risk even though it uses valid constructor syntax:

```java
import java.util.Objects;

interface EventBus {
    void subscribe(Runnable callback);
}

class Listener extends BaseListener {
    private String topic;

    Listener(EventBus bus, String topic) {
        super();
        bus.subscribe(this::onEvent); // Still causes this escape.
        this.topic = Objects.requireNonNull(topic);
    }

    private void onEvent() {
        System.out.println(topic);
    }
}

class BaseListener {
    BaseListener() { }
}
```

Flexible Constructor Bodies do not check that the constructor has completed all invariants before `this` is passed to an external API. Use a factory method or `start()` as in the previous sections to control when publication occurs.

## 6. A Related Risk: Calling Overridable Methods from a Constructor

`this` does not have to be stored in a registry for an object to be at risk. A superclass constructor can call an instance method overridden by a subclass. Java still performs dynamic dispatch to the subclass version even when the subclass's field initializers have not yet run.

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Derived extends Base {
    private final int limit = 42;

    @Override
    void printState() {
        System.out.println(limit);
    }
}

class Demo {
    public static void main(String[] args) {
        new Derived();
    }
}
```

When `Base()` runs, `Derived.limit` has not yet been initialized by its field initializer, so the overridden method can print `0`. Only after the constructor completes does the field hold the value `42`.

Flexible Constructor Bodies allow assigning a field without an initializer before `super()`, as in the `Child` example above. Even so, the safer design remains not calling overridable methods from constructors. An overridden method could access many other unset fields, invoke callbacks, or leak a reference externally.

## 7. Checklist When Writing Constructors

- Only validate parameters and compute data from parameters before `super(...)` or `this(...)`.
- Do not pass `this` to a registry, listener, callback, executor, or external object in a constructor.
- Do not start threads or submit tasks that can access the object before the constructor ends.
- Do not call overridable methods from a constructor.
- Finalize all fields and invariants before registering listeners or publishing the object.
- If asynchronous activation is needed, provide a `start()` or factory method to execute after object creation.
- After completing the constructor, use an appropriate safe publication mechanism such as `volatile`, `synchronized`, a concurrent collection, or `ExecutorService`; this mechanism must enclose the actual publication operation after initialization.
- Do not rely on `final` fields to legitimize publishing an object before the constructor completes.

## 8. Feature Status by Java Version

Flexible Constructor Bodies passed through the following milestones:

| Version | JEP | Status |
| --- | --- | --- |
| Java 22 | JEP 447 | First preview, initially named *Statements before super(...)* |
| Java 23 | JEP 482 | Second preview, renamed *Flexible Constructor Bodies* |
| Java 24 | JEP 492 | Third preview |
| Java 25 | JEP 513 | Official, no longer requires enabling preview |
| Java 26 | — | Continues to be supported as a stable feature |

On JDK 25 and later, Flexible Constructor Bodies can be used without `--enable-preview`. If a project still compiles with a language level lower than Java 25, this syntax is not enabled merely because the developer machine has a newer JDK installed; set a source/release level matching the features the project is permitted to use.

## References

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — official version of the feature in Java 25.
- [Oracle Java 26 Language Guide: Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html) — prologue, epilogue, early construction context, and examples of assigning fields before `super(...)`.
- [Java Language Specification 26, §8.8 — Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.8) — constructor rules and early construction context.
- [Java Language Specification 26, §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.5) — execution order of constructors, initializers, and dynamic dispatch during object creation.
- [CopyOnWriteArrayList (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html) — happens-before guarantees when adding listeners to the collection and another thread accessing listeners.
- [ExecutorService (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html) — happens-before guarantees between actions prior to submitting a task and actions within the task.
- [SEI CERT Oracle Coding Standard for Java, TSM01-J](https://cmu-sei.github.io/secure-coding-standards/sei-cert-oracle-coding-standard-for-java/rules/thread-safety-miscellaneous-tsm/tsm01-j/) — forms of `this` escape and impacts on thread safety and initialization state.
- [Oracle Java 25: Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — confirms Flexible Constructor Bodies became an official feature in Java 25.
