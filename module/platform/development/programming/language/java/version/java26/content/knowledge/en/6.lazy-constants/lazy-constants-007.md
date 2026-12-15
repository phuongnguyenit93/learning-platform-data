# Distinguishing a Constant Reference Holder from a Deeply Immutable Object

In Java, the final keyword on a reference field only prevents that field from being reassigned to a different reference after initialization. It does not make the referenced object immutable. An object is deeply immutable only when its own state and all state reachable through it cannot be modified through any alias.

This distinction is critical when sharing data across multiple threads, building caches, holding shared configuration, and applying Java 26 Lazy Constants. LazyConstant guarantees its content is assigned at most once and may be optimized as a constant by the JVM; the T object it holds can still be mutable. Therefore, a constant reference holder, a lazily initialized value, and a deeply immutable object are three distinct concepts.

## 1. final Locks the Reference Variable, Not the Object State

Example:

~~~java
import java.util.ArrayList;
import java.util.List;

public class FinalReferenceDemo {
    private static final List<String> NAMES = new ArrayList<>();

    public static void main(String[] args) {
        NAMES.add("An");
        NAMES.add("Bình");

        System.out.println(NAMES);

        // Invalid: cannot reassign NAMES to another List.
        // NAMES = new ArrayList<>();
    }
}
~~~

NAMES is a final field, so once assigned, the field always holds the same reference to the List object. However, add calls still modify the state of that ArrayList.

This can be understood in two layers:

- **Reference**: final prevents reassigning the field to point to another object.
- **Object**: the object's methods can still mutate internal data if the class permits it.

The same principle applies to arrays, Date, StringBuilder, Map, Set, configuration objects, and custom classes. The final modifier affects only the declared variable or field.

### 1.1. final Is Not a Deep Freeze

~~~java
final class Account {
    private final String id;
    private final List<String> roles;

    Account(String id, List<String> roles) {
        this.id = id;
        this.roles = roles;
    }

    List<String> roles() {
        return roles;
    }
}
~~~

Field id references String, an immutable type. Field roles is final, yet it references a mutable List. Furthermore, the constructor keeps the exact reference passed by the caller and the accessor returns that reference directly. Any party holding an alias to the list can add or remove roles.

~~~java
List<String> input = new ArrayList<>();
input.add("reader");

Account account = new Account("A-01", input);

input.add("admin");                 // Mutates state observed via account.
account.roles().add("operator");    // Caller can also mutate directly.
~~~

This is an example of a final reference whose object state is neither encapsulated nor immutable.

## 2. Three Concepts to Keep Separate

| Concept | What Is Guaranteed | What Is Not Guaranteed |
|---|---|---|
| final reference | Field or variable cannot be reassigned after initialization | The referenced object does not automatically become immutable |
| Shallow immutability | Class retains the same outer-layer references or contents after initialization | Child objects or inner elements may still be mutable |
| Deep immutability | State of the entire reachable object graph cannot change | Not achieved merely by adding final to every field |

Deep immutability depends on the entire object graph, not only the outer class declaration. If an object holds a List, and the list holds mutable objects, merely preventing the List field from being replaced is not enough.

An object graph is considered deeply immutable when:

- All state fields are initialized once and no methods mutate state.
- No aliases that can mutate child objects are retained or exposed.
- Referenced components are also deeply immutable, or defensively copied so callers cannot mutate internal state.
- Arrays and collections are not returned directly if callers can mutate them.
- Constructors do not leak this before initialization finishes.

Java has no universal keyword or annotation for the compiler to verify that an object graph is deeply immutable. This is a property of design and API contract.

## 3. An Unmodifiable Collection Is Not Necessarily Deeply Immutable

Java provides multiple APIs creating collections that forbid structural modification by callers. However, you must distinguish an unmodifiable view, an unmodifiable snapshot, and element immutability.

### 3.1. Collections.unmodifiableList Creates a View

~~~java
List<String> source = new ArrayList<>();
source.add("read");

List<String> view = java.util.Collections.unmodifiableList(source);

// view.add("write"); // UnsupportedOperationException
source.add("write");

System.out.println(view); // [read, write]
~~~

view blocks modifications through the view itself, yet still reflects changes from source. It is a wrapper forbidding modification via one specific access path, not an independent copy of the data.

### 3.2. List.copyOf Creates an Unmodifiable Snapshot

~~~java
List<String> source = new ArrayList<>();
source.add("read");

List<String> snapshot = List.copyOf(source);
source.add("write");

System.out.println(snapshot); // [read]
~~~

