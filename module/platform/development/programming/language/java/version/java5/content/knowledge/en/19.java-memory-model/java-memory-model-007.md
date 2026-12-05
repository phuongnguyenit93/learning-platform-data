# Final Field Semantics After Constructor Completion

## 1. Context and goals

In Java, the `final` keyword is often learned as a language-level rule: a `final` field can only be assigned once. However, when multiple threads access an object concurrently, `final` also has **special semantics in the Java Memory Model (JMM)**. If the field is properly assigned in the constructor and the object does not escape before the constructor finishes, another thread that sees the object after it has been completely initialized will see the values set for the `final` fields.

This rule was introduced into Java in Java 5 and remains the foundation of immutable object design in modern Java. It helps protect an object's initialized state even in some situations where the reference is passed between threads without conventional synchronization mechanisms. However, `final` does not replace all forms of safe publication and does not make mutable fields thread-safe.

After this lesson, you can:

- Explain the `freeze action` that occurs when the constructor writing the `final` field finishes.
- Distinguish guarantees specific to `final` fields from normal `happens-before` relationships.
- Understand why a properly initialized `final` field can be read accurately even if the reference is published via a data race.
- Identify bugs when `this` escapes from a constructor before initialization completes.
- Distinguish a `final` field, the object referenced by a `final` field, and mutable state after the constructor finishes.
- Choose ways to safely publish an object using `volatile`, `synchronized`, or appropriate concurrency mechanisms.

## 2. Field-level `final` and its semantics in the JMM

An instance `final` field is assigned once during initialization:

~~~java
final class ServerConfig {
    private final String host;
    private final int port;

