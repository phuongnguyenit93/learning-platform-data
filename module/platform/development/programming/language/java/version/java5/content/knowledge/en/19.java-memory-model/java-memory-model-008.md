# Risks of Escaping this During Construction

## 1. Why should an object not escape before its constructor finishes?

When creating a Java object, memory for the object is allocated, fields receive default values, and then initialization runs in the order of superclass constructor, subclass initializers, and the corresponding constructor body. Only after the initialization chain completes is the object in the state that external code typically expects to be ready for use.

A common concurrency bug is **this-escape**: the `this` reference is exposed outside the object before initialization completes. Another thread, callback, or external component can observe the object while some fields still hold default values or before class invariants have been established.

Simple example:

```java
public final class UnsafeConfig {
    static volatile UnsafeConfig published;

    int timeoutSeconds;

    UnsafeConfig() {
        published = this;       // Để lộ đối tượng quá sớm.
        timeoutSeconds = 30;    // Khởi tạo vẫn còn tiếp tục.
    }
}
```

A reading thread may see `published != null` without any guarantee that it sees `timeoutSeconds == 30`. Having the reference field `published` declared as `volatile` only creates a synchronization relationship for actions occurring **before that volatile write**; the assignment `timeoutSeconds = 30` happens after the publication and is therefore not guaranteed to be visible through that read of `published`.

This is a **Java Memory Model (JMM)** issue, not merely a naming convention or constructor-writing style. It remains important in modern Java, especially with listeners, callbacks, executors, threads, registries, and components with dynamic lifecycles.

This lesson belongs to the **Memory Model** chapter of the `JAVA_VERSION_JAVA5` module. The focus is on identifying where `this` can escape, understanding the impact on normal fields and `final` fields, avoiding calling overridable methods from constructors, and safely publishing the object after initialization completes.

## 2. What is this-escape?

`this` is the reference to the current object. Inside a constructor, this reference can be used internally to read/write fields or call methods. The risk arises when the reference to the object is passed somewhere that can **store, publish, call back into, or hand it off to another thread** before the constructor finishes.

Some common escape paths:

| Practice | Why it is risky |
| --- | --- |
| Assigning `this` to a `static` field | Any code reading that field can obtain an incomplete object |
| Adding `this` to a shared registry or collection | Another component can retrieve the object and call methods immediately |
| Registering `this` as a listener/callback | The event system can invoke the callback before the constructor completes |
| Passing `this` to another object's constructor | The created object may store or use the reference immediately |
| Creating and starting a `Thread` with a task using `this` | The new thread may run before the constructor finishes |
| Submitting a task containing `this` to an executor | A worker may execute the task before the object is ready |
| Storing a lambda/anonymous inner class capturing `this` in a shared location | The callback indirectly holds a reference to the object being constructed |

Not every appearance of `this` is a this-escape. Using `this.field` inside a constructor, calling a `private` helper that only operates on unpublished state, or passing the reference to a controlled helper guaranteed not to retain or call back into the object can be safe. However, when passing `this` to external code, you must clearly understand the recipient's contract.

**Practical question:** can the recipient hold onto the reference, call methods, trigger callbacks, or transfer the reference to another thread before the constructor returns? If yes or if it cannot be controlled, treat it as a potential this-escape point.

## 3. Common this-escape cases

### 3.1. Publishing via a static field

```java
final class ServiceConfig {
    static ServiceConfig current;

    int retryLimit;

    ServiceConfig() {
        current = this;
        retryLimit = 5;
    }
}
```

The object becomes accessible through `ServiceConfig.current` right inside the constructor. If another thread reads this field concurrently, it can observe an incomplete state. Furthermore, the `current` field has no `volatile` or lock, so reading/writing the reference itself is not properly coordinated under the JMM.

Changing `current` to `volatile` still **does not fix the wrong publication order**:

```java
static volatile ServiceConfig current;

ServiceConfig() {
    current = this;
    retryLimit = 5;
}
```

The volatile write occurs before `retryLimit` is assigned. A thread reading the volatile field receives no happens-before guarantee for field writes that occur after the publication.

### 3.2. Registering a listener in the constructor

An event system typically keeps listeners to call back when an event occurs:

