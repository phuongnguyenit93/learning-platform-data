# Java 26 and Language, API, JVM, and Tooling Changes

## 1. Scope and Release Context

Java SE 26 was officially released on March 17, 2026. It is a feature release in OpenJDK's six-month release cycle. Notable changes focus on HTTP/3, pattern matching for primitive types, structured concurrency, vector processing, the PEM API, integrity of `final` fields, and HotSpot optimizations.

Java 26 knowledge should be placed in the right current context:

- JDK 27 was released on September 15, 2026, and is the newer feature release.
- The Oracle JDK 27.0.1.1 update was released on November 17, 2026.
- According to Oracle's Java support roadmap, JDK 26 reached end of support in September 2026; JDK 27 has a scheduled end-of-support date of March 2027.
- JDK 25 is designated as an LTS release in Oracle's roadmap, with support through September 2033. Actual support policies depend on the JDK vendor and an organization's support contracts.

JDK 26 and JDK 27 are short-term feature releases and are not designated as LTS in that roadmap.

Therefore, this lesson uses JDK 26 as a baseline to understand the changes introduced in that release, while explicitly noting what continued to change in JDK 27. Do not choose JDK 26 as a new deployment runtime solely to use one of its features. Choose a JDK release that is still supported by its vendor; prefer JDK 25 LTS when a long support cycle is needed, or JDK 27 when your organization actively tracks the latest feature release.

## 2. Distinguishing Standard, Preview, and Incubator Features

A change being included in the JDK does not mean its API is already stable. When reading a JEP or release notes, determine its status before deciding to use it.

| Status | Meaning | How to Use |
|---|---|---|
| Final / Standard | Has become an official part of the Java SE platform or the JDK | Can be used in production applications after verifying compatibility and operational conditions |
| Preview | Designed and implemented for evaluation, but not yet committed as a final API | Must be enabled with preview at both compile time and runtime; the API or behavior may change or be removed in a later release |
| Incubator | Experimental API provided in a separate module to gather feedback and continue development | Must add the module at compile time and runtime; do not build long-term dependencies on this API |
| Removed / Deprecated | API has been removed or is marked with a warning for future removal | Audit source code and dependent libraries when upgrading |

The key JEPs in JDK 26 have the following statuses:

| JEP | Content | Status in JDK 26 |
|---|---|---|
| 517 | HTTP/3 for the HTTP Client API | Final |
| 530 | Primitive Types in Patterns, instanceof, and switch | Fourth Preview |
| 525 | Structured Concurrency | Sixth Preview |
| 526 | Lazy Constants | Second Preview |
| 524 | PEM Encodings of Cryptographic Objects | Second Preview |
| 529 | Vector API | Eleventh Incubator |
| 522 | G1 GC synchronization reduction to improve throughput | Final |
| 516 | Ahead-of-Time Object Caching with Any GC | Final |
| 500 | Prepare to Make Final Mean Final | Final change, emitting warnings when mutating final fields via deep reflection |

The continued evolution in JDK 27 should also be noted: primitive patterns moved to fifth preview (JEP 532), Structured Concurrency to seventh preview (JEP 533), Lazy Constants to third preview (JEP 531), PEM to third preview (JEP 538), and Vector API to twelfth incubator (JEP 537). This demonstrates that experimental APIs have not yet become stable contracts even after appearing across multiple releases.

## 3. Language: Pattern Matching with Primitive Types

JEP 530 extends pattern matching to support primitive types in pattern contexts. The `instanceof` operator and `switch` are also extended to work with types such as `byte`, `short`, `int`, `long`, `float`, `double`, `char`, and `boolean`.

Before this change, pattern matching mainly handled reference types. When working with primitive numbers, developers often had to check, cast, and handle conditions separately. JEP 530 allows expressing the check and extracting the value within the same pattern construct.

Example using `instanceof` with primitive types:

~~~java
public class PrimitivePatternDemo {
    public static void main(String[] args) {
        float value = 1000.01f;

        if (value instanceof float f) {
            System.out.println("Float value: " + f);
        }

        if (value instanceof double d) {
            System.out.println("Double value: " + d);
        }

        if (value instanceof int i) {
            System.out.println("Int value: " + i);
        }

    }
}
~~~

