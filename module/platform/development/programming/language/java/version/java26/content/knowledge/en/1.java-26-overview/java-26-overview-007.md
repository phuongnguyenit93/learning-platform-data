# Boundaries of Java 26 Examples and Preview API Updates in Java 27

*Version status as of November 27, 2026.*

Java 26 reached GA on March 17, 2026; Java 27 reached GA on September 15, 2026. Therefore, "preview in Java 27" describes the status of an individual feature within an already-GA JDK, not that JDK 27 itself is an experimental release. A GA JDK can simultaneously contain stable APIs, preview language features, and incubator modules. [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) · [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)

## 1. Distinguishing Three Statuses Before Writing Examples

| Status | Meaning | How to Use | Should It Be a Production Dependency? |
|---|---|---|---|
| **Final / stable** | Has become an official part of Java SE or the JDK in the stated release. | Use the API per the target JDK documentation; no preview flag needed. | Yes, after checking compatibility and JDK vendor support. |
| **Preview** | Design and implementation are complete enough for trial, but the feature is not yet committed as stable. It may change, continue previewing, or be removed. | Enable at both compile time and runtime using `--enable-preview`; use the exact JDK that released that feature. | Avoid making it a mandatory production dependency; if testing, isolate it and have a replacement plan. |
| **Incubator** | Experimental API provided in a separate module, which may change significantly or be removed. | Add the module via `--add-modules`; usually does not require `--enable-preview` merely because the API is incubating. | Do not treat as a stable Java SE API; only use when accepting upgrade costs. |

Preview and incubator are not two names for the same status. Preview can be language syntax or a preview API in Java SE; incubator APIs are placed in a dedicated named module such as `jdk.incubator.vector`. Read the release notes and API specification of the exact JDK rather than looking only at JEP numbers or introductory articles. [Preview Features – Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) · [JVM Specification – Preview Features](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html)

## 2. Key Boundaries in Java 26

### HTTP Client Support for HTTP/3 Is a Stable Feature