```java
interface EventListener {
    void onEvent();
}

final class EventBus {
    static final java.util.List<EventListener> LISTENERS =
            new java.util.concurrent.CopyOnWriteArrayList<EventListener>();

    static void register(EventListener listener) {
        LISTENERS.add(listener);
    }

    static void fire() {
        for (EventListener listener : LISTENERS) {
            listener.onEvent();
        }
    }
}

final class PaymentListener implements EventListener {
    private final String account;

    PaymentListener() {
        EventBus.register(this);       // this thoát ra ngoài.
        account = "merchant-01";       // Chưa khởi tạo xong.
    }

    @Override
    public void onEvent() {
        System.out.println(account.length());
    }
}
```

`CopyOnWriteArrayList` is a thread-safe collection, but that does not make registering an object **before initialization completes** safe. A thread calling `fire()` can retrieve the listener after it is added and invoke `onEvent()` while the constructor is still running. At that moment `account` may still be `null`, causing `account.length()` to throw `NullPointerException`.

A concurrent collection can safely publish operations occurring **before adding the element** according to its memory-consistency contract. It cannot publish on behalf of field writes that occur **after the element has already been added**.

### 3.3. Starting a thread or submitting a task in the constructor

```java
final class WorkerState {
    private int result;

    WorkerState() {
        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(result);
            }
        });

        worker.start(); // Tác vụ có thể chạy ngay.
        result = 42;    // Constructor vẫn còn thực hiện.
    }
}
```

The anonymous inner class references `result` of the enclosing object, so it holds a reference to `WorkerState.this`. When `start()` is called, the new thread can run before the assignment `result = 42`.

The `Thread.start()` rule establishes a happens-before relationship from actions prior to calling `start()` to actions in the new thread. However, the assignment `result = 42` in the example happens **after `start()`**, so it is not guaranteed to be visible through that relationship.

Submitting a `Runnable`/`Callable` containing `this` to an `ExecutorService` in the constructor carries a similar risk: a worker can start executing before the constructor finishes. The executor's safe thread management does not fix the object's publication order.

### 3.4. Passing this to an external object

```java
final class Registration {
    Registration(Object target) {
        GlobalRegistry.store(target);
    }
}

final class Client {
    private String endpoint;

    Client() {
        new Registration(this);
        endpoint = "https://service.example";
    }
}
```

If `GlobalRegistry.store` stores the reference into a shared structure or triggers logic on `target`, `Client` has already escaped before `endpoint` is set.

You cannot conclude safety solely from the signature `store(Object)`. You need to know what the method actually does. When you do not control the recipient's implementation, avoid passing `this` in the constructor.

## 4. Consequences for the Java Memory Model

### 4.1. Default values can be observed

Before an initializer or constructor assigns a value, instance fields receive default values:

| Field type | Default value |
| --- | --- |
| `boolean` | `false` |
| Integer types (`byte`, `short`, `int`, `long`) | `0` |
| Floating-point types (`float`, `double`) | `0.0` |
| `char` | `'\u0000'` |
| Reference types | `null` |

If the object reference escapes while the constructor is still continuing, external code can read these default values instead of the values the class intended to establish. Invariants such as “endpoint is always non-null” or “retryLimit is always positive” can be temporarily violated.

This is especially dangerous when public methods assume the constructor has already initialized every field:

```java
final class ConnectionInfo {
    private String host;
    private int port;

    ConnectionInfo() {
        Registry.publish(this);
        host = "db.internal";
        port = 5432;
    }

    String address() {
        return host + ":" + port;
    }
}
```

Another thread calling `address()` during initialization can receive a result containing `null` or `0`. Even if the method does not throw an exception, the result violates the contract expected by users of the class.

### 4.2. There is no happens-before just because the constructor has started

The JMM does not treat “a thread has started a constructor” as a mechanism for publishing data to another thread. An appropriate synchronization relationship is required, such as:

- Writing a `volatile` field and another thread reading the same field.
- Releasing a monitor with `synchronized` and another thread locking the same monitor.
- Placing the object into a concurrent collection and another thread retrieving/reading it according to the collection's memory-consistency contract.
- Completing initialization before passing the reference through a safe publication mechanism.

The key point is **the order of writes**. If the reference is published before writing the fields, synchronization on the publication operation cannot make subsequent writes act as actions occurring before it.

Example with correct ordering:

```java
final class SafeConfig {
    private static volatile SafeConfig current;

    final int retryLimit;
    final String endpoint;

    private SafeConfig(int retryLimit, String endpoint) {
        this.retryLimit = retryLimit;
        this.endpoint = endpoint;
    }

    static SafeConfig createAndPublish() {
        SafeConfig config = new SafeConfig(5, "https://service.example");
        current = config; // Công bố sau khi constructor hoàn tất.
        return config;
    }

    static SafeConfig current() {
        return current;
    }
}
```

Writes in the constructor complete before the volatile write to `current`. When another thread reads `current` and receives the published reference, the volatile read synchronizes-with that volatile write; the writes before publication are visible via the happens-before relationship.

### 4.3. Special impact on final fields

Java has a special rule in the JMM for `final field`. When a constructor finishes normally after assigning a `final` field, a freeze action is applied to that field. If the object is not observed before the constructor completes, reading threads can receive special guarantees about the `final` field values even when the reference is passed without a conventional synchronization mechanism.

However, **exposing `this` before the constructor finishes can lose the final-field semantics guarantee** for threads that observed the object prematurely. Therefore, do not assume that simply declaring all fields as `final` makes this-escape safe.

Example:

```java
final class ImmutableToken {
    static volatile ImmutableToken published;

    final String value;

    ImmutableToken() {
        published = this; // Để lộ trước freeze của final field.
        value = "ready";
    }
}
```

`value` is final, yet the reference was published before the constructor finished. Another thread can observe the object too early; you should not rely on the final-field guarantee to justify writing code this way.

**Correct design:** assign all final fields completely in the constructor, do not expose `this` inside the constructor, and then publish the reference after the constructor returns using an appropriate mechanism. Final fields protect the stability of the constructed state; safe publication still needs to be understood properly for the entire object and any mutable state.

## 5. Calling overridable methods in a constructor

Another dangerous form does not require storing `this` in a static variable or collection: a superclass constructor calls an overridable instance method.

```java
class BaseView {
    BaseView() {
        initialize();
    }

    void initialize() {
    }
}

final class UserView extends BaseView {
    private String title = "Dashboard";

    @Override
    void initialize() {
        System.out.println(title.length());
    }
}
```

When creating `new UserView()`:

1. Object memory is allocated and `title` initially receives `null`.
2. The `BaseView` constructor runs first.
3. `BaseView` calls `initialize()`; Java uses dynamic dispatch and invokes the override in `UserView`.
4. The initializer `title = "Dashboard"` of `UserView` has not run yet because the superclass constructor has not finished.
5. `title.length()` throws `NullPointerException`.

This is an initialization issue caused by a subclass method running before the subclass's state has been set up. Even though it does not necessarily publish the reference to another thread, it stems from the same root cause: letting external or overridden code observe an incomplete object.

### 5.1. Why haven't subclass field initializers run yet?

Instance initialization order in the case of inheritance, at a high level:

```text
Cấp phát đối tượng
       |
       v
Gán giá trị mặc định cho tất cả trường
       |
       v
Constructor lớp cha
       |
       v
Initializer / field initializer lớp con
       |
       v
Thân constructor lớp con
       |
       v
Đối tượng hoàn tất khởi tạo
```

Therefore, even a field written as `private String title = "Dashboard";` is still `null` when the superclass constructor calls an overridden method that reads it.

### 5.2. How to fix it

- Do not call overridable instance methods from a constructor.
- If a customization step is needed, provide a separate startup method after the object has been completely created.
- Use `private` or `final` for internal helpers when appropriate, to avoid dispatching to subclass overrides.
- Design constructors to focus on validating inputs and setting up internal state; do not call callbacks, listeners, or code that could call back into the object.

Better example:

```java
class BaseView {
    BaseView() {
        // Chỉ thiết lập trạng thái của BaseView.
    }

    protected void initializeAfterConstruction() {
        // Hook được gọi rõ ràng sau khi đối tượng con đã được tạo.
    }
}

final class UserView extends BaseView {
    private final String title;

    UserView() {
        title = "Dashboard";
    }

    @Override
    protected void initializeAfterConstruction() {
        System.out.println(title.length());
    }
}
```

The caller must call `initializeAfterConstruction()` after `new UserView()`. In larger systems, a factory or lifecycle-managing container can handle this step, but it must ensure the hook only runs after construction is complete.

## 6. Safe design pattern: construct first, then register

Instead of registering `this` in the constructor, separate **initialization** and **publication** into two phases.

### 6.1. Constructor only sets up state