In this example, the conversion from `float` to `double` is exact, so the corresponding pattern matches. The conversion from `float` to `int` can lose the fractional part, so the pattern does not match. This is an important point: patterns check whether a safe conversion is possible rather than simply accepting every cast that can be written.

`switch` can also accept primitive values such as `long`, `float`, `double`, and `boolean`. Example:

~~~java
static String classify(float value) {
    return switch (value) {
        case 0f -> "Zero";
        case float n when n > 0f -> "Positive";
        case float n -> "Negative or NaN";
    };
}
~~~

A pattern with a variable `n` allows the matched value to be used directly in the branch. The `when` clause adds a guard condition to the pattern. Rules regarding conversion exactness and branch ordering are still checked by the compiler; a general branch placed in the wrong position can cause subsequent branches to be considered unreachable.

Primitive patterns can also be used inside record patterns. Example:

~~~java
record Cup(double volume) {}

Cup cup = new Cup(34.567f);

if (cup instanceof Cup(float volume)) {
    System.out.println("Volume can be represented exactly as float: "
            + volume);
}
~~~

In this case, the pattern both checks the record and extracts the record component. The conversion from the `double` component to `float` only matches if the value can be converted without loss of information.

**Status and usage requirements:** This is the fourth preview in JDK 26 and remains the fifth preview in JDK 27. Do not treat this syntax as a stable foundation for public libraries or code requiring long-term compatibility. When testing on JDK 26, preview must be enabled at both compile time and runtime:

~~~bash
javac --release 26 --enable-preview -d out PrimitivePatternDemo.java
java --enable-preview -cp out PrimitivePatternDemo
~~~

Preview features are tied to a specific release version. When moving to JDK 27, you must compile and run using JDK 27's preview after checking the corresponding JEP and API; you cannot assume bytecode using JDK 26 preview features will run as a preview feature on JDK 27.

## 4. HTTP Client: HTTP/3 Support

JEP 517 adds HTTP/3 support to `java.net.http.HttpClient`. Applications can request the HTTP/3 protocol using the standard API without implementing the protocol layer themselves. HTTP/3 uses QUIC over UDP and TLS, whereas HTTP/2 uses TCP.

Example requesting HTTP/3:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class Http3Demo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_3)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/api/items"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Actual HTTP version: " + response.version());
        System.out.println(response.body());
    }
}
~~~

There are several operational conditions to understand clearly:

- HTTP/2 remains the default preferred version. Applications must explicitly set the preferred version to `HTTP_3` on `HttpClient` or `HttpRequest`.
- Setting `HTTP_3` is a preference request, not a guarantee that every request will be transmitted over HTTP/3. The actual version depends on connectivity, the server, TLS configuration, and endpoint discovery.
- Requests must use an `https` URI. Unencrypted HTTP requests will not be sent over HTTP/3.
- In JDK 26's built-in `HttpClient` implementation, HTTP/3 is not supported when requests go through a proxy. Depending on the discovery mode, the client may fall back to HTTP/2 or HTTP/1.1; a mode allowing only HTTP/3 may cause the request to fail.
- You can inspect the actual protocol used via `HttpResponse.version()` instead of inferring it from the client configuration.

The API provides the `HttpOption.H3_DISCOVERY` option to guide how HTTP/3 connections are discovered. Notable modes include:

- `ANY`: lets the client choose how to discover or establish an appropriate connection; it may attempt HTTP/3 over QUIC as well as a TLS/TCP connection.
- `ALT_SVC`: relies on HTTP Alternative Services information advertised by the server.
- `HTTP_3_URI_ONLY`: only attempts HTTP/3 at the host and port in the URI; if a suitable connection cannot be established, the request fails.

JDK 26 also adds `HttpRequest.BodyPublishers.ofFileChannel(FileChannel, long, long)` to send a byte range of a file over an HTTP request without reading the entire file into memory. This is useful for chunked uploads or uploading a specific data range.

A related change to the built-in HTTP server should also be noted when upgrading: starting in JDK 26, the attribute map of each `HttpExchange` is no longer shared with `HttpContext` by default. Each exchange has its own map. Applications relying on the old shared behavior need to review how data is passed between context and exchange.

## 5. Structured Concurrency

