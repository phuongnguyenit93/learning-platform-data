# Choosing Tools Based on Functional, Performance, and Operational Goals in Java 11

## 1. Objectives and Scope

When building Java applications, a tool is appropriate only if it **solves the actual requirement, handles realistic load, and can be operated safely over time**. Popularity or a single isolated benchmark is never enough to decide.

This lesson uses **Java 11 as the source code and API compatibility baseline**. Core tools such as `javac`, `java`, `java.net.http.HttpClient`, `java.nio.file.Files`, `jcmd`, Java Flight Recorder (JFR), `jdeps`, and `jlink` remain valuable in modern Java applications. Java 11 is an older LTS release: when starting a new system, consider a currently vendor-supported LTS JDK (such as 17, 21, or 25) and verify framework/library requirements. If a project must support Java 11, all examples in this lesson must run on Java 11.

After this lesson, learners can:

- Translate functional, performance, and operational requirements into verifiable criteria.
- Select standard JDK solutions before considering additional libraries or platforms.
- Evaluate choices using load tests, measurements, and readiness for deployment, monitoring, and security updates.
- Explain why the same task may call for different tools depending on real-world constraints.

## 2. Three Question Groups to Answer Before Choosing

| Perspective | What to Determine | Acceptance Evidence |
| --- | --- | --- |
| **Functional** | Protocols, input/output formats, error handling, system integrations, consistency, security | Functional tests, API contracts, failure-mode and compatibility checks |
| **Performance** | Concurrent load, traffic rate, p95/p99 response times, throughput, CPU, memory, startup time | Benchmarks with representative load and data, multi-run results, CPU/heap/GC profiles |
| **Operational** | Patched JDK version, reproducible builds, packaging, logs/metrics/traces, incident response, upgradeability | Working pipeline, observable errors, release/rollback process, security checks |

**Decision order:** eliminate options that fail mandatory requirements; measure the remaining options in the same environment; then pick the solution with acceptable development and operational costs. Never sacrifice correctness or safety just for a faster number.

For example, an order-processing service might require: HTTPS calls with timeouts, error rates within target, p95 under 250 ms at stated load, stable operation within RAM limits, and diagnostic visibility when slow. These numbers are **merely examples of writing criteria**, not defaults for every project.

## 3. Choosing by Functional Goals

### 3.1. Calling HTTP APIs: Java 11 `HttpClient` or an External Library?

`java.net.http.HttpClient` is a standard API since Java 11, supporting HTTP/1.1, HTTP/2, HTTPS connections, synchronous calls via `send`, and asynchronous calls via `sendAsync` with `CompletableFuture`. It fits well when an application primarily needs to make HTTP requests and wants fewer external dependencies.

- **Choose standard `HttpClient`** for ordinary GET/POST/PUT calls, timeouts, headers, and status/body handling without heavy specialized integration needs. Reuse a single `HttpClient` instead of creating one per request.
- **Consider a framework-managed HTTP client** when your project already relies on standardized authentication, service discovery, codecs, metrics/tracing, retry policies, and rate limiting across your organization. Any added library must bring genuinely needed capabilities.
- **Do not confuse client and server**: `HttpClient` calls other services; it is not a framework for building REST API servers.

Either way, define both **connect timeout** and **request timeout** per requirements, handle non-success status codes, avoid logging tokens/secrets, and cap concurrency. Retries must be conditional, use backoff, and respect idempotency; retrying every `POST` request risks duplicate transactions.