```java
import java.util.Objects;

final class SafePaymentListener implements EventListener {
    private final String account;

    private SafePaymentListener(String account) {
        this.account = Objects.requireNonNull(account, "account");
    }

    static SafePaymentListener createAndRegister(String account) {
        SafePaymentListener listener =
                new SafePaymentListener(account); // Constructor đã kết thúc.
        EventBus.register(listener);              // Sau đó mới công bố.
        return listener;
    }

    @Override
    public void onEvent() {
        System.out.println(account.length());
    }
}
```

Here, the `listener` reference is only placed into `EventBus` after the constructor returns. If the registry uses a safe publication mechanism, writes completed prior to registration can be seen by reading threads according to that mechanism's contract.

`Objects.requireNonNull` was introduced in Java 7. If Java 5-compatible source code is needed, it can be replaced with the check `if (account == null) throw new NullPointerException("account");` without changing the this-escape principle.

### 6.2. Complete example with a concurrent registry

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

interface Listener {
    void onEvent();
}

final class ListenerRegistry {
    private final List<Listener> listeners =
            new CopyOnWriteArrayList<Listener>();

    void register(Listener listener) {
        listeners.add(listener);
    }

    void fire() {
        for (Listener listener : listeners) {
            listener.onEvent();
        }
    }
}

final class AccountListener implements Listener {
    private final String account;

    private AccountListener(String account) {
        if (account == null) {
            throw new NullPointerException("account");
        }
        this.account = account;
    }

    static AccountListener create(
            String account,
            ListenerRegistry registry) {

        AccountListener listener = new AccountListener(account);
        registry.register(listener);
        return listener;
    }

    @Override
    public void onEvent() {
        System.out.println("account=" + account);
    }
}

public class SafeConstructionDemo {
    public static void main(String[] args) {
        ListenerRegistry registry = new ListenerRegistry();

        AccountListener.create("merchant-01", registry);
        registry.fire();
    }
}
```

Output:

```text
account=merchant-01
```

Key points to understand:

1. The constructor is `private`, so external code must use the `create` factory.
2. `account` is `final` and assigned before the constructor finishes.
3. The factory receives the completely initialized object and only then calls `registry.register`.
4. `CopyOnWriteArrayList` supports concurrent access and has a memory-consistency guarantee when adding elements to the collection.
5. The registry does not make all business operations of the listener automatically thread-safe; if the listener has mutable state, that state still needs its own synchronization design.

It is not mandatory to use a factory for every class. If the constructor is simple and does not publish `this`, normal object instantiation is still fine. A factory is particularly useful when registration, startup, or integration into another component is part of the lifecycle.

## 7. Safe object publication after the constructor

After the object is completely initialized, its reference needs to be passed to other threads via a mechanism that establishes a happens-before relationship.

### 7.1. Using volatile

```java
final class ServiceHolder {
    private static volatile Service service;

    static void publish(Service value) {
        service = value;
    }

    static Service get() {
        return service;
    }
}
```

Once `Service`'s constructor has finished, call `publish(service)` to perform a volatile write. Reading threads call `get()` and receive the published reference properly. Writes occurring before the volatile write are seen by threads performing the corresponding volatile read.

### 7.2. Using synchronized

```java
final class SynchronizedHolder {
    private Service service;

    synchronized void publish(Service value) {
        service = value;
    }

    synchronized Service get() {
        return service;
    }
}
```

Unlocking the monitor after `publish` happens-before the next monitor lock in `get` on the same holder object. The same monitor must be used for both write and read paths.

### 7.3. Using a concurrent collection

A completely created object can be placed into `ConcurrentHashMap`, `CopyOnWriteArrayList`, or an appropriate concurrent collection. Concurrent collection APIs have memory consistency rules to transmit actions occurring before adding the element to threads accessing the element afterward.

Example:

```java
ConcurrentMap<String, Service> services =
        new ConcurrentHashMap<String, Service>();

Service service = new Service("orders");
services.put("orders", service); // Sau constructor.

Service observed = services.get("orders");
```

The publication guarantee applies only to state established before the `put` operation. If you continue mutating `service`'s mutable fields after adding it to the map, a separate synchronization mechanism is needed for those mutations.

### 7.4. Using static initialization when appropriate

```java
final class GlobalService {
    static final Service INSTANCE = new Service("global");
}
```

Class initialization is synchronized by the JVM according to Java's initialization-on-demand rules. A `static final` field assigned during class initialization is a simple way to provide a safe singleton when initialization does not require a complex lifecycle or dynamic configuration.

Do not turn every object into a singleton just to solve publication. Choose the mechanism according to actual lifecycle and ownership scope.

## 8. Final fields do not replace safe publication

`final` fields are very useful for building immutable objects:

```java
final class EndpointConfig {
    private final String host;
    private final int port;