JEP 525 continues developing Structured Concurrency, an API that manages a group of concurrent tasks as a single unit of work. Instead of spawning multiple tasks and manually managing their lifecycles, errors, and cancellation in scattered places, the program opens a scope, forks subtasks, waits for results, and closes the scope within the same structure.

Example where a request needs to load user information and an order list in parallel:

~~~java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

record Dashboard(User user, List<Order> orders) {}

static Dashboard loadDashboard() throws Exception {
    try (var scope = StructuredTaskScope.open()) {
        var userTask = scope.fork(() -> loadUser());
        var ordersTask = scope.fork(() -> loadOrders());

        scope.join();

        return new Dashboard(userTask.get(), ordersTask.get());
    }
}
~~~

With JDK 26's default configuration:

1. `StructuredTaskScope.open()` opens a scope owned by the current thread.
2. Each `fork()` call creates a thread to run a subtask; by default, these threads are virtual threads.
3. `join()` waits for the tasks to complete as a single unit. With the default joiner, if one task fails, the remaining tasks are requested to cancel and the failure is reported to the scope.
4. `close()` is called automatically by `try-with-resources`. The scope waits for child threads to finish before control leaves the block.

The primary benefit is that task lifecycles are bounded by the structure of the parent request. Errors, task cancellation, and waiting for completion are managed more centrally. The API also supports different join policies, such as obtaining the first successful result or requiring all tasks to succeed.

Subtasks must be designed to respond to interruption. If a task blocks in an uninterruptible operation or ignores interrupt signals, closing the scope may have to wait for a very long time. Operations `fork()`, `join()`, and `close()` must be called by the thread owning the scope; do not share the scope for arbitrary threads to operate on.

**Status and usage requirements:** Structured Concurrency is in its sixth preview in JDK 26 and seventh preview in JDK 27. The API and configuration mechanisms have changed across preview rounds, so it should only be experimented with in controlled environments without building long-term library contracts based on the current signatures.

## 6. Vector API and SIMD

JEP 529 continues developing the Vector API in its eleventh incubator state. The API resides in the `jdk.incubator.vector` module and expresses operations across multiple elements simultaneously. This is a way to exploit SIMD (Single Instruction, Multiple Data): a single vector instruction can perform the same operation across multiple data lanes.

Example multiplying two float arrays:

~~~java
import java.util.Arrays;
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;

public class VectorMultiply {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    static void multiply(float[] a, float[] b, float[] result) {
        if (a.length != b.length || a.length != result.length) {
            throw new IllegalArgumentException("Arrays must have the same length");
        }

        for (int i = 0; i < a.length; i += SPECIES.length()) {
            VectorMask<Float> mask = SPECIES.indexInRange(i, a.length);

            FloatVector va = FloatVector.fromArray(SPECIES, a, i, mask);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i, mask);

            va.mul(vb).intoArray(result, i, mask);
        }
    }

    public static void main(String[] args) {
        float[] a = {1f, 2f, 3f, 4f, 5f};
        float[] b = {2f, 3f, 4f, 5f, 6f};
        float[] result = new float[a.length];

        multiply(a, b, result);
        System.out.println(Arrays.toString(result));
    }
}
~~~

`SPECIES_PREFERRED` selects a vector width suited to the running platform. The mask handles trailing elements when the array length is not evenly divisible by the number of vector lanes, avoiding out-of-bounds reads or writes.

To compile and run on JDK 26, add the incubator module:

~~~bash
javac --release 26 --add-modules jdk.incubator.vector \
      -d out VectorMultiply.java

java --add-modules jdk.incubator.vector \
     -cp out VectorMultiply
~~~

The Vector API is not always faster than a scalar loop. The ability to emit vector instructions depends on the CPU, architecture, JIT, data layout, and how operations are written. If the hardware does not support the operation or chosen vector shape, the runtime may fall back to a scalar implementation. Prefer the platform-preferred species, handle remainder elements using a mask, and benchmark on realistic workloads.

This API remains in its twelfth incubator in JDK 27. Modules, data types, and methods may change or be removed. Avoid letting incubator APIs become data types in public interfaces, data exchange formats, or dependency contracts across services.

## 7. Security: PEM and Final Field Integrity

### 7.1. PEM Encoding and Decoding

