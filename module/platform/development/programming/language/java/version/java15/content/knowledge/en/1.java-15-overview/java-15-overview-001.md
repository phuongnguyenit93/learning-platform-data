# Java 15 Capabilities Still Used in Modern Java

> **Goal:** Identify capabilities that appeared, were finalized, or reached important milestones in JDK 15 (09/2020) that developers should still understand and apply on modern JDKs. The focus is on **usage that is stable today**, without re-learning experimental syntax or superseded APIs.

## 1. Putting Java 15 in the Right Context

Java 15 is a six-month feature release, not an LTS release to choose for deploying new projects. Its value lies in the changes that became the foundation for Java 17, Java 21, Java 25, and newer versions. It is important to distinguish between **what was present in Java 15** and **what was already a finalized feature in Java 15**.

| Still-Useful Capability | Status in Java 15 | Modern Approach |
| --- | --- | --- |
| Text blocks (`"""`) | Finalized since JDK 15 (JEP 378) | Use directly to represent multi-line strings |
| Records | Second preview in JDK 15 | Finalized since JDK 16; use for structured data |
| Pattern matching for `instanceof` | Second preview in JDK 15 | Finalized since JDK 16; check type and bind a variable at the same time |
| Sealed classes/interfaces | First preview in JDK 15 | Finalized since JDK 17; restrict the set of subtypes |
| ZGC and Shenandoah | Reached production-ready milestone in JDK 15 | Low-latency GC options; must be benchmarked in practice and checked against the JDK in use |
| EdDSA (`Ed25519`, `Ed448`) | Standardized support in JDK 15 (JEP 339) | Sign/verify digital signatures via Java Cryptography Architecture |
| Hidden classes | Foundational API in JDK 15 (JEP 371) | Intended for frameworks generating bytecode at runtime |
| Off-heap memory access | Incubating API in JDK 15 | Learn the finalized **Foreign Function & Memory API** from JDK 22+, package `java.lang.foreign` |

**Learning path:** Start with text blocks, records, `instanceof` patterns, and sealed types because they directly affect application code. Next, learn garbage collector selection and digital signatures based on system requirements. Hidden classes and FFM are for specialized scenarios. All Java 17+ examples below use **finalized syntax**, with no preview flags required.

## 2. Text Blocks: Readable Multi-Line Strings

A text block uses triple double-quote delimiters. It is useful for JSON, SQL, HTML, multi-line messages, and test data. The result is still an ordinary `String` object, so it can be combined with `formatted`, `strip`, or other string-processing APIs.

~~~java
String json = """
        {
          "name": "Java",
          "release": 15,
          "stable": true
        }
        """;
System.out.print(json);
~~~

The value of `json` contains the lines shown in the example and has a trailing newline character. The compiler strips **common incidental indentation** according to text block rules; the placement of the closing `"""` affects the remaining indentation. If you do not want the trailing newline, you can call `stripTrailing()` (which also removes trailing whitespace) or explicitly process the string according to your data requirements.

In particular, **a text block does not automatically make SQL a safe query**. User-supplied values must still be passed via `PreparedStatement` parameters. Text blocks only make static SQL statements easier to read:

~~~java
String sql = """
        SELECT id, full_name
        FROM customers
        WHERE email = ?
        ORDER BY id
        """;
~~~

**When to use:** multi-line content with a clear layout. **When not to use:** short single-line strings or content that must be dynamically built with complex logic; in those cases, use an appropriate JSON/HTML/SQL builder tool.

## 3. Records: Data Models with Less Boilerplate

A `record` automatically generates a constructor, component accessor methods (`name()` instead of requiring `getName()`), `equals`, `hashCode`, and `toString`. It clearly represents **data values**, typically suited for DTOs, processing results, and structurally immutable messages.

~~~java
record Point(int x, int y) {}

Point point = new Point(3, 4);
System.out.println(point.x());  // 3
System.out.println(point);      // Point[x=3, y=4]
~~~

Records **do not guarantee deep immutability**: if a component holds a mutable list, the data inside that list can still be modified elsewhere. You can protect data at initialization time using a compact constructor:

~~~java
import java.util.List;

