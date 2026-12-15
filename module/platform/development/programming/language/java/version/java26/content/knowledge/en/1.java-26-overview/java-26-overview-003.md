# Map of Java 26 Features Still Applicable in the Current JDK

> **Update milestone: 2026-11-27.** JDK 27 was officially released on 2026-09-15 and is the current feature release; JDK 25 is the current LTS release according to the Oracle roadmap. JDK 26 is a non-LTS release and has been superseded by JDK 27 in Oracle's release cycle. This lesson examines improvements starting in JDK 26 that remain usable in JDK 27, while updating API statuses for JDK 27. The most recent Oracle JDK patch published at the time of update is 27.0.1.1 on 2026-11-17; for Temurin, Corretto, Azul, or other distributions, check each vendor's update schedule.

## 1. How to Read the Feature Map

The following three statuses determine how a feature should be introduced into a project:

| Status | Meaning | How to Use |
|---|---|---|
| **Final / stable** | Has become an official JDK API or behavior. | Can be used in standard applications after verifying the runtime version and compatibility. |
| **Preview** | Design is under public trial; API or syntax may change or be removed. | Only enable intentionally, pin the JDK version when compiling and running, and do not treat as a stable API contract. |
| **Incubator** | API is under development in an incubator module; may change or be removed. | Experiment under controlled conditions, declare the module explicitly, and prepare an alternative plan. |

| Group | Introduced in JDK 26 | Status in JDK 27 |
|---|---|---|
| HTTP/3 in HttpClient | JEP 517 | **Stable**; the HTTP_3 API remains in Java 27. |
| Primitive types in patterns, instanceof, and switch | JEP 530, 4th preview | **5th Preview**, JEP 532. |
| Structured Concurrency | JEP 525, 6th preview | **7th Preview**, JEP 533; the API has continued to change. |
| Vector API | JEP 529, 11th incubator | **12th Incubator**, JEP 537. |
| Lazy Constants | JEP 526, 2nd preview | **3rd Preview**, JEP 531. |
| PEM Encodings | JEP 524, 2nd preview | **3rd Preview**, JEP 538; API types have changed. |
| G1 and AOT object cache | JEP 522 and JEP 516 | Improvements from JDK 26 remain; JDK 27 adds G1 as default across all environments and compact object headers by default. |
| Security | HPKE, ML-DSA for JAR signing, final field mutation warnings | These foundations remain in use; JDK 27 adds hybrid key exchange for TLS 1.3 and JFR redaction. |

Key point to remember: a feature being introduced in Java 26 does not mean its status is already stable. Primitive patterns, Structured Concurrency, Vector API, Lazy Constants, and PEM are still not stable APIs in JDK 27.

## 2. HTTP/3 with HttpClient

JEP 517 adds HTTP/3 to the built-in HTTP Client API in the **java.net.http** module. Starting in JDK 26, the **HttpClient.Version** enum has the value **HTTP_3**; this value still exists in JDK 27. Applications can use HTTP/1.1, HTTP/2, or HTTP/3 through the same HttpClient model.

Example selecting HTTP/3 at the client level:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class Http3Example {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_3)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
    }
}
```

**HTTP/3 is not selected by default.** The snippet above sets the preferred version; the actual version must be verified via **response.version()**. When testing, ensure:

- The URI uses HTTPS. HTTP/3 is not used for URIs with the HTTP scheme.
- The server and network allow QUIC connections over UDP; merely enabling the HTTP_3 enum cannot turn an HTTP/1.1 or HTTP/2 server into an HTTP/3 server.
- According to the JDK's default implementation, HTTP/3 is not used when the client goes through a proxy.
- Custom SSLContext or SSLParameters may be incompatible with HTTP/3; in some configurations, the JDK may throw UnsupportedProtocolVersionException.

Do not assume every request will always go over HTTP/3 just because the client set the preferred version. Test proxied environments, firewalled environments, and real endpoints. If the application needs compatibility across multiple servers, log the actual protocol version and handle connection errors per application policy.

## 3. Primitive Types in Pattern Matching

Pattern matching for reference types, record patterns, and switch patterns already have stable parts from earlier Java releases. What is new in JDK 26 is extending pattern matching to **primitive types**. This feature began with JEP 530 in 4th preview in JDK 26 and continues as 5th preview, JEP 532, in JDK 27.

Example using a primitive type pattern and guard in switch:

```java
static String classify(float value) {
    return switch (value) {
        case 0.0f -> "zero";
        case float number when number > 0.0f && number <= 10.0f ->
                "small-positive";
        case float number -> "other";
    };
}
```

Primitive patterns can also be used with instanceof and primitive components of a record:

```java
float value = 1000.01f;