JEP 517 brings HTTP/3 into the standard `java.net.http` API starting in JDK 26. You can select the protocol version via `HttpClient.Version.HTTP_3`; no preview flag or incubator module is needed.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class Http3Example {
    public static void main(String[] args) throws Exception {
        var client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_3)
                .build();

        var request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com"))
                .GET()
                .build();

        var response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Actual protocol: " + response.version());
        System.out.println("HTTP status: " + response.statusCode());
    }
}
```

Three facts must be kept accurate when explaining this example:

- HTTP/3 is not the default version. `HttpClient.newHttpClient()` still prefers HTTP/2 unless configured otherwise.
- HTTP/3 applies only to HTTPS URIs in JDK 26's built-in implementation; this implementation does not use HTTP/3 when requests go through a proxy.
- Selecting HTTP/3 sets the preferred version. The actual protocol still depends on server capability, discovery/connection establishment, TLS, and network configuration. Read `response.version()` and test in the target environment instead of assuming every request travels over HTTP/3.

API sources: [HttpClient – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html) and [HttpClient.Version – Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Version.html).

### Features Still in Experimental Status in Java 26

| Feature | JEP in JDK 26 | Status in JDK 26 |
|---|---:|---|
| Primitive types in patterns, `instanceof`, and `switch` | 530 | Fourth Preview |
| Lazy Constants | 526 | Second Preview |
| Structured Concurrency | 525 | Sixth Preview |
| Vector API | 529 | Eleventh Incubator |
| PEM Encodings of Cryptographic Objects | 524 | Second Preview |

Therefore, a Java 26 example using primitive patterns, `LazyConstant`, `StructuredTaskScope`, or the PEM API must be labeled preview; an example using the Vector API must be labeled incubator. Do not state broadly that all of these features are already stable official APIs of Java 26.

Java 26 also has stable performance improvements such as reducing synchronization between application threads and G1 GC threads (JEP 522), as well as extending AOT Object Caching to work with any garbage collector (JEP 516). These are runtime/JVM changes; they do not turn preview APIs into stable APIs. [JDK 26 Release Notes – Major New Functionality](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)

## 3. Updating Status Accurately When Moving to Java 27

JDK 27 continues the experimental tracks from Java 26. An increasing preview/incubator count does not mean the API is already stable.

| Feature | Java 26 | Java 27 | How to Label in Java 27 Examples |
|---|---|---|---|
| Primitive types in patterns, `instanceof`, `switch` | JEP 530 – Preview 4 | JEP 532 – Preview 5 | Preview language feature |
| Lazy Constants | JEP 526 – Preview 2 | JEP 531 – Preview 3 | Preview API |
| Structured Concurrency | JEP 525 – Preview 6 | JEP 533 – Preview 7 | Preview API |
| Vector API | JEP 529 – Incubator 11 | JEP 537 – Incubator 12 | Incubator API `jdk.incubator.vector` |
| PEM Encodings of Cryptographic Objects | JEP 524 – Preview 2 | JEP 538 – Preview 3 | Preview API |

JDK 27 also includes finalized changes that do not require enabling preview:

- **JEP 527 – Post-Quantum Hybrid Key Exchange for TLS 1.3:** adds post-quantum hybrid key exchange for TLS 1.3. Applications using `javax.net.ssl` APIs can benefit from the JDK's default configuration; compatibility with servers, middleboxes, and system TLS policies still needs testing.
- **JEP 523 – Make G1 the Default Garbage Collector Across All Environments:** changes the runtime's default selection; does not mean every application achieves better latency or throughput without measurement.
- **JEP 534 – Compact Object Headers by Default:** changes HotSpot's object header layout; on 64-bit architectures, smaller headers can reduce heap consumption. Applications should be benchmarked, and agents, profilers, or tools relying on runtime internals must be checked.
- **JEP 536 – JFR In-Process Data Redaction:** adds the ability to redact sensitive data in JDK Flight Recorder recordings before data leaves the process.

HTTP/3 from JEP 517 has been a stable API since Java 26; do not classify it in Java 27's new preview group. The official JDK 27 list confirms four preview features and one incubator feature in this core group of improvements. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) · [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)

## 4. Preview Language Examples Must Be Tied to the Exact JDK

Primitive patterns allow using primitive types in pattern contexts while extending `switch` and `instanceof` to work with primitive types. The following snippet demonstrates `switch` syntax with `double` in JDK 27:

```java
public class PrimitivePatternPreview {
    static String describe(double value) {
        return switch (value) {
            case 0d -> "zero";
            case double n when n > 0d -> "positive";
            case double n when n < 0d -> "negative";
            default -> "NaN";
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(12.5d));
        System.out.println(describe(-3d));
        System.out.println(describe(Double.NaN));
    }
}
```

This remains in preview in JDK 27 (JEP 532). The corresponding syntax appeared in Java 26 under JEP 530, yet the preview version number and language rules must be determined by the JDK used to compile.

```bash
# Terminal using javac and java from JDK 26
javac --enable-preview --release 26 -d out26 PrimitivePatternPreview.java
java --enable-preview -cp out26 PrimitivePatternPreview

# Terminal using javac and java from JDK 27
javac --enable-preview --release 27 -d out27 PrimitivePatternPreview.java
java --enable-preview -cp out27 PrimitivePatternPreview
```

These two command groups are two independent compilations. Do not take a class file compiled with JDK 26 preview and run it on JDK 27, or vice versa. `--enable-preview` must be enabled in both compiler and runtime, using the exact release that defined that preview. The JDK 27 compiler cannot be used to enable JDK 26 preview features by passing `--release 26`.

## 5. Java 27 Preview API Examples May Have Changed Signatures

Structured Concurrency illustrates why preview examples should not be copied verbatim from a previous release. In Java 27, `StructuredTaskScope` has three type parameters and the default `join()` policy uses `ExecutionException`. Java 26 documentation describes a two-type-parameter signature and `FailedException` for the default failure flow. Use the target JDK's API specification when writing code.

Condensed example per the Java 27 API:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static Profile loadProfile(String id)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.<Object>open()) {
        var user = scope.fork(() -> loadUser(id));
        var orders = scope.fork(() -> loadOrders(id));

        scope.join();
        return new Profile(user.get(), orders.get());
    }
}
```

The example above assumes `loadUser`, `loadOrders`, and `Profile` are already defined. `fork` runs subtasks inside the scope; `join` waits according to the scope's policy; once `join` succeeds, the program retrieves results from each subtask. Because this is a preview API in JDK 27, the example must be compiled and run using JDK 27 with preview enabled.