record Course(String name, List<String> topics) {
    Course {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is required");
        }
        topics = List.copyOf(topics);
    }
}
~~~

The `Course` snippet illustrates a standalone record declaration in a file with the corresponding import. `List.copyOf` creates a list that cannot be modified through the returned reference; this is still **shallow immutability** if the elements themselves are mutable objects. `List.copyOf` also rejects `null` elements.

**Distinction:** a record is a `final` class type, cannot extend another class, and is unsuitable when an object has mutable identity, a complex lifecycle, or needs to inherit from a business superclass. Do not convert every entity or database model into a record just because the syntax is concise.

## 4. Pattern Matching for `instanceof`: Safe Type Checking and Extraction

Previously, a type check was usually followed by a repetitive cast. Today's stable syntax lets you bind a variable of the exact type as soon as the condition succeeds:

~~~java
static int lengthIfText(Object value) {
    if (value instanceof String text && !text.isBlank()) {
        return text.length();
    }
    return 0;
}
~~~

The variable `text` is only in scope on branches where the compiler proves the type test succeeded (*flow scoping*). When `value` is `null`, the `instanceof` condition evaluates to `false`; no manual cast is needed. Combining conditions with `&&` as above is safe because the right-hand side only runs if the type matched.

**Use cases:** handling multi-type input, integrating legacy APIs that return `Object`, or branching by type within a hierarchy. Do not replace good polymorphic design with very long chains of `instanceof` if each type can implement its own behavior.

## 5. Sealed Types: Controlling Which Types May Extend

A `sealed interface` or `sealed class` explicitly lists the permitted direct subtypes. This is useful for models with a **finite set of cases**: success/failure, business states, command variants, or expression trees. Java 17 standardized this feature.

~~~java
sealed interface PaymentResult permits Paid, Declined {}

record Paid(String transactionId) implements PaymentResult {}
record Declined(String reason) implements PaymentResult {}
~~~

Direct subtypes must specify how they can be extended further: `final`, `sealed`, or `non-sealed`. Records are implicitly `final`, so `Paid` and `Declined` satisfy that contract.

**When to use:** closed domains where all variants are under the control of the same API. **When not to use:** plugin extension points where external applications must add new implementations, because `sealed` intentionally prevents that. Do not treat `sealed` as a security or data-validation mechanism; it only constrains the inheritance structure at compile time and runtime.

## 6. Complete Runnable Example: Four Language Capabilities Working Together

Create a file named **Java15Today.java** with the following content. The program uses text blocks, records, `instanceof` patterns, and a sealed interface with **Java 17+** syntax:

~~~java
public class Java15Today {
    sealed interface Result permits Success, Failure {}
    record Success(String message) implements Result {}
    record Failure(String reason) implements Result {}

    static String describe(Object value) {
        if (value instanceof Success success) {
            return """
                    Status: success
                    Details: %s
                    """.formatted(success.message()).strip();
        }
        if (value instanceof Failure failure) {
            return "Error: " + failure.reason();
        }
        return "Unknown";
    }