if (value instanceof double widened) {
    System.out.println("Safe widening: " + widened);
}

record Measurement(double value) {}

Measurement measurement = new Measurement(34.5f);
if (measurement instanceof Measurement(float measured)) {
    System.out.println("Measured value: " + measured);
}
```

JDK 27 extends switch to accept all primitive types, including boolean, long, float, and double, along with their corresponding boxed types. For pattern conversions, the crucial condition is that the conversion must be safe: without loss of information and without throwing exceptions. For instance, float can be widened to double, whereas converting float to int cannot be considered a safe conversion in a pattern.

This is still a preview feature. Syntax, conversion rules, and dominance checks in switch may continue to be adjusted. Do not enable preview just to use switch or pattern matching stabilized in previous releases; only enable it when code actually uses the new primitive patterns.

## 4. Structured Concurrency

Structured Concurrency groups related subtasks into a scope with a clear lifecycle. The parent task creates subtasks, awaits results, and handles errors within the same structure. When one subtask fails, the join policy can cancel the remaining tasks; the scope closes once all subtasks have finished.

JDK 26 had JEP 525, 6th preview. In JDK 27, the feature continues in 7th preview with JEP 533. The API has changed across preview rounds, so the example below uses the JDK 27 API shape:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record Dashboard(String profile, String orders) {}

static Dashboard loadDashboard(String customerId)
        throws InterruptedException, ExecutionException {

    try (var scope = StructuredTaskScope.open()) {
        var profile = scope.fork(
                () -> ProfileService.fetch(customerId)
        );
        var orders = scope.fork(
                () -> OrderService.fetchSummary(customerId)
        );

        scope.join();

        return new Dashboard(profile.get(), orders.get());
    }
}
```

In the example, two service calls run concurrently; the thread owning the scope awaits results using join and then aggregates them. With JDK 27's default joiner, join completes when all tasks succeed and throws ExecutionException if a task fails. The scope cancels remaining tasks on error. Closing the scope still waits for child threads to terminate, so subtasks must respond properly to interruption.

Virtual threads have been a stable feature since Java 21; **StructuredTaskScope is still in preview**. Do not confuse the statuses of these two features. In JDK 27, StructuredTaskScope has three type parameters and a different join exception type; code written for the preview in JDK 26 should not be copied verbatim to JDK 27. Read the API docs for the exact version and recompile.

## 5. Vector API

The Vector API expresses operations over multiple elements at once following the SIMD (Single Instruction, Multiple Data) model. When supported by the hardware and JVM, vector operations can be compiled into appropriate SIMD instructions. The API resides in the **jdk.incubator.vector** module.

The Vector API is 11th incubator in JDK 26 and 12th incubator in JDK 27. It is not yet a stable Java SE API. The following example multiplies two float arrays, processing elements as vectors and handling the remainder with a scalar loop:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