The Java 11 snippet below illustrates setup and a call. The URL uses an example domain; it requires a real endpoint to run and has no fixed stdout:

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.org/data"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() / 100 != 2) {
    throw new IllegalStateException("HTTP " + response.statusCode());
}
String body = response.body();
```

The snippet above is a **method-body excerpt**, requiring the corresponding imports and handling `IOException` and `InterruptedException` per application flow. `HttpClient` provides string or byte responses but **does not provide JSON-to-domain-object mapping**; add a maintained JSON library only when that need arises.

### 3.2. Reading and Writing Data: Simple or Streaming?

- **Small text files with bounded size**: Java 11's `Files.readString(path, UTF_8)` and `Files.writeString(path, text, UTF_8)` keep code concise and easy to verify.
- **Large files or continuous streams**: use `Files.newBufferedReader`, `Files.lines`, `InputStream`, or `BufferedReader` to process incrementally; close resources with `try-with-resources`. `Files.readString` loads the entire content into memory and is unsuitable for very large files.
- **Processing many in-memory records**: `Stream` works well for clear transformation pipelines, while standard loops are often easier to debug when branching or stateful logic is involved. Never pick `parallelStream` merely wanting “speed”: evaluate data size, splitting overhead, thread behavior, and shared resources.

Example for large files, after verifying the encoding:

```java
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.filter(line -> !line.isBlank()).count();
    System.out.println("So dong khong rong: " + count);
}
```

This excerpt assumes `path` is declared and `Files`, `Stream`, and `StandardCharsets` are imported. The stream resource closes on block exit. Do not apply this pattern to binary data or formats needing a dedicated parser.

### 3.3. Synchronous or Asynchronous Work?

- **Sequential flows with few, predictable calls**: synchronous calls are usually easier to read, propagate errors through, and trace.
- **Many independent I/O calls waiting on multiple sources**: `sendAsync` + `CompletableFuture` can reduce blocked threads waiting on network I/O; you still need concurrency limits, timeouts, combined error handling, and cancellation.
- **CPU-heavy tasks**: async does not make computation faster on its own. Parallelize only when measurements show gains and adequate CPU and task-bounding mechanisms exist.

With Java 11, avoid designs relying on APIs introduced in newer JDKs if the system must still run on Java 11. Runtime compatibility is a mandatory functional requirement.

## 4. Choosing by Performance: Measure the Problem Before Optimizing

### 4.1. Define Load, Environment, and Baseline

Specify requests/sec, concurrent users, payload sizes, caches, network links, dataset size, and CPU/RAM limits. A solution that performs well under light load may degrade under heavy load. Run tests with representative data and warm-up periods, repeat measurements, and record variance/instability.

Metrics to observe together:

- **Latency**: p50 and p95/p99; averages can hide a tail of very slow requests.
- **Throughput**: requests/sec or records/sec alongside error rates; high speed with wrong results is not success.
- **CPU and memory**: CPU utilization, heap, non-heap, and actual process RSS; avoid looking solely at `-Xmx`.
- **GC and allocation**: pause frequency, pause duration, allocation rate, and out-of-memory risk.
- **Startup and runtime footprint**: important for short-lived programs, jobs, or compact deployment images.

If slowness stems from database/network waits, changing garbage collectors or adding threads rarely fixes the root cause. If slowness stems from allocation/GC, measure heap and GC behavior before rewriting code.

### 4.2. Start with Built-in Diagnostic Tools in JDK 11

JDK 11 includes `jcmd` to inspect JVM state, threads, and heap, and to control Java Flight Recorder (JFR). JFR captures performance events to pinpoint hotspots, memory allocations, thread activity, and JVM events; these JDK tools remain practical choices for JVM diagnostics.

```bash
jcmd -l
jcmd 12345 Thread.print
jcmd 12345 JFR.start name=investigate settings=profile duration=60s filename=investigate.jfr
```

`12345` is an **illustrative PID** and must be replaced with the actual PID from `jcmd -l`. Analyze `investigate.jfr` with a JFR-capable tool such as JDK Mission Control. Inside containers, ensure proper process permissions and writable output paths. Avoid leaving heavy profiling configurations running indefinitely in production.

GC logging can be enabled via JVM 11 Unified Logging when assessing GC impact:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

`app.jar` is a placeholder JAR name. **G1 GC is a sensible starting point for typical Java 11 server configurations**; measure before tuning heap sizes or switching collectors. ZGC was experimental in Java 11, so do not treat experimental Java 11 configurations as production defaults. If ultra-low GC pause latency is truly required, evaluate a newer supported JVM with appropriate benchmark data.

### 4.3. Benchmark at the Right Scope

Never draw system-wide performance conclusions from a single run or an ad-hoc microbenchmark. To benchmark pure CPU-bound Java code, use JMH configured for your target JDK; to verify whether a service meets its SLO, run end-to-end load tests covering networking, persistence, serialization, and downstream dependencies. Always keep configurations consistent for fair comparisons.

## 5. Choosing by Operations and Lifecycle

### 5.1. JDK, Builds, and Compatibility

- **Pick a maintained and patched JDK** aligned with vendor, OS, and organizational policy. “LTS” does not mean every binary is supported indefinitely; verify the patch schedule of your exact distribution.
- **Pin build tool versions using Maven Wrapper or Gradle Wrapper** and specify the JDK for build/test/runtime. Update dependencies and test regularly; consider vulnerability, license, and SBOM checks as required.
- **Projects required to run on Java 11**: compile with `javac --release 11` or the Maven/Gradle equivalent, and run CI on a real Java 11 runtime. Setting only `source`/`target` while calling newer JDK APIs can cause runtime failures.
- **Distinguish the build tool's JDK from the product's JDK**: modern Gradle versions may require a newer JDK to run Gradle itself while still using a Java 11 toolchain to compile and test a Java 11 target project. Check your Gradle version's compatibility matrix.
- **Check framework requirements**: a library or framework may require Java 17 or higher; do not force it onto Java 11 simply because Java 11 carries an LTS label.

Direct compilation check to verify code stays within Java 11 APIs and syntax:

```bash
javac --release 11 ToolChoiceDemo.java
java ToolChoiceDemo
```

For Maven/Gradle projects, configure target release and toolchains in the build scripts rather than relying on arbitrary JDK setups on developer machines.

### 5.2. Packaging: Full Runtime or `jlink`?

`jdeps` analyzes module dependencies; `jlink` builds a custom runtime image containing only needed JDK modules. This is useful when you want a smaller image and explicit control over included modules.

```bash
jlink --add-modules java.base,java.net.http --output runtime11
```

This illustrative command builds a runtime containing the two root modules and their required module dependencies; it **does not guarantee** all modules needed by a specific application are included. Run `jdeps`, check dynamic dependencies, service providers, and native libraries, and execute full tests on the assembled image. `jlink` does not automatically turn arbitrary third-party dependencies into linkable modules; for applications with many libraries or frequent upgrades, a standard matching JDK runtime may remain simpler.

A custom runtime image must be **rebuilt whenever the JDK receives security patches**. Do not separate image size reduction from patching, diagnostics, and rollback workflows.

### 5.3. Service Operations

Any tool choice should pair with: contextual logs without exposing secrets, latency/error/load metrics, distributed tracing where needed, proper readiness/liveness checks, timeout and connection settings, container resource limits, rollback capability, and a patching schedule. Ensure builds are reproducible and incidents can be diagnosed in real deployment environments.

## 6. Standalone Java 11 Example: Simple Choices for Small Data

This program **compiles on Java 11**, reads/writes a small file using standard APIs, and constructs an HTTP client with a connect timeout **without making network calls**. It illustrates two decisions: using JDK APIs when functionally sufficient, and configuring operational behavior upfront.

Create **`ToolChoiceDemo.java`**:

```java
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public class ToolChoiceDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("tool-choice-", ".txt");
        try {
            Files.writeString(file, "alpha\nbeta\n", StandardCharsets.UTF_8);

            String content = Files.readString(file, StandardCharsets.UTF_8);
            long lines = content.lines().count();

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            System.out.println("So dong: " + lines);
            System.out.println("Timeout ket noi: "
                    + client.connectTimeout().orElseThrow().getSeconds()
                    + " giay");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run:

```bash
javac --release 11 ToolChoiceDemo.java
java ToolChoiceDemo
```

Expected output (when temp file creation/read/write is permitted):

```text
So dong: 2
Timeout ket noi: 3 giay
```

Explanation:

1. `Files.writeString/readString` are appropriate because the payload has only two lines; if file size is unbounded, switch to streaming.
2. Java 11's `String.lines()` accurately counts two lines; the trailing newline does not add an extra blank line.
3. `HttpClient` is only instantiated without sending a request, so the program has no network or external endpoint dependency.
4. `finally` cleans up the temporary file even if errors occur. In real applications, still design error handling, logging, and retries according to business behavior.

## 7. Two Decision Scenarios

### Scenario A — Scheduled Data Synchronization Tool

**Requirements:** each run reads a small config file and calls a few HTTPS APIs; runs are infrequent, runtime is not latency-critical, and easy deployment is desired.

**Initial choice:** `Files.readString` for small config files, `HttpClient.send` for sequential HTTP calls, connect/request timeouts, Maven or Gradle with wrapper, clear logging of status and execution time. **Switch to async only** if measurements show waiting across many independent calls is a real bottleneck. Verify secret handling and ensure retries cannot replay completed transactions.

**Verification:** output data is correct, HTTP 4xx/5xx/timeout cases are handled, the job finishes within its window, and failures can be safely rerun and diagnosed.

### Scenario B — High-Concurrency, Memory-Constrained API Service

**Requirements:** high concurrent request volume, p95/p99 SLO targets, bounded container resources, and incident observability.

**Initial choice:** reusable HTTP client, framework-appropriate connection pooling and concurrency limits, timeouts and backpressure, G1 GC baseline, metrics/tracing, and JFR for investigation. If most wait time is I/O, test bounded `sendAsync`/`CompletableFuture`; if the issue is CPU, profile hotspots and allocations first.

**Verification:** representative load tests across multiple concurrency levels; compare tail latency, error rates, throughput, RSS, CPU, GC pauses, and recovery when downstream services slow down. Keep changes only when measured gains outweigh added complexity.

## 8. Common Mistakes

| Mistake | Harm | Remedy |
| --- | --- | --- |
| Choosing tools because they are trendy | Unnecessary dependencies and operational risk | Start from requirements and validate with realistic scenarios |
| Assuming async/parallel is always faster | Thread overhead, contention, harder error control | Measure I/O vs. CPU load and cap concurrency |
| Using `Files.readString` on huge data | Heap spikes or out-of-memory errors | Use readers/streams and process incrementally |
| Using average latency to claim SLA compliance | Hides very slow tail requests | Track p95/p99 and error rates |
| Tuning GC before identifying the bottleneck | Misdirected optimization, harder comparisons | Measure JFR, GC logs, CPU, heap, and request paths |
| Building on a newer JDK with only target 11 | Risk of calling APIs absent in Java 11 | Use `--release 11`/toolchains and test on runtime 11 |
| Assuming `jlink` custom runtimes are automatically safe | Missing modules/providers or unpatched vulnerabilities | Test on the actual image and rebuild on JDK patch cycles |
| Believing “Java 11 LTS” proves the environment is secure | May use an unsupported distribution or miss patches | Check the exact vendor's support schedule and apply patches |

## 9. Decision Checklist Before Finalizing Tools

1. **Mandatory:** Does the solution run on the target Java version and meet protocol, data, security, failure-handling, and integration requirements?
2. **Simplicity:** Does the standard JDK already solve it? If adding a library, what concrete capability justifies the new dependency?
3. **Measurable:** Do you have baseline metrics and re-tests under representative load covering p95/p99, errors, CPU, RSS, and GC?
4. **Operable:** Are logs/metrics/JFR, timeouts, resource limits, reproducible builds, CI, and a rollback plan in place?
5. **Maintainable:** Do the JDK, libraries, frameworks, and runtime image have reliable patch sources?
6. **Evidence-based decision:** Document the chosen option, alternatives considered, verification metrics, and conditions requiring re-evaluation.

**Guiding rule:** pick tools that are **functionally sufficient → measured for performance → operable and patchable**. When traffic patterns, resource limits, or Java versions change, re-evaluate instead of keeping an old choice out of habit.

## Still-Useful Reference Materials

- Java 11 `HttpClient` API: https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html
- Java 11 `Files` API: https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html
- Java 11 `jcmd` and Diagnostic Tools: https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html
- Java 11 GC Tuning and ZGC Experimental Status: https://docs.oracle.com/en/java/javase/11/gctuning/available-collectors1.html
- Java 11 `jlink`: https://docs.oracle.com/en/java/javase/11/tools/jlink.html
- Gradle Java Compatibility Matrix (check for your version): https://docs.gradle.org/current/userguide/compatibility.html
- Eclipse Temurin Support Timeline (check per distribution): https://adoptium.net/support/
- Oracle Java SE Support Roadmap: https://www.oracle.com/technetwork/java/javase/tech/eol-135779.html