    public static void main(String[] args) {
        Result result = new Success("saved");
        System.out.println(describe(result));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 Java15Today.java
java Java15Today
~~~

Expected output:

~~~text
Status: success
Details: saved
~~~

**Reading the flow:** `Result` defines the set of outcomes; `Success` and `Failure` are records carrying data. `describe` uses pattern matching to obtain the exact type of the input value, and a text block to format the output. `formatted` replaces `%s` with the message, while `strip` removes leading/trailing whitespace, including the trailing newline of the text block. Each component has its own role; no preview flags are needed.

**Try extending:** replace `new Success("saved")` with `new Failure("unauthorized")`; the program will print `Error: unauthorized`. Then try adding another valid subtype to `permits` and deciding how to handle it in `describe`.

## 7. Low-Latency Garbage Collectors: ZGC and Shenandoah

JDK 15 marked ZGC (JEP 377) and Shenandoah (JEP 379) as ready for production. What matters today is **choosing a GC based on application characteristics**, rather than memorizing experimental flags from the past.

- **ZGC:** performs most of its work concurrently with application threads to reduce pause times. On modern JDKs, ZGC is a *generational* collector; the activation flag remains `-XX:+UseZGC`.
- **Shenandoah:** also focuses on reducing pauses via concurrent collection; support depends on the JDK distribution, platform, and deployment version.
- **Default GC:** remains a sensible starting point if the application has no special latency requirements; low-latency collectors can trade off throughput, CPU, or other resources.

Example running a real application with ZGC and GC logging enabled:

~~~bash
java -XX:+UseZGC -Xmx2g -Xlog:gc -jar app.jar
~~~

If your JDK build supports Shenandoah, you can evaluate it separately:

~~~bash
java -XX:+UseShenandoahGC -Xmx2g -Xlog:gc -jar app.jar
~~~

`app.jar` is an example filename for a real JAR file. Only use flags accepted by the JDK you are running; do not mechanically copy old GC flags across versions.

**Selection methodology:** (1) run a representative workload with the default configuration, (2) measure p95/p99 latency, throughput, GC time, CPU, and memory, (3) try ZGC/Shenandoah when pauses are an issue, (4) compare under identical load conditions and heap limits. `-Xmx` must be large enough for live data plus allocation headroom while the collector is running. No collector is always optimal for every application; reducing GC pauses does not automatically reduce overall request latency.

## 8. EdDSA: Signing and Verifying Digital Signatures

Java 15 added standard support for **EdDSA**, commonly using **Ed25519** or **Ed448**, through the Java Cryptography Architecture (JCA). This is an asymmetric digital signature: the private key signs data, and the public key verifies the signature. It helps detect tampering and confirms the signature came from the holder of the private key; **it is not used to encrypt data**.

Create the file **EdDsaDemo.java**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class EdDsaDemo {
    public static void main(String[] args) throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair keys = generator.generateKeyPair();
        byte[] message = "Modern Java".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(keys.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(keys.getPublic());
        verifier.update(message);
        System.out.println(verifier.verify(signature));
    }
}
~~~

~~~bash
javac -encoding UTF-8 EdDsaDemo.java
java EdDsaDemo
~~~

Output:

~~~text
true
~~~

In a real system, the verifier must obtain the public key over a trusted channel; a signature that validates against an arbitrary public key **does not by itself prove identity**. Private keys must be protected and rotated according to policy; the exact same byte sequence and algorithm must be used when verifying. Before adopting it, check JCA provider support and key formats in your integration ecosystem.

## 9. Hidden Classes: Understand the Foundational Capability, Do Not Overuse It

JEP 371 introduced the concept of a *hidden class*: a class defined dynamically at runtime that is not designed for ordinary code to reference by binary name like a normal application class. The corresponding foundational API is `MethodHandles.Lookup#defineHiddenClass`.

This is useful when **frameworks** need to generate bytecode or dynamic execution structures, such as lambda implementation mechanisms, proxies, or language tools. Developers writing business code usually **do not need to create hidden classes themselves**. When modeling data, behavior, or extension points, prefer normal classes, interfaces, or records. Hidden classes do not replace permission management, do not make dynamically loaded code trustworthy, and do not mean a class will be immediately reclaimed from memory.

## 10. Foreign Function & Memory API: Use Only the Modern Standard Form

In JDK 15, accessing memory outside the Java heap was still evolving under the incubator mechanism. The concept that remains useful today is **managing off-heap memory regions with explicit lifetimes and interacting with native code**. The API became standard in **JDK 22 (JEP 454)** with the `java.lang.foreign` package; learn this API when you genuinely need to work with native libraries or off-heap data.

Example **that only runs on JDK 22+**, file **ForeignMemoryDemo.java**:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ForeignMemoryDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
            segment.set(ValueLayout.JAVA_INT, 0, 42);
            System.out.println(segment.get(ValueLayout.JAVA_INT, 0));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ForeignMemoryDemo.java
java ForeignMemoryDemo
~~~

Output:

~~~text
42
~~~

`Arena` manages the allocation lifecycle, `MemorySegment` represents the memory region, and `ValueLayout` describes how to read and write data. Once `arena` closes, do not continue accessing segments managed by that arena. For programs that only process regular Java objects, FFM is unnecessary; the heap, collections, and standard APIs are simpler. When calling real native functions, you also need to understand the ABI, memory layout, access permissions, and native access policies of the JDK in use.

## 11. Choosing Capabilities for Real-World Problems

| Need | Priority to Learn and Apply | Self-Check Question |
| --- | --- | --- |
| JSON/SQL/multi-line templates | Text blocks | Are newlines and indentation preserved properly, and is user input separated from static SQL? |
| DTO/response/value object | Records | Does the data truly have value semantics, and has shallow immutability been addressed? |
| Branching by type | `instanceof` pattern | Is the pattern variable's scope proven safe by the compiler? |
| Domain with finite variants | Sealed interfaces/classes combined with records | Is the set of subtypes genuinely closed and controlled by the API? |
| Pause-sensitive service | ZGC or Shenandoah when supported | Do you have latency, throughput, CPU, and heap measurements to compare? |
| Signing messages/artifacts | Ed25519/Ed448 via JCA | Is the public key's origin authenticated and the private key protected? |
| Bytecode-generating framework | Hidden classes | Is there a genuine need for runtime code generation? |
| Native integration/off-heap memory | Standard FFM on JDK 22+ | Are memory lifetimes and native boundaries safely controlled? |

## 12. Common Misconceptions

1. **Seeing a feature in JDK 15 and assuming preview flags are still required today.** Records, `instanceof` patterns, and sealed types were standardized in later releases; on Java 17+, write the stable syntax.
2. **Assuming records are deeply immutable.** Component references are final, but elements of a collection or referenced objects can still be mutated without defensive design.
3. **Using sealed types for APIs that need free extensibility.** A restricted set of subtypes is a design commitment that does not fit every plugin model.
4. **Using a text block and concatenating user input directly into SQL.** Even if the string is readable, SQL injection risks remain; use query parameters.
5. **Assuming ZGC/Shenandoah is always faster.** They optimize pause targets under specific conditions; always measure on real workloads.
6. **Confusing EdDSA with encryption, or trusting a signature merely because verification returns `true`.** Public keys must be managed and authenticated.
7. **Using historical incubator APIs for new code.** For off-heap memory, use the standardized `java.lang.foreign` package matching your current JDK.
8. **Trying to use hidden classes in domain models.** This is an infrastructure tool, not a data type replacement for ordinary classes.

## 13. Self-Practice Exercises and Passing Criteria

- **Exercise 1 (Java 17+):** Write a record `OrderItem(String sku, int quantity)` that rejects `quantity <= 0`, then print a list of items as a text block or formatted string. Passing criterion: invalid values are blocked in the constructor and the code runs without preview flags.
- **Exercise 2 (Java 17+):** Model `sealed interface ApiResult` containing `Ok` and `Error` (using records), and write a method taking `Object` and handling it with `instanceof` patterns. Passing criterion: every branch returns accurate information with no manual casts.
- **Exercise 3 (Modern JDK):** Run the same application under the default GC and ZGC, saving p95/p99 latency, throughput, CPU, heap, and GC logs. Passing criterion: make a data-driven decision, including cases where keeping the default GC is best.
- **Exercise 4 (Java 17+):** Modify one byte of the message in the Ed25519 example after signing and verify again. The expected result is `false`; explain why the signature no longer matches.

**Expected learning outcomes:** Accurately classify the status of each capability in JDK 15 and today; apply the four stabilized language tools; know when low-latency GCs, digital signatures, hidden classes, or FFM are needed; avoid relying on experimental mechanisms that have changed over time.

## Official References for Further Reading

- [Oracle: Java SE 15 Language Changes](https://docs.oracle.com/en/java/javase/15/language/java-language-changes.html) — feature status in JDK 15.
- [Oracle: Java SE 17 Language Changes](https://docs.oracle.com/en/java/javase/17/language/java-language-changes-release.html) — standardization milestone for records, `instanceof` patterns, and sealed types.
- [JEP 378 — Text Blocks](https://openjdk.org/jeps/378); [JEP 395 — Records](https://openjdk.org/jeps/395); [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394); [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409).
- [JEP 377 — ZGC Production](https://openjdk.org/jeps/377); [JEP 379 — Shenandoah Production](https://openjdk.org/jeps/379); [Oracle: Garbage Collection Tuning Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/gctuning/index.html).
- [JEP 339 — Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339); [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371); [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454).