JEP 524 adds a standard API to convert cryptographic objects to and from PEM format. PEM is commonly used to store or exchange certificates, public keys, private keys, and certificate revocation lists.

The main API resides in `java.security`:

- `PEMEncoder` converts objects implementing `DEREncodable` into PEM data.
- `PEMDecoder` reads PEM data and returns the corresponding cryptographic object.
- Private key encryption can be configured when encoding, or password-encrypted private keys can be decoded.

Example converting an X.509 certificate:

~~~java
import java.security.PEMDecoder;
import java.security.PEMEncoder;
import java.security.cert.X509Certificate;

static String encodeCertificate(X509Certificate certificate) {
    return PEMEncoder.of().encodeToString(certificate);
}

static X509Certificate decodeCertificate(String pem) {
    return PEMDecoder.of().decode(pem, X509Certificate.class);
}
~~~

PEM is only a representation and exchange format. Encoding to PEM does not automatically turn a private key into protected data. If private key encryption is required, you must configure the encoder with a password and manage the password securely; never write keys or passwords into logs, repositories, or public configuration files.

**Status:** JEP 524 is in its second preview in JDK 26 and continues as the third preview in JDK 27. Signatures and supported object types may change. When a stable API is needed for production, check the supported standard JDK APIs and consider established cryptographic solutions in the current ecosystem.

### 7.2. Preparing to Restrict Final Field Mutation via Reflection

JEP 500 prepares for `final` fields to truly retain immutable semantics. Some libraries previously used deep reflection to mutate private or final fields after an object was constructed. This practice can break JVM assumptions about immutability, hinder optimizations, and undermine platform integrity.

Starting in JDK 26, the first time a module mutates a final field via deep reflection, the JVM emits a warning. The default for `--illegal-final-field-mutation` in JDK 26 is `warn`. Control options include:

| Option | Behavior |
|---|---|
| `--illegal-final-field-mutation=allow` | Allows mutation without warning |
| `--illegal-final-field-mutation=warn` | Allows mutation but emits a warning; this is the default mode in JDK 26 |
| `--illegal-final-field-mutation=debug` | Warns with a stack trace |
| `--illegal-final-field-mutation=deny` | Denies final field mutation via deep reflection |

`--enable-final-field-mutation` allows specifying modules permitted to perform necessary mutations. Example for code on the classpath:

~~~bash
java --enable-final-field-mutation=ALL-UNNAMED -jar app.jar
~~~

Do not use global allow options as a default workaround. First, update frameworks and libraries so they do not need to mutate final fields. You can run tests with `--illegal-final-field-mutation=deny` to find code paths that still depend on this behavior. `--add-opens` only adjusts deep access permissions to a package; by itself it does not grant permission to mutate final fields.

Oracle plans for future JDK releases to transition from warning by default to denying by default. Addressing warnings during the upgrade process will reduce risk when moving to subsequent JDK versions.

### 7.3. Security Additions in JDK 27

A security change belonging to JDK 27, not JDK 26, is JEP 527: Post-Quantum Hybrid Key Exchange for TLS 1.3. JDK 27 adds a hybrid key exchange mechanism combining post-quantum algorithms with traditional algorithms for TLS 1.3. Applications using the `javax.net.ssl` API can benefit when configurations, providers, and peers support the corresponding mechanism.

When upgrading, still test handshakes with servers, proxies, load balancers, and TLS appliances in the system. Do not infer that all connections already use hybrid algorithms merely from upgrading the JDK.

## 8. JVM and Garbage Collector Optimizations

### 8.1. G1 GC Synchronization Reduction

JEP 522 improves G1 throughput by reducing synchronization between application threads and background threads that refine card tables. G1 uses a card table to track reference changes across heap regions. Updating and refining this structure can introduce synchronization overhead in workloads that mutate many object references.

JDK 26 introduces a second card table mechanism so application threads and refinement threads operate more independently. The change lives in HotSpot and requires no application code changes. Some workloads may see higher throughput and lower write barrier overhead; the degree of improvement depends on allocation patterns, reference updates, heap size, and CPU.

Do not change GC configurations based solely on feature descriptions. Measure throughput, pause times, CPU usage, heap, and p95/p99 latency before and after upgrading. Improvements to G1 do not mean G1 is always the best choice for every workload.

### 8.2. AOT Object Caching with Any Garbage Collector

