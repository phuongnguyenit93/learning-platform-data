# Map of Finalized Java 21 Features Usable Without Enabling Preview

Java 21 (JDK 21) introduces a set of finalized features that can be used directly in Java SE 21 programs. This map focuses on six main items: two language features, three library APIs, and one garbage collector improvement. The examples below do not require `--enable-preview`.

The scope is limited to features that are final in Java 21. Items released in Preview or Incubator status are not treated as finalized features in this article. One operational change related to dynamic loading of Java agents is presented separately because it affects running and monitoring applications.

## 1. Overview Map

| Category | Feature | JEP | Primary Value |
|---|---|---:|---|
| Language | Record Patterns | 440 | Deconstructs data from records directly inside type-check conditions |
| Language | Pattern Matching for `switch` | 441 | Branches by type and data pattern, supporting exhaustiveness checks |
| Concurrency | Virtual Threads | 444 | Handles many I/O-bound concurrent tasks with low per-thread overhead |
| Collections | Sequenced Collections | 431 | Unified API for first/last elements and reversed order |
| Security | Key Encapsulation Mechanism API | 452 | Exchanges secret keys using public-key cryptography |
| JVM Performance | Generational ZGC | 439 | Collects young and old objects separately across two generations |

## 2. Record Patterns — JEP 440

A record pattern lets you test whether a value belongs to a record type and extract its components in the same expression. Multiple record patterns can be nested to drill down into data structures.

For example, a request containing customer and address information:

```java
record Address(String city) {}
record Customer(String name, Address address) {}

static void printCity(Object value) {
    if (value instanceof Customer(String name, Address(String city))) {
        System.out.println(name + " lives in " + city);
    }
}
```

When `value` matches `Customer`, Java automatically invokes the record's accessors and assigns the component values to `name` and `city`. The code does not need to cast to `Customer`, call `address()`, and then call `city()`.

Record patterns are useful when processing DTOs, query results, events, or immutable data structures. They can be combined with pattern matching for `switch` to express classification and data extraction in a single construct.

## 3. Pattern Matching for switch — JEP 441

Java 21 finalizes the extension of `switch` so `case` labels can use patterns. As a result, `switch` can branch by data type, combine record patterns, and use a `when` clause to specify additional conditions.

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case String text when text.isBlank() -> "empty text";
        case String text -> "text: " + text;
        case Integer number -> "integer: " + number;
        default -> "other";
    };
}
```

Key points to remember:

- `case String text` both tests the type and declares a variable `text` of type `String` in that branch.
- `when` is a guard: the branch matches only when the pattern matches and the boolean expression evaluates to `true`.
- `case null` explicitly handles `null` values. Without a `case null` label, switching on `null` still throws a `NullPointerException`.
- Branches must be ordered so a general pattern does not dominate a more specific pattern after it. With a `sealed` hierarchy or enum, the compiler can check branch exhaustiveness.

When `switch` returns a value, using a switch expression avoids temporary variables and reduces the risk of missing cases. With record patterns, you can inspect the structure of each data type directly:

```java
sealed interface Shape permits Circle, Rectangle {}
record Circle(double radius) implements Shape {}
record Rectangle(double width, double height) implements Shape {}

static double area(Shape shape) {
    return switch (shape) {
        case Circle(var radius) -> Math.PI * radius * radius;
        case Rectangle(var width, var height) -> width * height;
    };
}
```

`Shape` is a sealed interface with an explicitly declared list of permitted subtypes, so `switch` can cover every subtype without requiring a `default` branch.

## 4. Virtual Threads — JEP 444

A virtual thread is a thread managed by the Java runtime. When a virtual thread waits on a blocking I/O operation, the runtime can typically suspend that virtual thread and reuse the underlying platform thread as a carrier for another virtual thread. As a result, an application can sustain many concurrent tasks without creating one OS thread per task.

Example using one virtual thread per task:

```java
import java.util.concurrent.Executors;