List.copyOf creates an unmodifiable collection that does not reflect subsequent structural changes to source. This is a good choice for defensively copying input collections when elements are also immutable types.

However, List.copyOf only copies the collection structure. It does not deep-copy individual elements. If elements are mutable objects, a caller can still modify those objects through another alias.

~~~java
final class Permission {
    private String name;

    Permission(String name) {
        this.name = name;
    }

    void rename(String newName) {
        this.name = newName;
    }

    String name() {
        return name;
    }
}

List<Permission> input = new ArrayList<>();
Permission read = new Permission("read");
input.add(read);

List<Permission> copy = List.copyOf(input);
read.rename("admin");

System.out.println(copy.get(0).name()); // admin
~~~

The collection forbids adding or removing elements, yet the state of the Permission element still changes. Hence, an unmodifiable collection does not equal deep immutability.

## 4. Records Are Also Shallowly Immutable If Components Are Mutable

A record automatically generates final component fields and corresponding accessors. That makes records suitable for data modeling, yet a record does not automatically make referenced objects immutable.

Example:

~~~java
import java.util.List;

record UserProfile(String name, List<String> tags) { }
~~~

Both component fields are final. However, the default constructor takes the caller's List reference as-is and the tags() accessor returns that same reference. If the list is mutable, the observable state of UserProfile can still change.

You can create a snapshot for collection components in the compact constructor:

~~~java
import java.util.List;

record UserProfile(String name, List<String> tags) {
    UserProfile {
        tags = List.copyOf(tags);
    }
}
~~~

In this example, String is immutable and tags is an unmodifiable snapshot. UserProfile's object graph can be regarded as deeply immutable given its components.

If a record contains List<Permission> where Permission is mutable, List.copyOf still protects only the list structure. You need to make Permission deeply immutable or convert elements into immutable data types before storing them.

## 5. Defensive Copying with Arrays

Arrays in Java always have mutable elements. A final field holding an array only locks the array reference:

~~~java
final class Digest {
    private final byte[] value;

    Digest(byte[] value) {
        this.value = value;
    }

    byte[] value() {
        return value;
    }
}
~~~

A caller can mutate the input array after creating Digest or mutate the array retrieved from the accessor. You must copy both on input and on output:

~~~java
final class Digest {
    private final byte[] value;

    Digest(byte[] value) {
        this.value = value.clone();
    }

    byte[] value() {
        return value.clone();
    }
}
~~~

For byte[] as in this example, clone copies all byte elements because byte is a primitive. For Object[], clone copies only the outer array; element references still point to the same objects. If elements are mutable, you must deep-copy them or convert them to immutable types.

## 6. How to Design a Deeply Immutable Object

You can follow this process when building configuration classes, business data, or objects shared across multiple threads.

1. Declare state fields as private final.
2. Initialize completely in a constructor or factory before the object is shared.
3. Defensively copy input data if the caller might continue modifying it.
4. Provide no setters or state-mutating methods.
5. Do not directly return internal arrays, collections, or mutable objects.
6. For collections, create an unmodifiable snapshot and ensure elements are also deeply immutable.
7. For arrays, clone on receipt and on return; for object arrays, evaluate the need to copy individual elements.
8. Do not let this escape from the constructor via callbacks, listener registrations, or threads before initialization completes.

Example of a deeply immutable configuration:

~~~java
import java.util.List;
import java.util.Objects;

record Endpoint(String host, int port) {
    Endpoint {
        Objects.requireNonNull(host);
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
    }
}

record ServiceConfig(String name, List<Endpoint> endpoints) {
    ServiceConfig {
        Objects.requireNonNull(name);
        endpoints = List.copyOf(endpoints);
    }
}
~~~

Endpoint contains only String and int; neither can be mutated. ServiceConfig holds an unmodifiable List snapshot of immutable Endpoints. There is no access path for callers to alter list structure or endpoint state, so this object graph is deeply immutable under the defined data model.

## 7. LazyConstant Holds a Value Once; It Does Not Make the Inner Object Deeply Immutable

Lazy Constants are a library enhancement in Java 26. The java.lang.LazyConstant API is introduced as a preview feature in JEP 526 (Second Preview). A LazyConstant initially holds no content; the first get() call runs the computing function and stores the result. Subsequent calls return the same initialized content.

~~~java
import java.lang.LazyConstant;

final class SharedSettings {
    private static final LazyConstant<ServiceConfig> CONFIG =
        LazyConstant.of(SharedSettings::loadConfig);

    static ServiceConfig config() {
        return CONFIG.get();
    }

