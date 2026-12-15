# Java 15 — Text Blocks, Dynamic Code Generation with Hidden Classes, EdDSA Signatures, and Garbage Collectors

## Objectives and Scope

This lesson belongs to the **Orientation** group for Java 15. The four topics below have become foundational features or practical capabilities in modern JDKs: writing multi-line strings with **Text Blocks**, defining classes for dynamic code generation with **Hidden Classes**, signing and verifying signatures with **EdDSA**, and selecting **ZGC/Shenandoah** for low GC latency requirements. The content focuses on APIs, mechanisms, and usage patterns that remain valuable today. Examples use Java 15 or newer, without enabling preview features.

| Topic | Standardized or Production-Ready in Java 15 | Use Cases Today |
| --- | --- | --- |
| Text Blocks (JEP 378) | Official multi-line string syntax | JSON, SQL, HTML, messages, and text templates embedded in Java |
| Hidden Classes (JEP 371) | API for defining hidden classes from bytecode | Frameworks, proxies, lambdas, and runtime code generators |
| EdDSA (JEP 339) | Ed25519/Ed448 signature support in Java Security | Signing messages, configurations, releases, or exchanged data |
| ZGC (JEP 377), Shenandoah (JEP 379) | Two low-latency garbage collectors ready for production | Services with strict response latency requirements |

**Distinguish from the start:** Text Blocks are source-code syntax for `String` literals; Hidden Classes are a runtime tool for bytecode; EdDSA is asymmetric-key cryptography; GC manages memory. They solve four independent problems, even though they are mentioned together in Java 15.

## 1. Text Blocks: Readable and Maintainable Multi-Line Strings

### 1.1. Syntax, Data Type, and Actual Output

A text block starts with three double quotes `"""` followed by a **mandatory newline**, and ends with `"""`. The resulting value is still an ordinary `String` object: it can be passed into existing APIs and have `formatted(...)`, `stripIndent()`, or `replace(...)` called on it—there is no new string type.

**File `TextBlocksDemo.java`** (verified to compile with `javac --release 15`):

~~~java
public class TextBlocksDemo {
    public static void main(String[] args) {
        String json = """
            {
              "name": "Lan",
              "active": true
            }
            """;

        System.out.println(json.contains("\"name\": \"Lan\""));
        System.out.println(json.endsWith("\n"));

        String line = """
            Java \
            15\
            """;
        System.out.println(line.equals("Java 15"));

        String padded = """
            A\s
            """;
        System.out.println(padded.equals("A \n"));
    }
}
~~~

Compile and run:

~~~bash
javac --release 15 TextBlocksDemo.java
java TextBlocksDemo
~~~

Expected output:

~~~text
true
true
true
true
~~~

Explanation of each check:

- Double quotes inside the JSON content do not need escaping; the text block still contains `"name": "Lan"`.
- When the closing `"""` is on its own line, the resulting string has a trailing `\n` newline character.
- A `\` immediately before a source line break joins two lines into one logical line; the example produces exactly `Java 15`.
- `\s` produces a literal space, even at the end of a line; in the example, the string equals `"A \n"`.

### 1.2. How the Compiler Handles Whitespace

Do not guess the number of spaces simply by counting indentation in Java source code. Text block processing follows important rules:

1. Normalize source line terminators to `\n`.
2. Strip **common incidental indentation**, based on the lines and the position of the closing delimiter. This lets you indent Java code blocks without forcing the string to keep all that indentation.
3. Strip trailing spaces on each line according to text block rules, and only then interpret escape sequences such as `\s` and `\` + newline.

For example, when you need to preserve an exact number of spaces in a payload, verify with `equals`, `length`, or by printing delimiters; do not rely on how an editor displays it. If you need to keep a trailing space on a line, add `\s`. If you do not want a trailing `\n`, place the closing delimiter right after the appropriate content or apply an explicit `String` transformation.

### 1.3. Practical Usage and Safety Boundaries

Text Blocks are well suited for sample JSON, emails, multi-line SQL, test HTML, and unit-test fixtures:

~~~java
String sql = """
    SELECT id, full_name
    FROM users
    WHERE status = ?
    ORDER BY id
    """;

String message = """
    Hello %s,
    Order #%s has been processed.
    """.formatted("Lan", "A103");
~~~

The snippet above illustrates string construction and **is not a standalone program**. When executing SQL, pass dynamic values through `PreparedStatement` and `?` parameters; text blocks **do not automatically** prevent SQL injection. When generating JSON containing user data, use a JSON serialization library to escape characters properly rather than concatenating strings manually. For HTML, apply context-appropriate encoding before rendering untrusted data.

Common mistakes:

- Assuming text blocks strip every `\n` or preserve every space: check the closing delimiter position and escapes.
- Assuming text blocks replace a template engine or JSON serializer: they only make source code easier to read.
- Using `\u0020` to try to preserve trailing spaces: Unicode escapes are processed early and do not behave like `\s`.
- Using a text block for a short single-line string without improving readability: `"..."` is usually simpler.

## 2. Dynamic Code: Hidden Classes Support Runtime Bytecode Generation

### 2.1. When Does a Class Need to Be Generated Dynamically?

In proxy libraries, frameworks, lambda runtimes, or code generators, a program may need to generate bytecode to implement behavior known only at runtime. Defining countless classes with normal names can cause name collisions and complicate lifecycle management. A **Hidden Class** is a class defined by the JVM from a byte array in `.class` format, without a normal binary name that other bytecode can reference directly.

Core API:

- `MethodHandles.lookup()` obtains a `Lookup` bound to the current access-control context.
- `Lookup.defineHiddenClass(byte[], boolean, ClassOption...)` defines a hidden class from a valid classfile and returns a `Lookup` for that class.
- `lookupClass()` retrieves the hidden class's `Class<?>` object; `Class.isHidden()` indicates whether a class is hidden.
- `Class.forName(hidden.getName())` is not the way to look up a hidden class again. The component that creates the class must retain the needed `Class`, `Lookup`, or `MethodHandle` reference.

Important requirements: the bytecode must be valid and belong to the same runtime package appropriate for the `Lookup` class; the `Lookup` must have all required access privileges. If bytecode comes from an untrusted source, do not treat using a hidden class as a sandbox or security boundary.

### 2.2. Standalone Example: Using Compiled Bytecode to Create a Hidden Class

The following example intentionally reads bytecode from a compiled nested class to focus on the `defineHiddenClass` mechanism. In real frameworks, those bytes are typically generated at runtime using a bytecode generator.

**File `HiddenClassDemo.java`:**

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;

public class HiddenClassDemo {
    public static class Action implements Runnable {
        public Action() {}

        @Override
        public void run() {
            System.out.println("Action invoked");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes;
        try (InputStream in = HiddenClassDemo.class
                .getResourceAsStream("HiddenClassDemo$Action.class")) {
            if (in == null) {
                throw new IllegalStateException("Class bytes not found");
            }
            bytes = in.readAllBytes();
        }

        Class<?> hidden = MethodHandles.lookup()
                .defineHiddenClass(bytes, true)
                .lookupClass();

        Runnable action = (Runnable) hidden
                .getDeclaredConstructor()
                .newInstance();

        action.run();
        System.out.println("isHidden=" + hidden.isHidden());
    }
}
~~~

Compile and run in the same directory as the source file:

~~~bash
javac --release 15 HiddenClassDemo.java
java HiddenClassDemo
~~~

Output:

~~~text
Action invoked
isHidden=true
~~~

`javac` produces both `HiddenClassDemo.class` and `HiddenClassDemo$Action.class`. `getResourceAsStream` reads the bytecode of `Action`; `defineHiddenClass` creates an independent runtime type marked as hidden; the program uses the resulting `Class<?>` object to instantiate it and invoke `Runnable.run()`. This example demonstrates the mechanism, not a requirement for business applications to create hidden classes themselves.

### 2.3. Lifecycle, Access Control, and Misconceptions

- By default, a hidden class can be unloaded when no longer referenced, even while its class loader remains alive; **there is no guarantee of immediate unloading**. The `ClassOption.STRONG` option ties its lifecycle more strongly to the class loader.
- `ClassOption.NESTMATE` allows a hidden class to join the same nest so it can access `private` members under nestmate rules. Use it only when a framework genuinely needs that access.
- A hidden class is still a real Java type that can implement interfaces and be accessed via reflection/Method Handles if you hold its `Class`; "hidden" refers only to its naming/linking properties, **not that the code is encrypted or completely secret**.
- Do not use hidden classes in place of ordinary `class`/`interface` declarations in business logic. Most applications only consume libraries; let frameworks handle generating, caching, and releasing classes.
- Generating too many classes or holding long-lived references to `Class`/`MethodHandle` can still consume metadata memory. Monitor metaspace and object lifetimes; do not assume "hidden" means "zero resource cost".

## 3. EdDSA Digital Signatures: Signing Data and Detecting Tampering

### 3.1. Purpose and Algorithms

**EdDSA** (Edwards-curve Digital Signature Algorithm) is a family of asymmetric digital signature algorithms; Java 15 added support for **Ed25519** and **Ed448** through the Java Cryptography Architecture (JCA). Two frequently used components:

- `KeyPairGenerator.getInstance("Ed25519")` generates a key pair: a `private` key for signing and a `public` key for verification.
- `Signature.getInstance("Ed25519")` handles `initSign` → `update` → `sign` and `initVerify` → `update` → `verify`.

This is **signing**, not content encryption: signing does not conceal the message; it lets the verifier detect whether data has been modified and check whether the signature matches the chosen public key. To authenticate the signer's identity, you need a **mechanism to trust the public key** (certificates, securely distributed keys, trusted key lists, etc.). Do not confuse Ed25519 with X25519: X25519 is typically used for key agreement, not as an equivalent `Signature` algorithm.

### 3.2. Standalone Example: Signing Original Data and Verifying Modified Data

**File `Ed25519Demo.java`:**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.*;

public class Ed25519Demo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        byte[] original =
                "valid data".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(original);
        byte[] digitalSignature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(original);
        System.out.println(
                "original=" + verifier.verify(digitalSignature));

        verifier.initVerify(pair.getPublic());
        verifier.update(
                "modified data".getBytes(StandardCharsets.UTF_8));
        System.out.println(
                "changed=" + verifier.verify(digitalSignature));
    }
}
~~~

~~~bash
javac --release 15 Ed25519Demo.java
java Ed25519Demo
~~~

Output:

~~~text
original=true
changed=false
~~~

The signature is computed over the bytes of the original message; when the input data is altered, `verify` returns `false`. Because a new key pair is generated on each run, the signature bytes differ between runs, but the two boolean outputs above are expected for the same key pair within one run.

### 3.3. Applying It Safely in Systems

- Use the exact same algorithm for signing and verification, along with the same byte sequence and encoding; agree on a canonical data representation when signing JSON or files.
- Protect the **private key** with an appropriate keystore or key management service. Never log private keys or secret material, and never hard-code private keys in source code.
- The recipient must verify that the **public key belongs to the trusted party**. If anyone can substitute the public key accompanying the data, signature verification loses its authentication value.
- Sign all data that needs protection, including important metadata such as document ID, version, and context if the protocol requires it. Account for replay attacks in protocol design; a valid signature from an old message can still validate if nonces/timestamps and anti-replay rules are missing.
- Verify provider/JDK support for the algorithm in your deployment environment. Do not treat digital signatures as a substitute for TLS, authorization, or encryption.

## 4. Garbage Collectors: G1, ZGC, Shenandoah, and Measurement-Driven Decisions

### 4.1. What GC Solves and Does Not Solve

A garbage collector automatically identifies objects that are **no longer reachable** to reclaim heap memory. It manages Java object memory, but it does not automatically close files, sockets, or database connections; use `try-with-resources`/`close()` for lifecycle-bound resources. GC cannot fix memory leaks caused by caches, listeners, or static references keeping objects alive indefinitely, and it does not guarantee an application will never encounter `OutOfMemoryError`.

Key metrics when choosing a GC:

- **Pause latency**: how long application threads stop due to GC activity, critical for request p95/p99/p99.9.
- **Throughput**: the share of application work completed per given CPU/time budget.
- **Footprint/headroom**: live heap size, allocation rate, and spare CPU/RAM needed for GC to work concurrently.
- **Stability under real load**: heap size, core count, object allocation patterns, container pressure, and memory limits.

No GC optimizes every metric at once; "low pause" does not mean there are never any stop-the-world pauses.

### 4.2. Practical Options Today

| Collector | Key Characteristics | When to Consider |
| --- | --- | --- |
| **G1** | Default GC in many HotSpot server configurations, balancing throughput and pause goals | Starting point for most services; measure before switching |
| **ZGC** | Performs most collection work concurrently, prioritizing low latency and supporting large heaps | Services sensitive to p99 latency with adequate CPU/RAM budget |
| **Shenandoah** | Concurrent GC that reduces pause times even on large heaps | Pause-sensitive workloads when supported by the JDK/distribution and validated by real testing |

**Still-useful Java 15 milestone:** ZGC (JEP 377) and Shenandoah (JEP 379) reached production-ready status. In modern JDKs, implementation details have continued to evolve: **since JDK 24, ZGC uses the generational model**, and the old `ZGenerational` option has been removed. Therefore, on JDK 24 and later, enable ZGC with `-XX:+UseZGC` and **do not** copy old instructions about enabling/disabling `ZGenerational`. Shenandoah also offers a generational mode on applicable JDKs, though defaults and availability depend on version and distribution; check the documentation of the JDK you are deploying.

### 4.3. Running and Observing on a Supported JDK

Assuming `Ed25519Demo.java` from the previous section is already compiled, you can use the following commands to run the same program with different collectors. **Run each command separately** to compare; do not combine multiple collector flags in the same JVM invocation.

G1:

~~~bash
java -Xms256m -Xmx1g -XX:+UseG1GC -Xlog:gc -cp . Ed25519Demo
~~~

ZGC:

~~~bash
java -Xms256m -Xmx1g -XX:+UseZGC -Xlog:gc -cp . Ed25519Demo
~~~

Shenandoah, when supported by your JDK build:

~~~bash
java -Xms256m -Xmx1g -XX:+UseShenandoahGC -Xlog:gc -cp . Ed25519Demo
~~~

Each run of the Ed25519 code still prints `original=true` and `changed=false`; the GC log lines vary by collector, JVM version, machine, and workload, so **there is no fixed GC stdout** to memorize. Small programs usually do not trigger many GC cycles; for a real evaluation, run a service or load test with production-like object allocation.

For more detailed diagnostics, use the JVM's unified logging syntax:

~~~bash
java -Xms256m -Xmx1g -XX:+UseZGC \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -cp . Ed25519Demo
~~~

The trailing `\` in the command block above is a Unix shell line continuation. On Windows PowerShell, enter it on **one line** or use PowerShell's line-continuation syntax; do not copy the `\` as a Java argument. The `gc.log` file is diagnostic output, not a QA assertion about application output.

Inspect logs for GC timing/frequency, pauses, heap before and after collection, and allocation pressure. Combine this with measuring request p95/p99 latency, throughput, CPU, RSS, and live set. You can use Java Flight Recorder (JFR), JDK Mission Control, or suitable observability tools; any single metric in isolation can easily mislead.

### 4.4. Process for Selecting and Tuning a Collector

1. **Start with a sensible JVM configuration and measure a baseline** under representative load: request rate, latency percentiles, CPU/RAM, heap usage, GC pauses, and collection counts.
2. **Clarify the goal:** if the system does not violate pause limits, keeping the current collector may be better. If p99 is degraded by GC, test ZGC or Shenandoah on the target JDK release.
3. **Provide adequate headroom:** size `-Xmx` according to physical RAM and off-heap memory needs; concurrent GCs need memory and CPU headroom to collect while serving application threads. `-Xms` and `-Xmx` serve different roles—do not apply a rigid formula to every environment.
4. **Change one set of variables at a time:** identical workload, test duration, and resources, then compare p99, throughput, CPU, and footprint. Record the exact JDK version and collector in the results.
5. **Address root causes:** reduce unnecessary allocations, bound caches, close resources, and inspect heap dumps when leaks occur. Switching GCs does not replace fixing object creation/retention behavior.

Common mistakes include choosing ZGC merely because you heard it is "faster", assuming lower pause times always mean higher throughput, looking only at GC count while ignoring total overhead, forcing `System.gc()` to "free memory immediately", or copying GC flags from an old JDK to a new JDK without checking. GC flags and modes can change across releases; always verify on the runtime in use.

## 5. Connecting to Real-World Java Projects

A service application can use all four topics simultaneously across four separate layers of responsibility:

1. The data-construction layer uses **Text Blocks** to keep SQL/JSON templates readable; real input values still go through parameterized APIs or serializers.
2. Runtime frameworks may generate **Hidden Classes** for dynamic calls or proxies. Development teams understand them to diagnose class loading/metaspace, and typically do not manipulate bytecode directly.
3. Document-publishing services use **Ed25519** to sign a deterministic byte representation; recipients verify it with a trusted public key before accepting.
4. The service runs on **G1/ZGC/Shenandoah** based on latency targets and load-test measurements; this is a JVM operations decision that does not directly affect string syntax or signature algorithms.

### Self-Check

**Question 1.** Does a Text Block automatically make a SQL query safe against SQL injection?  
**Answer:** No. It is only `String` literal syntax; use `PreparedStatement` with parameters for dynamic data.

**Question 2.** Does creating a Hidden Class make it safe to run arbitrary bytecode from the Internet?  
**Answer:** No. Hidden Classes are a class-definition/linking mechanism, not a sandbox; bytecode and permissions must still be controlled.

**Question 3.** Is `verify(signature) == true` sufficient to authenticate the sender's identity?  
**Answer:** Not if the public key is not securely bound to the right party or if the protocol lacks replay protection.

**Question 4.** Does ZGC mean the application will never experience any GC pauses?  
**Answer:** No. ZGC reduces pauses through concurrent processing, yet you still must monitor latency, CPU, and heap headroom.

**Question 5.** On JDK 24+, which flag should be used to enable ZGC?  
**Answer:** `-XX:+UseZGC`; avoid outdated guides referencing `ZGenerational`, as that option has been removed.

## Official References

- [JEP 378 — Text Blocks](https://openjdk.org/jeps/378) and [Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/15/text-blocks/index.html)
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371) and [MethodHandles.Lookup API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [JEP 339 — Edwards-Curve Digital Signature Algorithm](https://openjdk.org/jeps/339) and [Java Security Standard Algorithm Names](https://docs.oracle.com/en/java/javase/26/docs/specs/security/standard-names.html)
- [JEP 377 — ZGC Production](https://openjdk.org/jeps/377), [JEP 379 — Shenandoah Production](https://openjdk.org/jeps/379)
- [Oracle JDK 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html), [JDK 26 — Available Collectors](https://docs.oracle.com/en/java/javase/26/gctuning/available-collectors.html), and [JDK 26 java command options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