JEP 516 extends the AOT cache to store object state in a garbage-collector-neutral format. Prior to this change, some AOT optimizations from JEP 483 were restricted when using ZGC because object state representation and mapping depended on the GC. JDK 26 enables the AOT object caching mechanism to work with different collectors, including ZGC.

The goal is to reduce startup and warmup time by reusing data collected during a training run. A typical workflow includes:

1. Run the application with a representative workload to collect AOT configuration data.
2. Create the cache from the collected data.
3. Start the application in the deployment environment with the corresponding cache.
4. Monitor AOT logs and measure startup time, warmup, and throughput.

The JDK provides options such as `-XX:AOTCacheOutput` to create the cache and `-XX:AOTCache` to load the cache. Caches have compatibility constraints tied to the JDK version, OS, CPU, application, and certain JVM flags. Do not treat a cache file as an artifact that can be arbitrarily shared across environments. If a cache is incompatible, identify the cause and regenerate an appropriate cache.

AOT cache is a HotSpot optimization mechanism, not equivalent to compiling the application into a native executable. The JIT still plays a role during execution and optimizes based on actual runtime behavior.

### 8.3. Improved Virtual Thread Behavior When Waiting on Class Initialization

JDK 26 improves a runtime case involving virtual threads: when a virtual thread must wait for another thread to finish class initialization, in most cases it can unmount from its carrier thread while waiting. The carrier thread is freed so the scheduler can run other virtual threads.

This change helps reduce the risk of pinning platform threads while waiting for class initialization, especially in systems with many virtual threads and slow class initialization paths. This is a runtime improvement; applications do not need to change syntax for creating virtual threads. Nevertheless, thread dumps and actual waiting behavior should still be monitored to identify bottlenecks.

### 8.4. Lazy Constants

JEP 526 introduces `java.lang.LazyConstant` in its second preview in JDK 26. A lazy constant holds a value computed on demand and initialized successfully only once. After initialization, its content cannot be replaced; the JVM can optimize reading the value similarly to how it optimizes final fields.

Example:

~~~java
import java.lang.LazyConstant;
import java.util.regex.Pattern;

static final LazyConstant<Pattern> EMAIL_PATTERN =
        LazyConstant.of(() -> Pattern.compile("^[^@]+@[^@]+\\.[^@]+$"));

static boolean isValidEmail(String value) {
    return EMAIL_PATTERN.get().matcher(value).matches();
}
~~~

Initialization is deferred until the first `get()` call. Thereafter, the value is retained for subsequent accesses. Distinguish between reference immutability and deep object immutability: if a lazy constant holds a mutable collection, the contents of the collection can still change.

Lazy Constants continues as a third preview in JDK 27. Do not use this API as a stable foundation for libraries or long-term contracts unless you accept the risk of API changes.

## 9. Other Notable Standard APIs

Beyond the major JEPs, JDK 26 includes smaller API changes that can be useful during development or upgrades:

| API / Change | Practical Value |
|---|---|
| `Process` implements `AutoCloseable` | Enables managing process lifecycles and streams with `try-with-resources` |
| `Instant.plusSaturating(Duration)` | Saturating duration addition, returning the nearest bound instead of overflowing the time range |
| `Duration.MIN` and `Duration.MAX` | Represents the minimum and maximum bounds of `Duration` |
| `UUID.ofEpochMillis(long)` | Generates a version 7 UUID from Unix epoch milliseconds |
| `Comparator.min()` and `Comparator.max()` | Returns the smaller or larger element according to the comparator's order |
| Unicode 17.0 support | Updates character data, normalization, bidirectional handling, and regular expressions |

These are standard APIs in JDK 26, not preview or incubator features. When applying them, still verify the minimum Java level supported by your application and the project's compiler configuration. For example, using a new method in source code will prevent the application from running on an older runtime that lacks that method.

## 10. Compiler, Runtime, and Diagnostic Tools

Distinguish three cases when configuring tools:

**Code using only standard APIs**

Compile with the target release level to restrict allowed APIs and syntax:

~~~bash
javac --release 26 -d out Main.java
java -cp out Main
~~~

**Code using preview features**

Enable preview when compiling and running on the same feature release:

~~~bash
javac --release 26 --enable-preview -d out Main.java
java --enable-preview -cp out Main
~~~

**Code using incubator modules**

Add the module at both compile time and runtime. Example for the Vector API:

~~~bash
javac --release 26 --add-modules jdk.incubator.vector -d out Main.java
java --add-modules jdk.incubator.vector -cp out Main
~~~

`--enable-preview` and `--add-modules` solve two different problems. Preview enables preview features of the JDK version in use; add-modules brings an incubator module into the application's module graph. A program using both groups of features must declare all corresponding flags.

Several useful verification steps when upgrading:

- Use `java --version` and `javac --version` to verify the actual JDK used in terminals, IDEs, CI, and containers.
- Use `jdeps --jdk-internals` to detect dependencies on internal JDK APIs.
- Check whether dependencies, annotation processors, agents, and frameworks use reflection to mutate final fields.
- Use `jcmd` and thread dumps to analyze thread states. JDK 26 adds park blocker owner information in certain thread dumps generated by `HotSpotDiagnosticMXBean.dumpThreads` and `jcmd Thread.dump_to_file`.
- Use JFR to collect runtime data, then compare CPU, allocation, GC, lock contention, and latency before/after upgrading.
- For AOT caches, verify the cache was generated from a representative workload and is compatible with the actual runtime environment.

Do not use preview or incubator flags in production configurations just to make compilation succeed. Clearly record which features are experimental, who owns the upgrade risk, and the replacement plan if the API changes.

## 11. Assessment Process When Upgrading the JDK

The following process can be applied to a Java service or application:

1. **Inventory runtimes and builds.** Record the JDK on developer machines, CI, container images, staging, and production environments. Verify the project's source, target, and release levels.
2. **Audit dependencies.** Review frameworks, libraries, plugins, agents, native libraries, annotation processors, and internal APIs. Specifically look for deep reflection mutating final fields.
3. **Classify intended features.** Explicitly mark whether APIs are final, preview, or incubator. Only use preview/incubator when the experimental objective is clearly defined.
4. **Test compatibility.** Compile with the target JDK, run unit tests, integration tests, and load tests. Check HTTP, TLS, proxy, GC, threading, and serialization behaviors.
5. **Measure performance.** Compare startup, warmup, throughput, p95/p99 latency, allocation rate, GC pauses, and CPU usage. For the Vector API, use representative data sizes and run on target hardware.
6. **Choose a supported JDK release.** Cross-check security update schedules and vendor support lifecycles. If LTS is needed, evaluate JDK 25; if a newer feature release is needed, evaluate JDK 27 and maintain an update schedule.
7. **Deploy with observability.** Canary or roll out incrementally by instance group; monitor connection errors, reflection warnings, GC, threads, and latency before scaling out.

For HTTP/3, verify that the target server supports HTTP/3, the network allows QUIC/UDP, proxy settings are compatible, and the client actually uses HTTP/3 via `response.version()`. For Structured Concurrency, verify task cancellation and interruption responsiveness. For the Vector API, verify fallbacks and performance on deployment CPUs. For AOT, ensure the cache is not generated from a significantly different environment.

## 12. Guiding Conclusion

Java 26 includes finalized improvements such as HTTP/3 in HTTP Client, G1 optimizations, and AOT object caching across multiple GCs. Other changes such as primitive pattern matching, Structured Concurrency, Lazy Constants, and the PEM API remain in preview; the Vector API remains an incubator. JEP 500 begins emitting warnings when deep reflection mutates final fields, helping applications prepare for stricter restrictions in the future.

When learning Java 26, it is important to read each JEP's status accurately, know the required compile/runtime flags, and understand runtime constraints. When applying it to existing systems, cross-reference JDK 27 and vendor support policies. JDK 26 has now reached end of support according to Oracle's roadmap, making it better suited as a study or compatibility-testing baseline than a choice for new production deployments.

## Official References

- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [HttpClient API for Java 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
- [StructuredTaskScope API for Java 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Vector API package documentation](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [PEMEncoder API for Java 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/PEMEncoder.html)
- [Preparing for final Field Mutation Restrictions](https://docs.oracle.com/en/java/javase/26/migrate/preparing-final-field-mutation-restrictions.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [Java Release Support Timeline](https://ops.java/releases/?lang=en)