    EndpointConfig(String host, int port) {
        if (host == null || host.length() == 0) {
            throw new IllegalArgumentException("host is required");
        }
        if (port <= 0 || port > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
        this.host = host;
        this.port = port;
    }

    String address() {
        return host + ":" + port;
    }
}
```

Benefits:

- `host` and `port` cannot be reassigned after the constructor.
- The constructor can validate and guarantee invariants before the object is returned.
- The JMM provides final-field semantics when the constructor finishes properly and `this` does not escape early.
- Consumers do not need separate locking to read immutable final fields.

However, distinguish between:

| Concept | Guarantee |
| --- | --- |
| `final` field | Value properly assigned in the constructor cannot be reassigned afterward; has special JMM reading rules |
| Safe publication | The thread receiving the reference has a proper synchronization relationship with writes before publication |
| Immutable object | Observable state does not change after construction, including referenced objects if they are also properly protected |
| Thread-safe | Concurrent operations obey the contract; does not rely merely on some fields being final |

A final field referencing a mutable collection does not make that collection immutable:

```java
final class Roles {
    final List<String> values = new ArrayList<String>();
}
```

`values` cannot point to a different list after the constructor, but elements inside can still be added/removed. If immutable state is required, copy the input and provide an unmodifiable view or an appropriate immutable structure.

## 9. Lambdas and anonymous inner classes can also leak this

Since Java 8, a lambda can capture `this` of its enclosing object. If a lambda is registered with an executor or event bus inside the constructor, the enclosing object can be retained and called back before initialization completes.

Example:

```java
final class UnsafeTaskOwner {
    private final String name;

    UnsafeTaskOwner(Executor executor) {
        executor.execute(() -> System.out.println(name));
        name = "worker";
    }
}
```

The task can run before the assignment `name = "worker"` finishes. The issue is not in the lambda syntax; an anonymous inner class or a separate `Runnable` can also hold a reference to the object.

The fix remains the same: set up all state first, and only then submit the task:

```java
final class SafeTaskOwner {
    private final String name;

    private SafeTaskOwner(String name) {
        this.name = name;
    }

    static SafeTaskOwner createAndStart(
            String name,
            Executor executor) {

        SafeTaskOwner owner = new SafeTaskOwner(name);
        executor.execute(() -> System.out.println(owner.name));
        return owner;
    }
}
```

If the task can run immediately upon submission, the factory still ensures the constructor has finished before submitting. However, if the factory also updates other state after `execute`, those updates must be examined separately according to synchronization relationships.

## 10. Checking and handling this-escape in code review

When reviewing a constructor or factory, look for the following points:

| Sign | Question to ask |
| --- | --- |
| Assigning `this` to a field or static variable | Can the reference be read immediately by another thread? |
| Calling `register(this)`, `subscribe(this)` | Does the registry invoke callbacks immediately or hand off to another thread? |
| Calling `executor.execute(...)` / `thread.start()` | Can the task run before the constructor returns? |
| Calling a non-final instance method in the constructor | Could a subclass override run while subclass field initializers have not run? |
| Passing `this` to another constructor | Does the recipient store or call methods on the object? |
| Creating a lambda/inner class capturing `this` | Can the callback be retained or executed before initialization completes? |
| Calling extension/plugin code from the constructor | Can it call back into an incomplete object? |

A short checklist:

1. Does the constructor call external code or overridable code?
2. Does any `this` reference enter a static field, registry, collection, callback, thread, or executor?
3. Are all necessary fields assigned and validated before publication?
4. If the object is shared, does the publication operation create an appropriate happens-before relationship?
5. Are mutable fields after publication protected separately?
6. Should the constructor and lifecycle `start/register` step be separated?
7. If inheritance is involved, does the superclass constructor call any overridable methods?

Do not try to “prove” safety by running the code many times without seeing an error. Race conditions depend on scheduling, JIT, CPU, and load; a single successful run does not prove the program complies with the JMM.

## 11. Common misconceptions

### 11.1. Adding volatile to the reference is enough

Incorrect if the volatile write occurs before the field assignments that need to be published. Volatile only creates synchronization ordering around that read/write itself; publish **after the constructor finishes**.

### 11.2. Using synchronized on the read side is enough

A thread locking a monitor when reading does not automatically synchronize with a writer thread if the writer does not use the same monitor. A matching unlock/lock pair or another publication mechanism is required.

### 11.3. If all fields are final, this-escape does not matter

Incorrect. Exposing the object before the constructor finishes can cause another thread to observe it before the freeze action of final fields. Furthermore, a final field can point to a mutable object.

### 11.4. Once the constructor has assigned the important fields, it can register

You should only publish when **the entire initialization process** has completed and all class invariants have been established. A subclass may still have initializers or constructor body left to run.

### 11.5. Concurrent collections make added objects automatically thread-safe

A concurrent collection protects its structure and provides memory consistency rules for transferring elements. It does not protect mutable fields inside an object after the element has been added.

### 11.6. Calling a final method in a constructor is always safe

`final` prevents subclasses from overriding that method, but the method can still invoke callbacks, store `this`, or pass the reference outward. Safety depends on the behavior of the entire call chain, not just the modifier.

### 11.7. Thread.start publishes all writes in the constructor

Only actions occurring **before the `start()` call** are guaranteed to happens-before actions in the new thread. Writes after `start()` are not published through that relationship.

## 12. Self-check exercises

Given the following class:

```java
final class JobConfig {
    static volatile JobConfig current;