static void loadDashboard() throws Exception {
    try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
        var profile = executor.submit(() -> loadProfile(42));
        var orders = executor.submit(() -> loadOrders(42));

        System.out.println(profile.get());
        System.out.println(orders.get());
    }
}
```

`newVirtualThreadPerTaskExecutor()` creates one virtual thread for each task submitted to the executor. The `try`-with-resources block closes the executor and waits for submitted tasks to complete. This pattern fits when tasks primarily wait on databases, HTTP calls, or other I/O.

Usage guidelines:

- Use virtual threads for many concurrent tasks with significant I/O wait time, especially in a thread-per-request model.
- Virtual threads do not make CPU computation run faster. For CPU-bound tasks, CPU core count remains the primary bottleneck.
- Do not pool virtual threads to reuse them. Create a virtual thread per task; if you need to limit concurrent calls to an external service, use a semaphore or existing connection pool limits.
- Avoid using `ThreadLocal` to cache expensive objects shared across tasks: each task has its own virtual thread, so this caching pattern can increase object count and memory usage.
- In JDK 21, a virtual thread can become pinned to its carrier when executing a blocking operation inside `synchronized` or a native method. If the application does not achieve expected concurrency, measure and inspect these code paths.

Virtual threads improve scalability and throughput for I/O-bound applications; they should not be thought of as a mechanism to reduce individual task latency or replace external resource limits.

## 5. Sequenced Collections — JEP 431

Java 21 adds three interfaces to the Collections Framework:

- `SequencedCollection<E>`: a collection with a defined encounter order.
- `SequencedSet<E>`: a set with a defined encounter order.
- `SequencedMap<K, V>`: a map with a defined encounter order.

These interfaces provide a uniform way to operate on both ends of a collection. For `SequencedCollection`, the main methods are `addFirst`, `addLast`, `getFirst`, `getLast`, `removeFirst`, `removeLast`, and `reversed`.

```java
import java.util.ArrayList;
import java.util.List;

static void showSequence() {
    var names = new ArrayList<>(List.of("An", "Binh"));

    names.addFirst("Chi");
    names.addLast("Dung");

    System.out.println(names.getFirst());
    System.out.println(names.getLast());

    for (String name : names.reversed()) {
        System.out.println(name);
    }
}
```

`reversed()` returns a reverse-ordered view of the collection. For implementations that support updates, modifications made through the view are reflected in the backing collection. This is a view, not an independent copy.

`SequencedMap` adds corresponding operations such as `firstEntry`, `lastEntry`, `pollFirstEntry`, `pollLastEntry`, `putFirst`, `putLast`, and `reversed`. Example:

```java
import java.util.LinkedHashMap;
import java.util.SequencedMap;

static void showMapOrder() {
    SequencedMap<String, Integer> scores = new LinkedHashMap<>();
    scores.putLast("An", 10);
    scores.putLast("Binh", 9);

    System.out.println(scores.firstEntry());
    System.out.println(scores.reversed());
}
```

Operations that add or remove at either end are optional operations. Immutable collections or implementations that do not support modification may throw `UnsupportedOperationException`; check the mutability of the collection in use.

## 6. Key Encapsulation Mechanism API — JEP 452

A Key Encapsulation Mechanism (KEM) is a technique that uses public-key cryptography so two parties can establish a shared symmetric secret key. The sender uses the receiver's public key to generate a secret key and an encapsulation message. The receiver uses the corresponding private key along with that message to recover the same secret key.

Java 21 provides the `javax.crypto.KEM` API. The example below uses the `DHKEM` algorithm with an `X25519` key pair to illustrate key encapsulation and decapsulation:

```java
import java.security.KeyPairGenerator;
import java.util.Arrays;
import javax.crypto.KEM;