    ServerConfig(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
~~~

At the language level, the compiler checks that a `final` field is assigned exactly once before the constructor finishes. At the memory level, the JMM also specifies how other threads observe those values after the object is initialized.

The JMM calls the point when writing `final` fields in a constructor finishes a **freeze action**. For a normal object class, the freeze action of a `final` field occurs when the constructor that writes that field completes, whether normally or via an exception. If one constructor invokes another constructor and the invoked constructor writes a `final` field, the corresponding freeze action occurs when the invoked constructor completes.

Consider the sequence:

~~~text
new ServerConfig("api.example", 443)
             |
             v
       Chạy constructor
             |
             +--> ghi final host
             |
             +--> ghi final port
             |
             v
       Constructor kết thúc
             |
             v
       Freeze action cho final fields
             |
             v
       Đối tượng được công bố cho luồng khác
~~~

A freeze action is not a Java statement that a programmer calls. It is a concept in the memory specification used to define the guarantees when another thread reads a `final` field.

## 3. Guarantees for reading `final` fields after complete object initialization

Consider the example:

~~~java
final class Config {
    final int timeout;
    int retryCount;

    Config() {
        timeout = 30;
        retryCount = 3;
    }
}
~~~

Suppose one thread creates the object with `new Config()`, and only after the constructor finishes does it write the reference into a shared variable. If a reading thread sees that reference, the JMM guarantees it sees the properly initialized value of the `timeout` field: `30`.

If the reference is passed in a way that does not establish a normal `happens-before` relationship, a non-`final` field such as `retryCount` can still be read as its default value `0`. This is an important distinction: **the special semantics of `final` do not automatically extend into visibility guarantees for every field in the object**.

An example following the model described in the JLS:

~~~java
final class FinalFieldExample {
    final int x;
    int y;

    static FinalFieldExample shared;

    FinalFieldExample() {
        x = 3;
        y = 4;
    }

    static void writer() {
        shared = new FinalFieldExample();
    }

    static void reader() {
        FinalFieldExample value = shared;
        if (value != null) {
            int finalValue = value.x; // Được bảo đảm là 3
            int normalValue = value.y; // Có thể thấy 0 nếu không có HB
            System.out.println(finalValue + ", " + normalValue);
        }
    }
}
~~~

This is an example illustrating JMM semantics, **not an object publication pattern that should be used in applications**. `shared` is a normal field, so passing the reference between two threads has a data race. If the reading thread sees the reference after the constructor completes, `x` still has the special guarantee; `y` does not have the same visibility guarantee.

The key takeaway is not that a program will definitely print `3, 0`. It can print `3, 4`; what must be remembered is that the JMM **does not allow a `final` field to be read as its default value if the conditions of final-field semantics are met**, whereas a normal field lacks the same guarantee without a synchronization relationship.

## 4. Freeze action and scope of guarantee

The JMM specification describes `final` field semantics in terms of relationships among:

- **Write:** writing a field or data in the constructor.
- **Freeze:** the freeze action on `final` fields when the constructor completes.
- **Read final:** another thread reading the `final` field.
- **Dereference chain:** subsequent accesses through a reference read from the `final` field.

There is no need to manually simulate these formal relationships in application code. The following practical rules can be used:

1. Assign `final` fields in the object's constructor.
2. Complete initialization of objects or arrays pointed to by `final` fields before the constructor finishes.
3. Do not let the `this` reference escape before the constructor finishes.
4. When another thread receives the reference after the object is completely initialized, it sees the correct values of `final` fields and the corresponding initialized state of objects/arrays referenced through those fields.
5. Modifications occurring after the freeze action are not protected by this initialization guarantee itself.

### Guarantee extends to referenced objects

The JMM does not only protect the reference value of a `final` field. If a `final` field points to an object or array, values written into that object/array before the freeze action are also guaranteed to be observed in their corresponding initialized state when another thread traverses the `final` reference.

Example:

~~~java
final class RoutingTable {
    final int[] weights;

    RoutingTable() {
        weights = new int[3];
        weights[0] = 10;
        weights[1] = 20;
        weights[2] = 30;
    }
}
~~~

If another thread receives a reference to `RoutingTable` after the constructor finishes, it sees the `weights` field pointing to the created array and the values `10`, `20`, `30` written before the freeze action.

However, that **does not make the array immutable**. A thread can still modify `weights[0]` after the constructor; post-freeze changes are not automatically synchronized by the `final` field.

## 5. A `final` field does not mean a completely immutable object

`final` on a reference field only prevents reassigning the reference after initialization:

~~~java
final class UserGroup {
    private final List<String> members;

    UserGroup(List<String> initialMembers) {
        this.members = new ArrayList<>(initialMembers);
    }

    void add(String name) {
        members.add(name); // Hợp lệ: tham chiếu final, đối tượng List vẫn mutable
    }
}
~~~

The statement `members = anotherList` after the constructor finishes is invalid, but `members.add(...)` is still valid. `final` protects **the reference binding**, not prohibiting modification of the referenced object's state.

If a truly immutable configuration object is desired:

- Use `private final` fields.
- Copy input data so as not to retain mutable references owned by the caller.
- Do not directly return internal mutable arrays or collections.
- Return a copy or an appropriate unmodifiable view.
- Do not provide methods that mutate state after the constructor.

Example:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class AccessPolicy {
    private final String resource;
    private final List<String> roles;

    public AccessPolicy(String resource, List<String> roles) {
        this.resource = Objects.requireNonNull(resource, "resource");
        Objects.requireNonNull(roles, "roles");
        this.roles = Collections.unmodifiableList(
                new ArrayList<>(roles));
    }

    public String resource() {
        return resource;
    }

    public List<String> roles() {
        return roles;
    }
}
~~~

`new ArrayList<>(roles)` creates an independent copy; `unmodifiableList` prevents callers from modifying the list through the returned reference. This is a suitable shallow-immutable design because the elements in the list are immutable `String`s. If the elements are mutable objects, consider deep copying or using immutable element types.

## 6. Why must `this` not escape during the constructor?

Final-field semantics rely on the object being completely initialized before another thread observes it. If a constructor publishes `this` before assigning all `final` fields, another thread can receive a reference to the object **while the constructor is still running**. In that case, you cannot rely on the normal guarantees after the freeze action.

Unsafe example:

~~~java
final class UnsafeConfig {
    static volatile UnsafeConfig shared;

    final int port;

    UnsafeConfig() {
        shared = this; // this thoát ra trước khi constructor hoàn tất
        port = 8080;
    }
}
~~~

Another thread can read `shared` right after the volatile assignment but before `port = 8080` runs. Making `shared` `volatile` does not rescue this bug: the volatile write occurs **before** the assignment to `port`, so it does not publish the write to `port` that follows it.

Some ways `this` can escape early:

- Assigning `this` to a `static` field or global registry in the constructor.
- Registering a listener/callback with `this` before the constructor finishes.
- Starting a thread or submitting a task to an executor passing `this` before initialization completes.
- Calling an overridable method from the constructor, if that method exposes the reference or allows external code to access the object before the subclass has finished initializing.

### Fix: finish the constructor first, publish afterward

~~~java
final class SafeConfig {
    final int port;

    SafeConfig() {
        port = 8080;
    }
}

final class ConfigRegistry {
    private static volatile SafeConfig shared;

    static void install() {
        SafeConfig completed = new SafeConfig();
        shared = completed; // Công bố sau khi constructor hoàn tất
    }

    static SafeConfig current() {
        return shared;
    }
}
~~~

Here, `volatile` helps publish the object according to the `happens-before` rule: writing to `shared` happens before the corresponding volatile read. Initialization operations in the constructor happen before the volatile write, so a thread reading the reference also sees those prior writes, including normal fields.

For multi-threaded applications, choose a clear publication mechanism such as a `volatile` field, a `synchronized` lock, a `final static` field initialized during class initialization, or task submission mechanisms from `java.util.concurrent` with appropriate memory contracts.

## 7. Comparing final-field semantics with `volatile` and `synchronized`

The three mechanisms have related goals but different contracts:

| Mechanism | Primary guarantee | Does not automatically guarantee |
| --- | --- | --- |
| Instance `final` field properly assigned in constructor | `final` field values are read accurately after complete object initialization; initialized state reachable through `final` references is also protected under the JMM. | Visibility of all normal fields; safety for post-constructor mutations; early `this` publication. |
| `volatile` field | A volatile write synchronizes with subsequent volatile reads of the same field; establishes visibility/ordering for operations before the write. | Atomicity of compound sequences like `count++`; multi-field invariants without appropriate design. |
| `synchronized` block/method | Mutual exclusion on the same monitor and happens-before relationship between unlock and subsequent lock. | Automatically protecting code accessing the same state if access paths do not use the same monitor. |

Example where `volatile` is suitable for a simple state flag:

~~~java
final class WorkerControl {
    private volatile boolean stopped;

    void requestStop() {
        stopped = true;
    }

    void runLoop() {
        while (!stopped) {
            doWork();
        }
    }

    private void doWork() {
        // Một bước công việc
    }
}
~~~

If `stopped` is just an independent read/write signal, `volatile` is appropriate. If multiple fields such as `balance` and `version` must be updated concurrently under an invariant, use a lock or an atomic/concurrent structure with appropriate operations.

**Do not declare a field as both `final` and `volatile`**: these two modifiers cannot be combined on the same field because one requires no reassignment after initialization, while the other is for mutable variables synchronized via volatile access.

## 8. Post-constructor modifications are outside the initialization guarantee

The JMM allows aggressive optimizations for reading `final` fields. Final-field semantics target values written during initialization, not a protocol for updating values afterward.

Do not design a system around mutating `final` fields via reflection to update configuration while the application is running. The JLS describes some special cases such as deserialization and implementation-dependent mechanisms, but this is not a normal way to update application state. Modifying `final` fields after the constructor has many limitations and may not be observed by reads in the expected way, especially for constant variables inlined at compile time.

If state needs to change over time:

- Use normal fields with an appropriate synchronization mechanism.
- Use `volatile` for an independent value needing visibility.
- Use `AtomicInteger`, `AtomicReference`, or classes in `java.util.concurrent` when atomic operations fit.
- Use a new immutable object and replace the reference via a `volatile` field or synchronization mechanism if you want to keep an immutable configuration model.

Snapshot replacement pattern for configuration:

~~~java
final class FeatureConfig {
    final boolean enabled;
    final int maxRequests;

    FeatureConfig(boolean enabled, int maxRequests) {
        this.enabled = enabled;
        this.maxRequests = maxRequests;
    }
}

final class FeatureSwitch {
    private volatile FeatureConfig current =
            new FeatureConfig(false, 100);

    FeatureConfig snapshot() {
        return current;
    }

    void update(boolean enabled, int maxRequests) {
        current = new FeatureConfig(enabled, maxRequests);
    }
}
~~~

Each `FeatureConfig` is completely initialized with `final` fields; replacing the snapshot is published via a `volatile` field. Reading threads receive a consistent configuration for each version without mutating the `final` fields of the object in use.

## 9. Constructor chaining and inheritance

When a constructor calls another constructor in the same class via `this(...)`, a `final` field can be assigned in the called constructor. The JMM specifies that the corresponding freeze action occurs when the constructor performing the field write finishes. In normal design, focus on the practical rule: **do not publish the object before the initialization chain completes**.

With inheritance, the superclass constructor runs before the subclass's initialization. If the superclass constructor calls an overridable method, the subclass's version can run while the subclass's fields have not yet been assigned. Therefore, avoid calling overridable methods from constructors, especially when those methods read `final` fields of the subclass or publish `this`.

Example:

~~~java
class Base {
    Base() {
        initialize(); // Gọi phương thức override trong constructor
    }

    void initialize() {
    }
}

final class Child extends Base {
    private final String name;

    Child() {
        name = "ready";
    }

    @Override
    void initialize() {
        // Có thể chạy trước khi Child.name được gán.
        System.out.println(name);
    }
}
~~~

During creation of `Child`, the `Base` constructor can call `Child.initialize()` before the body of the `Child` constructor assigns `name`. At that point, the `name` field does not yet have the value the programmer expects. This is an initialization-order issue within the same thread; if the method also exposes `this` to another thread, it can also break safe publication conditions.

## 10. Checklist for reviewing classes with `final` fields

When reviewing a class shared across multiple threads, check:

1. **Are all immutable state fields declared `private final`?** Not every field needs to be `final`, but unchanging configuration/identity state should be preferred.
2. **Is every `final` field assigned before constructors complete?** Check overloaded constructors and other initialization paths as well.
3. **Does the constructor let `this` escape?** Look for listener/callback registration, writes to static variables, starting threads/tasks, and calling overridable methods.
4. **Are input references mutable?** If so, copy them before storing into `final` fields.
5. **Do getters return internal mutable structures?** Return a copy or unmodifiable view if immutability needs to be protected.
6. **How is the object published?** Use `volatile`, `synchronized`, class initialization, or concurrent APIs with suitable contracts when visibility for the entire state is needed.
7. **Are normal fields read/written after the constructor?** Final-field semantics do not protect those updates.

A class whose fields are all `final` can still be unsafe if it lets `this` escape before initialization completes, or contains a mutable object that is shared and modified without synchronization.

## 11. Self-check exercises

**Question 1.** A class assigns `final int id = 10` in its constructor. After the constructor finishes, another thread sees the object reference through an unsynchronized shared variable. Could `id` be read as `0`?

**Answer:** If the object does not escape before the constructor finishes and the reading thread only receives the reference after complete initialization, final-field semantics guarantee the `id` field has the value `10`.

**Question 2.** A constructor assigns `final int id = 10` and `int status = 1`. There is no happens-before relationship when publishing the reference. Does the JMM guarantee both fields are read correctly?

**Answer:** `id` is guaranteed by final-field semantics; `status` is a normal field, so it does not have the same visibility guarantee without a synchronization mechanism.

**Question 3.** Why does `final List<String> names` not mean the list is unmodifiable?

**Answer:** `final` only prevents reassigning the `names` reference. The `List` object can still be mutable and allow `add` and `remove` if the implementation supports them.

**Question 4.** A constructor executes `shared = this` and only afterward assigns `final int port = 8080`. What is wrong?

**Answer:** `this` escapes while the constructor has not finished. Another thread can read the object before the freeze action; you cannot rely on the normal initialization guarantees of `final` fields.

**Question 5.** Does writing a reference into a `volatile` field before assigning `final` fields publish the writes that occur after it?

**Answer:** No. The release/acquire relationship of volatile only publishes operations that occurred before the volatile write, not writes occurring after it.

**Question 6.** A `final int[] values` field is assigned an array already populated with data in the constructor. Can another thread see the initial data in the array?

**Answer:** Yes, if the conditions of final-field semantics are met; the initialized state of the array referenced through the `final` field is also protected. Modifications to the array after the constructor still require a separate synchronization mechanism.

**Question 7.** Should `final` fields be modified via reflection to update configuration currently used by threads?

**Answer:** No. This is not a normal state-update mechanism and is subject to optimization/semantic limitations. Use a new immutable configuration object and publish it via `volatile` or an appropriate synchronization mechanism.

## Remember

The JMM creates a **freeze action** for a `final` field when the constructor writing that field finishes. If the field is properly assigned in the constructor and the object does not escape before complete initialization, another thread receiving the reference after that point will see the established `final` value; the guarantee also covers the initialized state of objects/arrays referenced through the `final` field. This does not make all normal fields visible, does not protect post-constructor modifications, and does not turn mutable objects into immutable ones. Keep `this` inside the constructor, copy mutable data when needed, and publish the object using `volatile`, `synchronized`, or suitable concurrent APIs to have a clear visibility contract for the entire state.

### Reference materials

- [Java Language Specification, Section 17.5 — `final` Field Semantics](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.5): `final` field semantics, freeze action, and read guarantees.
- [Java Language Specification, Section 17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5): happens-before order and data races.
- [Java Language Specification, Section 8.3.1.2 — `final` Fields](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.3.1.2): declaration and rules for `final` fields.
- [Java SE API — `AtomicReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): publishing/updating references with atomic operations when appropriate.