    final String name;
    int retries;

    JobConfig() {
        current = this;
        name = "billing";
        retries = 3;
    }
}
```

Answer before checking the solutions:

1. Why does declaring `current` as `volatile` not yet make this initialization safe?
2. Can a reading thread that sees `current != null` observe default values of `name` or `retries`?
3. Does `name` being `final` automatically guarantee that a reading thread always sees `"billing"` when the reference has escaped before the constructor completes?
4. If the order is changed to assign `name` and `retries` first, and only set `current = this` after the constructor finishes, what JMM relationship is established?
5. If a superclass constructor calls an overridable method, why might the subclass see its field initializers not yet run?
6. Does `CopyOnWriteArrayList.add(this)` in a constructor automatically make field writes occurring after the `add` statement safe?
7. Why can calling `executor.execute(task)` before the constructor completes cause a bug similar to `Thread.start()`?
8. State a design approach to register a listener without letting `this` escape early.

**Answers:**

1. The volatile write `current = this` occurs before the assignments to `name` and `retries`. A volatile read only synchronizes with that write, not publishing writes that occur afterward.
2. **Possible.** The reference is already visible while the state is incomplete; there is no happens-before guarantee for writes after publication.
3. **Should not rely on that guarantee.** Final-field semantics are tied to the freeze when the constructor finishes; if the object is observed before freeze, the special guarantee may not apply as in the safe-initialization case.
4. The volatile write after the assignments establishes a synchronizes-with relationship when another thread reads the same volatile field; writes before publication happens-before actions after the read.
5. The superclass constructor runs before the subclass initializers and constructor body; dynamic dispatch still calls the subclass override, so the override can read fields still holding default values.
6. **No.** The collection publishes actions prior to the add operation according to its contract; writes after add are not covered by that publication.
7. A worker can run immediately after the executor accepts the task, while the constructor is still continuing. Submitting the task before initialization completes exposes the reference to the object too early.
8. Create the listener using a constructor/factory first; after the constructor returns, the factory calls `registry.register(listener)`. The registry must have an appropriate safe publication mechanism.

## 13. Reference materials

- [Java Language Specification `17.4 — Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): synchronizes-with and happens-before relationships.
- [Java Language Specification `17.5 — final Field Semantics](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.5): freeze action and special guarantees of final fields.
- [Java Language Specification `12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): instance and constructor initialization order.
- [Java SE API — Thread.start()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#start()): thread startup and memory consistency contract.
- [Java SE API — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): concurrent collection and memory-consistency effects when adding elements.

**Remember:** this-escape occurs when a reference to an object leaves the constructor before the object's state is complete. Avoid publishing `this` via static fields, registries, callbacks, threads, or executors inside constructors; avoid calling overridable methods from superclass constructors. Construct and validate the object first, and only then publish it via `volatile`, a shared monitor, a concurrent collection, or another appropriate safe mechanism. `final` fields are very useful, but they are not a license to expose an uninitialized object.