static void exchangeSecret() throws Exception {
    var keyPairGenerator = KeyPairGenerator.getInstance("X25519");
    var receiverKeys = keyPairGenerator.generateKeyPair();

    // Sender: creates a shared secret and sends the encapsulation message.
    var senderKem = KEM.getInstance("DHKEM");
    var encapsulated = senderKem.newEncapsulator(receiverKeys.getPublic())
            .encapsulate();
    var senderSecret = encapsulated.key();

    // Receiver: uses the private key to recover the shared secret.
    var receiverKem = KEM.getInstance("DHKEM");
    var receiverSecret = receiverKem.newDecapsulator(receiverKeys.getPrivate())
            .decapsulate(encapsulated.encapsulation());

    System.out.println(Arrays.equals(
            senderSecret.getEncoded(), receiverSecret.getEncoded()));
}
```

In the example, both parties obtain the same secret key. Real-world applications must authenticate public keys and integrate KEM into an appropriately designed and tested security protocol. KEM alone does not provide a complete authentication protocol, key management, or data encryption; do not build custom cryptographic protocols from standalone primitives.

## 7. Generational ZGC — JEP 439

Generational ZGC extends the Z Garbage Collector by managing the heap in two generations: a young generation for newly allocated objects and an old generation for longer-lived objects. Because most objects are short-lived, ZGC can collect the young generation more frequently and process the old generation at an appropriate cadence.

In JDK 21, Generational ZGC can be enabled with these options:

```bash
java -XX:+UseZGC -XX:+ZGenerational -Xms4g -Xmx4g -jar service.jar
```

ZGC targets applications that require very low GC pause times. In exchange, CPU consumption and overall throughput depend on the workload. Compare it against your current collector using representative load, GC logs, p95/p99 latency, CPU, and memory before adopting it in production.

The `-XX:+ZGenerational` option in the example is a JDK 21 configuration. Do not copy this configuration verbatim to another JDK without checking the documentation for that exact version, because ZGC defaults and options changed in newer JDK releases.

## 8. Operational Note: Dynamic Loading of Java Agents — JEP 451

JDK 21 issues a warning when a Java agent is dynamically loaded into a running JVM, such as through the attach mechanism of monitoring or diagnostic tools. This change prepares for restricting dynamic agent loading in future JDK releases.

Agents loaded at startup using the `-javaagent` option do not produce this warning. When upgrading an application to JDK 21, check whether your APM, profiler, testing tools, or diagnostic tools attach agents to a running process, and update their configuration according to the vendor's guidance.

JEP 451 is a change in JVM behavior and warnings, not a Preview API. It is listed separately so operators are aware of its impact when deploying Java 21.

## 9. Using These Features Without Enabling Preview

All features in this map can be compiled and run with Java 21 without adding `--enable-preview`. Example:

```bash
javac --release 21 -d out src/Main.java
java -cp out Main
```

Check compiler and runtime versions with `javac -version` and `java -version`. If the project uses Maven or Gradle, configure the toolchain/compiler release to 21 so source code and target APIs remain consistent. Do not add `--enable-preview` for the finalized features listed above.

| Need | Feature to Consider |
|---|---|
| Classify data by type and extract record components | Record Patterns, Pattern Matching for `switch` |
| Handle many concurrent I/O-waiting requests | Virtual Threads |
| Operate on first/last elements or iterate a collection in reverse | Sequenced Collections |
| Establish a symmetric key using public-key cryptography | KEM API |
| Reduce GC pause times for suitable workloads | Generational ZGC |
| Investigate warnings about agents attached to a running JVM | JEP 451 and monitoring tool configuration |

## 10. References

- [Oracle — Java Language Changes for Java SE 21](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html)
- [Oracle — Virtual Threads in Java SE 21](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Oracle — Creating Sequenced Collections, Sets, and Maps](https://docs.oracle.com/en/java/javase/21/core/creating-sequenced-collections-sets-and-maps.html)
- [Java SE 21 API — SequencedCollection](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SequencedCollection.html)
- [Java SE 21 API — KEM](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/KEM.html)
- [Oracle — Z Garbage Collector in JDK 21](https://docs.oracle.com/en/java/javase/21/gctuning/available-collectors.html)
- [Oracle — Significant Changes in JDK 21](https://docs.oracle.com/en/java/javase/21/migrate/significant-changes-jdk-release.html)
- [JEP 431 — Sequenced Collections](https://openjdk.org/jeps/431)
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440)
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [JEP 452 — Key Encapsulation Mechanism API](https://openjdk.org/jeps/452)