final class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException(
                    "All arrays must have the same length"
            );
        }

        int i = 0;
        int bound = SPECIES.loopBound(a.length);

        for (; i < bound; i += SPECIES.length()) {
            var left = FloatVector.fromArray(SPECIES, a, i);
            var right = FloatVector.fromArray(SPECIES, b, i);
            left.mul(right).intoArray(result, i);
        }

        for (; i < a.length; i++) {
            result[i] = a[i] * b[i];
        }
    }
}
```

When using the classpath, add the module at both compile time and runtime:

```text
javac --add-modules jdk.incubator.vector VectorMultiply.java
java --add-modules jdk.incubator.vector Main
```

If the application uses the module system, declare **requires jdk.incubator.vector** in module-info.java. The Vector API does not need the **--enable-preview** flag; the required flag is **--add-modules jdk.incubator.vector**.

Use **SPECIES_PREFERRED** so the JVM selects a vector size suited to the platform. Always provide a scalar path for remaining elements. The Vector API does not guarantee every operation will be faster: effectiveness depends on CPU, data size, memory access patterns, and JIT vectorization capabilities. Benchmark on deployment hardware. Because this is an incubator API, avoid letting types from this module become hard-to-change public contracts for libraries or services.

## 6. Security and Cryptography

### 6.1. HPKE, ML-DSA, and Post-Quantum TLS

JDK 26 adds HPKE (Hybrid Public Key Encryption) and ML-DSA support in JAR signing. HPKE provides public-key-based message encryption at the application layer; it does not replace TLS. ML-DSA is a post-quantum signature algorithm that can be used in JAR signing and verification workflows when all tools, runtimes, and distribution systems support it.

JDK 27 adds hybrid key exchange for TLS 1.3 via JEP 527. Supported groups include **X25519MLKEM768**, **SecP256r1MLKEM768**, and **SecP384r1MLKEM1024**. X25519MLKEM768 is enabled by default with the highest priority. For applications using JSSE via javax.net.ssl, this mechanism can be negotiated automatically when both endpoints support the corresponding group.

To inspect the negotiated group in a test environment, you can enable JSSE handshake debugging:

```text
-Djavax.net.debug=ssl:handshake
```

Then inspect the key_share section in the ServerHello log. Do not conclude that a connection used hybrid key exchange merely because the application runs on JDK 27; verify the actual negotiation result.

### 6.2. ML-KEM and ML-DSA Key Format Compatibility

JDK 27 updates how ML-KEM and ML-DSA private keys are encoded in PKCS #8. The default shifts to the **seed** format. Older JDKs may not be able to read private keys generated in the new default format, although JDK 27 can still read older formats.

When exchanging keys with older runtimes, check the security properties:

- **jdk.mlkem.pkcs8.encoding**
- **jdk.mldsa.pkcs8.encoding**

Supported values are **seed**, **expandedKey**, and **both**. You can select expandedKey for compatibility with older JDKs, then test importing, exporting, and signing/verifying on the exact deployment version. Do not change key formats in production without verifying readability by all recipients.

### 6.3. PEM Encoder and Decoder

The PEM API in JDK 26 is in 2nd preview under JEP 524. In JDK 27, the API continues in 3rd preview under JEP 538. **PEMEncoder**, **PEMDecoder**, and **PEM** support converting objects such as certificates, CRLs, public keys, and private keys to or from PEM format.

One change to note when upgrading: the JDK 27 API uses **BinaryEncodable**; code relying on the **DEREncodable** type from the JDK 26 preview should not be assumed compatible. Because the API is still preview, only use it after pinning the exact JDK and accepting the cost of updates when the API changes. For core security integrations, prefer stable APIs already supported in the deployed runtime.

### 6.4. Algorithm Policies and Final Fields

JDK 26 adds the **jdk.crypto.disabledAlgorithms** security property to restrict algorithms at the JCE layer. This is a security configuration point that should be coordinated with your organization's cryptographic policy. When adding or tightening the algorithm list, test TLS flows, digital signing, data encryption, and integrations with external providers.

JEP 500 warns on using deep reflection to mutate **final** fields. Warnings start in JDK 26 and continue to apply in JDK 27; the goal is to prepare for tightening this behavior in future JDK releases. Opening a package with **--add-opens** does not eliminate the warning by itself. The JDK provides **--enable-final-field-mutation** and **--illegal-final-field-mutation** to support controlled transitions, but mutating final fields should not be enabled broadly. Identify the library causing the warning, upgrade or replace that library, and eliminate final field mutation if possible.

JDK 27 also adds JFR in-process data redaction under JEP 536. Sensitive values in command-line arguments, environment variables, and initial system properties are redacted in JFR recordings by default. When operating systems, check redaction settings and ensure sensitive data is not exposed unexpectedly in logs or diagnostic recordings.

## 7. JVM and Garbage Collector Optimizations

### 7.1. G1 Synchronization Reduction and Broader Default Collector Status

JEP 522 in JDK 26 reduces synchronization between application threads and G1's card table refinement threads. This change reduces write barrier overhead in certain workloads with frequent reference updates, which can improve throughput and sometimes latency as well. The improvement depends on the workload; do not use a single general benchmark number to predict performance for all applications.

JDK 27 continues with JEP 523: G1 becomes the default garbage collector in all environments, rather than only in server environments. This yields more consistent default behavior. Still, applications must measure pause times, throughput, heap occupancy, and CPU on realistic load data before changing GC settings.

### 7.2. Compact Object Headers

JEP 534 makes compact object headers the default layout in HotSpot in JDK 27. On 64-bit architectures, object headers are reduced from 96 bits to 64 bits. Expected benefits include reduced heap footprint, higher deployment density, and improved locality when applications allocate many objects.

This is a runtime change that does not require modifying ordinary Java code. When upgrading, re-measure heap usage and GC behavior. Specifically check agents, native integrations, or diagnostic tools if they rely on internal HotSpot details; do not depend on object header layouts outside supported APIs.

### 7.3. Ahead-of-Time Object Caching with Any GC

JEP 516 in JDK 26 extends the AOT object cache to work with any garbage collector, including ZGC. The cache can help the JVM reduce startup and warmup times by reusing pre-prepared object state. This improvement remains valuable in JDK 27.

An AOT cache does not guarantee an application will start faster in every situation. Effectiveness depends on the training workload, filesystem cache, GC, heap, and CPU resources. When deploying, compare cold start and warm start, verify the cache is built from the exact application/JDK version, and include cache regeneration in the release pipeline.

### 7.4. Virtual Threads and Class Initialization

JDK 26 improves the runtime so that a virtual thread can unmount from its carrier thread when waiting for another thread to complete class initialization. Before this change, waiting on class initialization in some scenarios could keep the carrier thread busy and reduce the number of carriers available to run other tasks. The improvement helps reduce scheduler bottleneck risk in applications using many virtual threads.

This is a runtime improvement; there is no need to rewrite an entire application to a new threading model to receive the benefit. However, it does not make every blocking operation free. You still need to monitor thread dumps, JFR, and actual load to identify bottlenecks.

## 8. Choosing Compile and Runtime Flags Matching Status

For JDK 27 preview features, use the exact JDK 27 at both compile and run steps:

```text
javac --release 27 --enable-preview Example.java
java --enable-preview Example
```

Preview features are tied to a major release. Do not compile with JDK 26 preview features and expect them to run as JDK 27 preview features. When changing JDKs, re-read the preview list, update code, and recompile.

For the Vector API, declare the incubator module at both compile time and runtime:

```text
javac --add-modules jdk.incubator.vector Example.java
java --add-modules jdk.incubator.vector Main
```

Do not use **--enable-preview** in place of **--add-modules**. The two flags address two different statuses. If a project uses both preview APIs and incubator APIs, configure both requirements separately in your build tool and verify the actual command line invoked by the build tool.

## 9. Assessment Process When Upgrading

1. **Verify the actual JDK.** Check java -version and javac -version, and inspect the toolchains of your IDE, build tool, CI, container images, and production environment. Avoid compiling with one JDK and running with another.
2. **Classify APIs by status.** Clearly mark what is stable, preview, and incubator. Preview/incubator usage must have an owner, a pinned JDK version, and a plan for handling API changes.
3. **Check HTTP and TLS.** Test HTTP/3 against real HTTPS endpoints, with and without a proxy; verify response.version(). For TLS 1.3, confirm the hybrid group is negotiated if required by security policy.
4. **Audit libraries and reflection.** Collect final field mutation warnings and upgrade the relevant frameworks and libraries. Check agents or native integrations that depend on HotSpot internals.
5. **Check key formats.** If using ML-KEM or ML-DSA, verify PKCS #8 encoding across JDKs and key-receiving systems.
6. **Measure performance before and after.** Use representative workloads to compare startup, warmup, throughput, latency, heap, GC pauses, and CPU. Do not add GC flags merely because of a generic benchmark.
7. **Select the JDK branch by support window.** Per the Oracle roadmap updated 2026-10-20, Java 25 is LTS; Java 26 and Java 27 are non-LTS releases. If a long support lifecycle is needed, consider JDK 25 LTS. If new 26/27 features are required, use a vendor-supported update and plan the next upgrade. Support schedules vary across vendors.

**Do not include removed APIs in new learning paths.** The Applet API was removed in JDK 26; do not build new applications based on Applets or Java Plug-in. If legacy projects still depend on it, plan a replacement before upgrading the runtime.

## 10. Post-Lesson Self-Check

- Why can HTTP_3 be selected as the preferred version while the response still needs to be checked via response.version()?
- What status do primitive patterns have in JDK 27? Which flags must be used when compiling and running?
- Does virtual threads being stable mean StructuredTaskScope is already stable?
- Why does the Vector API require add-modules but not enable-preview?
- When upgrading from JDK 26 to 27, why should you not keep preview code for Structured Concurrency or PEM unchanged?
- What does JDK 27 change regarding TLS 1.3 hybrid key exchange and ML-KEM/ML-DSA private key formats?
- Which JDK 26/27 changes can affect throughput, heap footprint, startup, and warmup?
- Why should you check the vendor support lifecycle before choosing JDK 26 or 27 for production?

## Official Documentation

- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Consolidated JDK 27 Release Notes and updates](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [HttpClient API in Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html)
- [StructuredTaskScope API in Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Preview API List for Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html)
- [Vector API in Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [LazyConstant API in Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [PEMEncoder API in Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/PEMEncoder.html)
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Performance Improvements in JDK 26 — Inside Java](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