Other preview APIs in JDK 27 include:

- `java.lang.LazyConstant`: holds a value initialized at most once; the API remains in preview even though the goal is for the JVM to optimize it as a constant after initialization.
- `java.security.BinaryEncodable` and related PEM APIs: support representing and encoding/decoding key material, certificates, and cryptographic data in PEM format; still in preview.
- `java.util.concurrent.StructuredTaskScope`: API for coordinating concurrent task groups; still in preview.

API sources: [StructuredTaskScope – Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) · [LazyConstant – Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html) · [BinaryEncodable – Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/BinaryEncodable.html).

## 6. Vector API Is Incubator, Not Preview

In JDK 27, the Vector API still resides in the `jdk.incubator.vector` module (JEP 537). When compiling and running, explicitly add the module:

```bash
javac --add-modules jdk.incubator.vector -d out VectorExample.java
java --add-modules jdk.incubator.vector -cp out VectorExample
```

Do not add `--enable-preview` merely because the Vector API is incubating. If the same program also uses a separate preview feature, then preview must be enabled separately for the exact JDK. Incubator modules may change names, signatures, or be removed in a later release; do not place them in a library's public API contract unless you accept the compatibility risk.

## 7. Compilation Rules and Version Checks

Follow these rules when creating examples, configuring IDEs, or setting up build pipelines:

| Target | Compiler | Runtime |
|---|---|---|
| Stable Java 26 APIs | JDK 26; `--release 26` can be used | JDK compatible with the bytecode/APIs used |
| Java 26 Preview | JDK 26 with `--enable-preview --release 26` | JDK 26 with `--enable-preview` |
| Java 27 Preview | JDK 27 with `--enable-preview --release 27` | JDK 27 with `--enable-preview` |
| Java 27 Vector API Incubator | JDK 27 with `--add-modules jdk.incubator.vector` | JDK 27 with `--add-modules jdk.incubator.vector` |
| Stable Java 27 APIs | JDK 27; `--release 27` can be used | JDK compatible with the bytecode/APIs used |

Before concluding an example runs properly, verify both tools in the same environment:

```bash
java -version
javac -version
```

For preview features, class files carry a marker tied to the exact release's preview. The JVM can only load that class file when running the same Java SE version with preview enabled. Therefore, do not treat `--enable-preview` as a backward-compatibility switch or a way to keep preview APIs running across JDK versions.

## 8. How to Label and Upgrade Examples in Documentation

- Explicitly state **JDK 26 stable**, **JDK 26 4th preview**, **JDK 27 5th preview**, or **JDK 27 12th incubator** right next to the example. Avoid vague labels like "modern Java."
- Record the corresponding JEP and JDK version. If a feature is previewed again, update the JEP for the new release and re-verify the API, syntax, exceptions, and compiler/runtime settings.
- Keep preview examples in a separate experimental section. For real-world applications, prefer stable APIs; if testing preview is unavoidable, wrap it behind an adapter, pin the toolchain, run regression tests, and prepare a migration path.
- For incubator APIs, record both the module name and the `--add-modules` flag. Do not confuse an incubator module with a standard module just because both are shipped in the JDK.
- When upgrading the runtime, check source compatibility, binary compatibility, and behavioral compatibility; update libraries, plugins, agents, and JVM flags. Re-measure GC, heap, latency, TLS, and JFR recording behavior in a representative environment.
- For HTTP/3, verify the actual protocol and test HTTPS, proxy, TLS, and servers that do not support HTTP/3.
- For JDK 27, verify the impact of default G1, Compact Object Headers, and post-quantum TLS via benchmarks and compatibility tests. Do not infer performance or compatibility from feature descriptions alone.

## References

1. [Oracle – Consolidated JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)
2. [Oracle – Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
3. [Oracle – Preview Features, Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
4. [Oracle – Primitive Types in Patterns, instanceof, and switch, Java 27](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html)
5. [Oracle API – HttpClient, Java 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
6. [Oracle API – StructuredTaskScope, Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
7. [Oracle Migration Guide – Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
8. [Java Virtual Machine Specification, Java SE 27 – Preview Features](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html)