    private static ServiceConfig loadConfig() {
        return new ServiceConfig(
            "billing",
            List.of(new Endpoint("api.example.test", 443))
        );
    }
}
~~~

Here there are two layers of guarantees:

- LazyConstant guarantees the content is set at most once; among competing threads calling get(), only one runs the computing function while the others wait for the result.
- ServiceConfig must itself guarantee deep immutability if the application wants to share the configuration without synchronization locks on every read.

If ServiceConfig is replaced with an ArrayList or a mutable object, LazyConstant still holds that same reference after initialization. Calls to get() return the same object; they do not make copies and do not lock state-mutating methods of the object.

The following example illustrates the difference:

~~~java
import java.lang.LazyConstant;
import java.util.ArrayList;
import java.util.List;

public class ShallowLazyDemo {
    private static final LazyConstant<List<String>> TAGS =
        LazyConstant.of(() -> new ArrayList<>(List.of("stable")));

    public static void main(String[] args) {
        List<String> first = TAGS.get();
        List<String> second = TAGS.get();

        System.out.println(first == second); // true

        first.add("changed");
        System.out.println(second);          // [stable, changed]
    }
}
~~~

LazyConstant keeps the same List reference after initial creation. Adding an element still mutates the List because ArrayList is mutable. Stability of the holder does not turn the value into an immutable object.

### 7.1. Thread Safety Does Not Mean Deep Immutability

LazyConstant guarantees atomic, at-most-once initialization. Initialization along with the content is established before other threads read the value, per the happens-before relationship specified by the API. This enables safe publication of the newly created object, including its final fields.

However, after get() returns, if the held object has state-mutating methods, threads can still concurrently mutate it. Those operations require separate synchronization design or elimination via deeply immutable types.

The JVM may constant-fold LazyConstant content when the holder is referenced directly from a static final field or through a chain of fields trusted by the JVM. This is an implementation optimization capability, not a guarantee that every LazyConstant anywhere will be replaced with a constant in machine code. Place holders appropriately and measure real workloads before concluding performance gains.

LazyConstant holds a strong reference to its content after initialization. Content cannot be cleared from the holder; if a holder outlives the application's need, large objects or retained resources can increase memory usage. The computing function also runs on the first thread calling get(); if the function blocks indefinitely, other threads waiting on the same holder may block as well.

Do not interpret LazyConstant's guarantees as meaning:

- Every field inside the object automatically becomes final.
- Inner collections automatically become unmodifiable.
- Every access to the object is locked.
- Every method on the object is thread-safe.

The guarantee applies only to setting the LazyConstant's content. Object T must still uphold its own contract for immutability or thread safety.

## 8. Preview Status and API Changes Across JDKs

LazyConstant is not yet a standard API in Java 26. Preview must be enabled when compiling and running programs. Current status as of 2026-11-27:

| JDK Version | JEP and Status | Notes |
|---|---|---|
| JDK 25 | JEP 502, Stable Values (Preview) | Initial preview name and API design; do not use StableValue for Java 26 code |
| JDK 26 | JEP 526, Lazy Constants (Second Preview) | Introduces java.lang.LazyConstant; preview API |
| JDK 27 | JEP 531, Lazy Constants (Third Preview) | Still preview; API has been streamlined |

In JDK 26, the preview API included methods isInitialized() and orElse(). In JDK 27, both methods were removed. Therefore, the examples in this lesson use only of() and get(), which are core operations retained in JDK 27. Do not copy code using older preview APIs without checking the Javadoc of the exact target JDK.

JDK 27 also changed error handling for the computing function: if the function returns null or throws an unchecked exception, LazyConstant transitions to an error state; the failing get() receives NoSuchElementException with a cause, and subsequent get() calls continue receiving NoSuchElementException without re-running the computing function. This behavior differs from the JDK 26 preview specification, where computation errors could leave the holder uninitialized and a later get() could retry computation. Do not build retry logic relying on the behavior of an older preview release.

### 8.1. Compiling and Running with JDK 26

For SharedSettings.java or ShallowLazyDemo.java:

~~~sh
javac --enable-preview --release 26 SharedSettings.java
java --enable-preview SharedSettings
~~~

Both the compiler and the JVM must enable preview for the same JDK release. If running with JDK 26, use --release 26 and --enable-preview. Do not take class files compiled with JDK 26 preview and run them on JDK 27 or another JDK.

### 8.2. Testing with Current JDK 27

JDK 27 still provides LazyConstant as a third preview. Recompile source code using JDK 27 itself:

~~~sh
javac --enable-preview --release 27 SharedSettings.java
java --enable-preview SharedSettings
~~~

Do not reuse preview class files from JDK 26. In particular, code calling isInitialized() or orElse() per the JDK 26 API will not compile with the JDK 27 API.

Because LazyConstant remains preview, do not treat it as a stable API contract for libraries or production applications needing independent JDK upgrades. If using it for experimentation, pin the JDK version, enable preview consistently across IDE, build, tests, and runtime, and re-check the API when changing JDKs.

## 9. Alternatives Without Using Preview Features

For production applications requiring stable APIs, select an initialization pattern matching your requirements:

### 9.1. Eager Initialization with static final

~~~java
final class AppConfig {
    static final ServiceConfig CONFIG = loadConfig();

    private AppConfig() { }

    private static ServiceConfig loadConfig() {
        return new ServiceConfig(
            "billing",
            List.of(new Endpoint("api.example.test", 443))
        );
    }
}
~~~

Simple, easy to understand, and uses stable APIs. In return, class initialization constructs the configuration when the class is initialized, whether the application uses that value or not.

### 9.2. Initialization-on-Demand Holder

~~~java
final class AppConfig {
    private AppConfig() { }

    static ServiceConfig config() {
        return Holder.CONFIG;
    }

    private static class Holder {
        static final ServiceConfig CONFIG = loadConfig();
    }

    private static ServiceConfig loadConfig() {
        return new ServiceConfig(
            "billing",
            List.of(new Endpoint("api.example.test", 443))
        );
    }
}
~~~

Class Holder is initialized only when config() is called for the first time. The JVM's class initialization mechanism guarantees thread-safe initialization. This is a stable choice for lazily initialized singletons or configurations without needing preview APIs.

Both approaches still require ServiceConfig to be designed as deeply immutable if it is to be shared safely. Lazy initialization is no substitute for immutable data design.

## 10. Common Design Mistakes

| Misconception | Reality | How to Handle |
|---|---|---|
| A final field makes the object immutable | Only locks reference reassignment | Inspect every path that can mutate object state |
| Records are automatically deeply immutable | Component fields are final, but component objects may be mutable | Defensively copy and ensure components are immutable |
| Collections.unmodifiableList is a copy | It is an unmodifiable view that still reflects changes from the backing collection | Use List.copyOf when a structural snapshot is needed |
| List.copyOf deep-copies elements | Only creates a structural snapshot; elements are still shared | Use immutable elements or copy individual elements |
| A final array cannot be modified | Individual elements can be modified via any alias | Clone on receipt and on return; deep-clone object arrays |
| LazyConstant makes T immutable | Only guarantees holder content is set once | Design T to be deeply immutable or manage synchronization separately |
| LazyConstant get() is always a thread-safe cache for inner state | Only holder initialization is guaranteed | Do not mutate T after publication or synchronize separately |
| JDK 26 preview works as-is on JDK 27 | Preview APIs may change across releases | Compile and run with the exact target JDK; check Javadoc |
| LazyConstant is already a stable production API | Both JDK 26 and JDK 27 list the API as preview | Use stable initialization options if preview is unacceptable |

## 11. Checklist for Evaluating a Constant Reference

- [ ] A final field is treated only as locking the reference, not assumed to lock object state.
- [ ] All aliases holding references to the object and its child components have been identified.
- [ ] Input collections are defensively copied if callers could mutate them.
- [ ] Returned collections do not expose mutable internal state.
- [ ] Collection elements are also immutable or deep-copied.
- [ ] Arrays are cloned when received and when returned.
- [ ] Records are evaluated component by component, not solely by the final modifier.
- [ ] Constructors do not leak this before initialization finishes.
- [ ] When shared across threads, safe publication is distinguished from thread safety of subsequent operations.
- [ ] If using LazyConstant, JDK and preview versions are verified; it is not assumed to make T deeply immutable.
- [ ] For production without preview enabled, static final or initialization-on-demand holder is considered.

## References

- [Java SE 26 LazyConstant API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html): content set at most once, thread safety, happens-before, and preview API.
- [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): design of LazyConstant in JDK 26.
- [Java SE 27 LazyConstant API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): API and error handling in JDK 27 preview.
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): changes in JDK 27 preview.
- [Java SE 26 List API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): List.of, List.copyOf, and unmodifiable collections.
- [Java SE 26 Record Classes](https://docs.oracle.com/en/java/javase/26/language/records.html): record components and record characteristics.
- [Java Language Specification, Chapter 17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): final field semantics and memory model.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms Lazy Constants as third preview in JDK 27.
