# Functional, Performance, and Compatibility Acceptance Criteria

## 1. Purpose of Acceptance Criteria

When upgrading an application to JDK 26 or adopting new Java 26 improvements, a clean compilation proves only that the compiler can parse and emit bytecode for the source code. It does not prove that the application produces right results, meets SLAs, operates in the deployment environment, or stays compatible with external libraries and services.

Acceptance criteria must answer three questions:

1. **Functionality:** Does the application produce right results, handle errors, cancel work, and release resources according to its contract?
2. **Performance:** Does the change improve or maintain throughput, latency, startup, warmup, CPU, and memory within agreed limits?
3. **Compatibility:** Do sources, bytecode, APIs, modules, providers, libraries, and deployment targets work across supported JDKs/OSes/CPUs?

Every criterion must define trigger conditions, inputs, expected outcomes, and measurement methods. Never use vague statements like "runs well," "faster," or "no errors" as acceptance criteria.

This lesson applies across the change areas in the Java 26 module: HTTP/3, primitive patterns, structured concurrency, Vector API, security, and JVM optimizations. Specific thresholds must come from your project's SLAs and product requirements; no single performance number fits every application.

## 2. Identify Exact Feature Status Before Acceptance

The first criterion is identifying each feature's status in the exact JDK used for building and running.

### 2.1. Status in JDK 26

| Feature | JDK 26 Status | Basis | Acceptance Approach |
|---|---|---|---|
| HTTP/3 in `java.net.http.HttpClient` | Standard API, stable | JEP 517 | Can enter testing and deployment subject to server/network support |
| Primitive types in patterns, `instanceof`, `switch` | Fourth preview | JEP 530 | Build/run separately with preview; do not treat as stable API |
| Structured Concurrency | Sixth preview | JEP 525 | Build/run separately with preview; test cancellation and failures |
| Lazy Constants | Second preview | JEP 526 | Do not adopt as a default production dependency |
| PEM Encodings | Second preview | JEP 524 | Test separately with preview and monitor API changes across JDKs |
| Vector API | Eleventh incubator | JEP 529 | Requires `jdk.incubator.vector`; isolate dependency and benchmark |
| G1 reduced synchronization between app and GC threads | Stable runtime improvement | JEP 522 | Measure throughput, pauses, and CPU; no preview flag needed |
| AOT object cache supporting any GC | Stable runtime improvement | JEP 516 | Measure startup/warmup and verify cache per runtime/artifact |

### 2.2. Status Changes in JDK 27

JDK 27 updates several preview and incubator features. Therefore, never take JDK 26 binaries or API assumptions to infer JDK 27 compatibility.

| Feature | JDK 26 | JDK 27 |
|---|---|---|
| Primitive patterns | 4th preview — JEP 530 | 5th preview — JEP 532 |
| Structured Concurrency | 6th preview — JEP 525 | 7th preview — JEP 533 |
| Vector API | 11th incubator — JEP 529 | 12th incubator — JEP 537 |
| PEM Encodings | 2nd preview — JEP 524 | 3rd preview — JEP 538 |
| Lazy Constants | 2nd preview — JEP 526 | 3rd preview — JEP 531 |
| HTTP/3 | Standard API since JDK 26 | Continues as standard API |
| G1 | Throughput improvements | G1 becomes default GC in all environments — JEP 523 |
| Compact Object Headers | Opt-in via configuration | Enabled by default in HotSpot — JEP 534 |

As of 27/11/2026, JDK 27 has been released. If a project supports both JDK 26 and JDK 27, maintain separate test lanes for preview and incubator features. Even for stable APIs, test at runtime on both releases to catch behavioral, provider, or default-configuration changes.

### 2.3. Classification Rules for Production Adoption

- **Stable API/feature:** Eligible for production once functional, performance, and compatibility criteria pass.
- **Preview:** Use only when accepting that the API may change or be withdrawn. Isolate build/test profiles and do not publish as a stable dependency for third parties.
- **Incubator:** Experimental API/module; isolate behind an adapter with a stable/scalar fallback path and a migration plan if the API changes.
- **Runtime optimization:** Requires no new APIs, yet still must be benchmarked under realistic workloads and configurations.

A feature marked stable does not mean every server, provider, or CPU supports the same capabilities. For instance, HTTP/3 is a standard API in JDK 26, yet endpoints must still support HTTP/3 and the network must permit QUIC.

## 3. Writing Verifiable Acceptance Criteria

A strong criterion should cover all of the following elements:

| Element | Question to Answer |
|---|---|
| ID | Is there a unique identifier linking requirements, tests, and reports? |
| Preconditions | Which JDK, OS, CPU, configuration, and dataset are used? |
| Action | Which operation or request is executed? |
| Functional outcome | What result, exception, side effect, and resource state are expected? |
| Metrics | How are latency, throughput, memory, or startup measured? |
| Threshold | What value counts as passing? |
| Evidence | Which test report, benchmark, log, JFR recording, or trace proves the result? |

Example criterion in Given/When/Then format:

~~~text
AC-HTTP3-01
Given: JDK 26, HTTPS endpoint supporting HTTP/3, QUIC/UDP permitted,
       client configured with appropriate HTTP/3 discovery.
When:  Send a GET request to the endpoint.
Then:  Response body and status match the API contract;
       actual negotiated protocol is verified as HTTP/3;
       no TLS errors or truncated data occur.
Evidence: Integration test + server access log + client trace.
~~~

Example performance criterion:

~~~text
AC-PERF-01
Given: Identical application build, dataset, CPU quota, memory limit,
       concurrency level, and warmup duration.
When:  Run baseline and candidate builds across multiple trials.
Then:  p95/p99 stays within approved SLO;
       throughput meets or exceeds project minimum;
       RSS and CPU remain within budget.
Evidence: Benchmark report + JFR + GC log + application metrics.
~~~

Never fill in criterion numbers after seeing benchmark results. Thresholds must be agreed before execution to avoid tailoring criteria to favorable measurements.

## 4. Functional Acceptance Criteria

### 4.1. Correctness of Results

For every feature, define:

- Valid and invalid inputs.
- Boundary values, empty data, large inputs, and Unicode data.
- Exact results or acceptable error tolerances.
- Processing order and side effects.
- Exceptions or error responses per contract.
- Behavior when a dependency or environment does not support the feature.

When changing algorithms or runtime optimizations, compare outputs against a reference implementation. For vectorized arithmetic, use a scalar implementation as the verification oracle.

### 4.2. Concurrency and Cancellation

For async HTTP, virtual threads, and structured concurrency, criteria must check:

- Requests or subtasks complete properly when all dependencies succeed.
- When one subtask fails, sibling subtasks are handled or cancelled per policy.
- When the caller is interrupted or times out, child tasks stop properly.
- No threads, sockets, response bodies, file handles, or scopes are leaked.
- Partial results are not returned if the contract requires all tasks to succeed.
- Locks or shared resources are not held longer than necessary.

### 4.3. Safety and Security

Test both allowed and rejected paths:

- Policy-blocked algorithms are never silently reused.
- TLS certificates must pass trust chain, hostname, validity period, and key usage checks.
- HTTP/3 must never bypass TLS validation.
- Invalid inputs are rejected or normalized according to the defined contract.
- Secrets, tokens, and sensitive data never appear in logs or test artifacts.
- Protocol fallbacks or scalar fallbacks must never weaken security policy.

## 5. HTTP/3 and HTTP Client Acceptance Criteria

HTTP/3 in `HttpClient` is a stable API starting in JDK 26. HTTP/3 runs over QUIC/UDP; HTTP/1.1 and HTTP/2 run over TCP. HTTP/3 does not automatically become `HttpClient`'s default protocol; applications must select the preferred version or appropriate discovery mode.

### 5.1. HTTP/3 Functional Acceptance

| ID | Scenario | Expected Result |
|---|---|---|
| HTTP3-01 | HTTPS endpoint supports HTTP/3, UDP/QUIC works | Request completes and actual protocol is HTTP/3 |
| HTTP3-02 | Server lacks HTTP/3 support, client permits fallback | Request completes via HTTP/2 or HTTP/1.1 per discovery mode |
| HTTP3-03 | Only HTTP/3 allowed via `HTTP_3_URI_ONLY` | No fallback; clear error reported if HTTP/3 cannot be established |
| HTTP3-04 | Network blocks UDP or QUIC | Falls back per policy or fails if HTTP/3-only is required |
| HTTP3-05 | Invalid TLS certificate | Handshake rejected; hostname/certificate validation is not bypassed |
| HTTP3-06 | Request involves redirects | Redirects follow policy and re-selected protocol is valid |
| HTTP3-07 | Proxy configured | Verify implementation limits; JDK default `HttpClient` currently does not use HTTP/3 when a proxy is selected |
| HTTP3-08 | Large HTTP request and response bodies | Bodies arrive complete, in order, with no data loss |
| HTTP3-09 | Slow response body | Timeout covers consuming the response body per JDK 26 behavior |
| HTTP3-10 | Reconnecting to the same origin | Connection reuse and Alt-Svc/discovery operate as designed |

HTTP/3 applies only to `https` URIs in the default implementation. If the client configures a proxy or an `SSLContext`/`SSLParameters` incompatible with HTTP/3, requests may not use HTTP/3. Test the exact production configuration rather than only a default client.

### 5.2. Choosing an Intentional Discovery Strategy

Example preferring HTTP/3 while allowing discovery/fallback:

~~~java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_3)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/data"))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
);
~~~

If business rules mandate HTTP/3 exclusively, configure discovery explicitly:

~~~java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/data"))
        .version(HttpClient.Version.HTTP_3)
        .setOption(
                HttpOption.H3_DISCOVERY,
                HttpOption.Http3DiscoveryMode.HTTP_3_URI_ONLY
        )
        .GET()
        .build();
~~~

Acceptance criteria must separate both cases clearly: HTTP/3-preferred with fallback vs. HTTP/3-only. Never check only the configured `HttpClient.Version`; verify the actual negotiated protocol via traces, server logs, or suitable observability tools.

### 5.3. Accepting File-Range Uploads via `FileChannel`

JDK 26 adds `BodyPublishers.ofFileChannel(FileChannel, long, long)` to upload a file range without loading the entire file into the heap.

Verify:

- Valid offset and length handling.
- Only bytes within the requested range are transmitted.
- Data received by the server matches the source file slice byte-for-byte.
- The supplied `FileChannel`'s current position is left unchanged.
- Backpressure, cancellation, and file read errors are handled properly.
- Uploading large files does not grow heap usage proportionally to total file size.

### 5.4. Verifying HTTP Client Behavioral Changes in JDK 26

Several behavioral changes warrant regression tests if your application relies on them:

- `HttpRequest.Builder.timeout` now covers consuming the response body, not just receiving response headers.
- For HTTP/1.1 requests using a `BodyPublisher` reporting `contentLength() == 0` with methods other than POST/PUT, `HttpClient` no longer automatically sends `Content-Length: 0` in the corresponding cases.
- `BodyPublishers.ofFile` standardizes missing-file errors to `FileNotFoundException`.
- The built-in HTTP server changed how `HttpContext` attributes are shared with each `HttpExchange`; each exchange gets its own map by default.

Do not lump all of these changes into a single test. Each behavior needs a focused test case with explicit assertions, applied only where the application uses that functionality.

## 6. Primitive Patterns Acceptance Criteria

Primitive types in patterns, `instanceof`, and `switch` remain in preview in JDK 26. The feature is in fourth preview in JDK 26 and fifth preview in JDK 27.

### 6.1. Functional Checks

For every new pattern used, verify:

- The right branch is chosen for each supported primitive type.
- Exact boundary values of each type's domain.
- Widening/narrowing conversions follow the rules of the active preview release.
- `when` guards match business logic accurately.
- `switch` covers all cases with no unintended dominance.
- `NaN`, positive/negative infinity, `+0.0`, and `-0.0` behave according to business specifications.
- Results match the existing implementation across all valid inputs.

Sample test cases:

| Group | Test Values | Assertion |
|---|---|---|
| Integer boundary | `Integer.MIN_VALUE`, `Integer.MAX_VALUE` | No overflow or wrong branch selection |
| Floating boundary | `NaN`, `POSITIVE_INFINITY` | Specified branch is selected |
| Signed zero | `+0.0`, `-0.0` | Preserves distinction if business rules differentiate them |
| Conversion | Primitive pairs with conversion relationships | Accepts only conversions allowed by the spec |
| Guard | Values right at `when` thresholds | Accurate branch selection at boundaries |
| Switch coverage | All values and pattern labels | Complete coverage, no unintended dominance |

### 6.2. Do Not Confuse Preview with Stable

Build and run on the exact same JDK release:

~~~bash
javac --release 26 --enable-preview -Xlint:preview -d out src/main/java/example/PatternDemo.java
java --enable-preview -cp out example.PatternDemo
~~~

Never compile preview code with JDK 26 and run those class files on JDK 27 merely by adding `--enable-preview`. Class files depending on a release's preview run only on that release.

When testing on JDK 27, recompile with the JDK 27 compiler using `--release 27 --enable-preview`, then run on JDK 27 with `--enable-preview`. Preview APIs or rules may have changed.

## 7. Structured Concurrency Acceptance Criteria

Structured Concurrency is a preview API in both JDK 26 and JDK 27. Evaluate the exact API version because `StructuredTaskScope`, `Joiner`, `Subtask`, and exception/configuration types can change between preview rounds.

### 7.1. Task Lifecycle Checks

| ID | Scenario | Expected Result |
|---|---|---|
| SC-01 | All subtasks succeed | Scope joins and returns result per `Joiner` |
| SC-02 | One subtask fails | Error propagates per policy; sibling subtasks cancelled if `Joiner` requires |
| SC-03 | Caller is interrupted | Scope handles interruption per contract without leaving orphan tasks |
| SC-04 | Deadline expires | Scope is cancelled; caller receives defined result/exception |
| SC-05 | Slow or hung subtask | Timeout/cancellation releases resources as designed |
| SC-06 | Nested scopes | Scope close order is valid; no structure violations |
| SC-07 | Resources inside subtasks | Sockets, response bodies, files, and database resources are closed |
| SC-08 | Context propagation | Scoped values/security context propagate as designed and never leak across requests |

### 7.2. Verifying No Orphan Tasks Remain

After a request finishes or fails:

- No background subtasks continue running beyond the scope's lifetime.
- No threads or resources are retained by cancelled tasks.
- Subtask exceptions are never silently dropped.
- A success response is never returned when a mandatory task has not completed.
- An HTTP-layer timeout does not leave subtasks continuing side effects in the background.

For tasks with external side effects such as database writes or payment calls, cancellation does not automatically roll back actions already sent externally. Criteria must check idempotency, transaction boundaries, and business compensation logic.

### 7.3. Dedicated Build/Test for Preview

~~~bash
javac --release 26 --enable-preview -Xlint:preview -d out src/main/java/example/ConcurrentService.java
java --enable-preview -cp out example.ConcurrentService
~~~

Maintain separate lanes for JDK 26 and JDK 27. Do not expose preview APIs in public libraries or shared modules where consumers cannot pin the exact JDK release.

## 8. Vector API Acceptance Criteria

Vector API in JDK 26 is in its eleventh incubator round. In JDK 27, it moves to its twelfth incubator. The `jdk.incubator.vector` module is not a stable Java SE API and may change or be removed in the future.

### 8.1. Correctness Checks

The vector implementation must match the scalar reference across the committed input domain.

| Test Category | Coverage |
|---|---|
| Vector lanes | Element counts equal to, greater than, and smaller than one vector |
| Tail handling | Element counts not evenly divisible by vector length |
| Mask | Masks align with valid lanes; no out-of-bounds reads or writes |
| Boundary | Empty arrays, single elements, large sizes, non-zero offsets |
| Numeric | Overflow, underflow, `NaN`, infinity, signed zero, and rounding |
| Alignment | Unaligned offsets and addresses if supported by implementation |
| Data types | All primitive types actually used by the algorithm |
| Concurrency | Concurrent callers of vector routines share no unintended mutable state |

Never compare floating-point numbers with `==` when operation reordering can alter rounding. Define absolute/relative error tolerances and cases requiring bitwise equality beforehand.

### 8.2. Performance Checks Across CPUs

The Vector API pays off only when the runtime and CPU support suitable vector instructions. Measure on actual production architectures—for instance, both x86-64 and AArch64 if deployed on both.

Acceptance must answer:

- Is the vector implementation faster than the scalar baseline on the target CPU?
- On other CPUs, does it produce right results with an acceptable fallback?
- Do small input sizes incur higher overhead than scalar code?
- Do tail handling and masking erase performance gains?
- Do allocations or memory bandwidth become bottlenecks?
- Does the JIT actually emit vector instructions under production-like workloads?

### 8.3. Modules and Builds

On the classpath/unnamed module, declare the module at both compile time and runtime:

~~~bash
javac --add-modules jdk.incubator.vector -d out src/main/java/example/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out example.VectorDemo
~~~

In modular applications, declare `requires jdk.incubator.vector;` in `module-info.java`.

`--enable-preview` does not substitute for `--add-modules jdk.incubator.vector`. Preview and incubator are distinct mechanisms.

Keep vector-specific code isolated in a dedicated module or adapter. Provide a scalar implementation both as the reference oracle and as a fallback when running on runtimes without the incubator module or before the API is approved.

## 9. Security Acceptance Criteria

Security improvements must be verified with integration tests and realistic policies, not only unit tests calling APIs directly.

### 9.1. Algorithms and Providers

For policies such as `jdk.crypto.disabledAlgorithms`, `jdk.tls.disabledAlgorithms`, and `jdk.certpath.disabledAlgorithms`, verify each scope:

- Restricted JCA/JCE services cannot be used.
- TLS does not negotiate blocked protocols, ciphers, or signatures.
- PKIX rejects certificate paths violating algorithm or key-size constraints.
- Legacy algorithms are not conflated with disabled algorithms.
- Active providers are logged and belong to the approved list.

Never make a test pass by relaxing security policies or disabling certificate/hostname validation.

### 9.2. TLS and Certificates

Minimum test cases:

- Valid certificate, matching hostname, and trusted chain.
- Expired certificate, mismatched hostname, or incomplete chain.
- Certificate using a policy-blocked algorithm or key size.
- Trust anchor distrusted by policy.
- TLS handshake with a peer supporting only blocked protocols/ciphers.
- TLS handshake with a peer supporting current configurations.
- Proper client/server certificate selection for signature schemes and named groups.

### 9.3. Data Security Criteria

- Never write private keys, passwords, tokens, or raw secrets into test logs.
- Never feed sensitive production data into benchmarks or training runs.
- Restrict access permissions on caches, PEM artifacts, keystores, and test certificates.
- Never disable validation to work around environment issues.
- Failure logs must clearly show which layer's policy/provider rejected the operation.

## 10. JVM Optimization Acceptance Criteria

G1 and AOT cache improvements are runtime optimizations. They require no application API changes, yet their impact must be demonstrated through controlled measurements.

### 10.1. G1 Throughput

JEP 522 improves throughput by reducing synchronization between application threads and GC refinement threads. Verify with workloads involving frequent object reference updates:

- Compare identical application code, datasets, heap sizing, collector, and hardware.
- Measure throughput and CPU utilization.
- Track GC pause p50/p95/p99 and total pause time.
- Check heap occupancy, allocation rate, and native memory.
- Do not assume every workload scales by the same speedup ratio.

JDK 27 makes G1 the default collector in all environments. If supporting JDK 27, check whether applications that previously selected Serial GC via ergonomics in small containers switch to G1.

### 10.2. AOT Cache

JEP 516 enables AOT object caching with every GC, including ZGC. Acceptance requires two configurations:

- Baseline without cache.
- Candidate using a cache built from the exact JDK, OS, CPU, application artifact, and classpath.

Measure:

- Process startup and readiness time.
- Time to first useful request.
- Warmup time to steady-state throughput.
- CPU and RSS during startup.
- Cache file size.
- Training and assembly duration.
- Production cache load success rate.

Incompatible caches must fall back per the chosen deployment mode. For production, verify the application still runs properly when the cache is absent or unusable.

### 10.3. Compact Object Headers in JDK 27

JDK 27 enables Compact Object Headers by default in HotSpot. When supporting JDK 27, measure:

- Heap used/committed and RSS.
- Throughput/latency on object-allocation-heavy workloads.
- Startup and GC pauses.
- Compatibility with JNI/JVMTI agents or libraries making assumptions about object layout.

Native code must never guess or directly read internal object layouts. Use only documented JNI/JVMTI contracts.

## 11. Performance Acceptance Criteria

### 11.1. Selecting Metrics by Change Type

| Metric | Meaning | Applies To |
|---|---|---|
| Startup time | Time from process start to readiness | AOT, runtime upgrades |
| Warmup time | Time until throughput/latency stabilizes | AOT, JIT, vector |
| Throughput | Requests or work units completed per second | HTTP, concurrency, Vector, G1 |
| p50/p95/p99 latency | Latency at key percentiles | HTTP, structured concurrency, G1 |
| CPU utilization | CPU consumed by application and GC | Vector, G1, HTTP/3, AOT |
| Heap/RSS | Heap and total process memory | Vector, G1, AOT, object headers |
| Allocation rate | Object allocation rate | G1, structured concurrency |
| GC pause | Stop-the-world GC pause duration | G1 |
| Network metrics | RTT, retransmissions, packet loss, UDP/TCP, bytes | HTTP/3 |
| Error/cancel rate | Percentage of failed or cancelled requests/tasks | HTTP, structured concurrency |

Never rely on a single metric. If throughput increases while p99 latency breaches SLA, the change still fails acceptance.

### 11.2. Defining Thresholds Before Benchmarking

Every project must define:

- p95/p99 SLOs for critical endpoints.
- Minimum throughput at expected load.
- CPU quota and memory limits.
- Startup/readiness budget.
- Warmup budget during scale-out.
- Permitted error and timeout rates.
- Regression tolerance for secondary metrics.

Illustrative threshold template:

~~~text
Throughput >= [project minimum]
p95 latency <= [service SLO]
p99 latency <= [service SLO]
Startup/readiness <= [startup budget]
RSS <= [container memory budget]
Error rate <= [error budget]
~~~

Replace placeholders with numbers approved by product and operations. Never use numbers from documentation examples or personal laptop benchmarks as production SLOs.

### 11.3. Repeatable Benchmarks

Keep conditions identical between baseline and candidate:

1. Same JDK vendor, feature release, and update build, except for the version under comparison.
2. Same CPU model, OS, container CPU quota, and memory limit.
3. Same heap options, GC collector, and JVM flags when isolating a single feature.
4. Same application artifact, dependencies, dataset, and configuration.
5. Same client count, concurrency, request mix, and load duration.
6. Warmup phase before measuring steady state.
7. Multiple forks/runs reporting medians, percentiles, and variance.
8. Archived logs, JFR recordings, benchmark outputs, and version metadata.

For JVM microbenchmarks, use JMH instead of timing simple loops with `System.nanoTime()`. For end-to-end performance, use a load generator in a production-like environment.

### 11.4. Avoiding Misleading Benchmark Conclusions

Avoid these pitfalls:

- Drawing conclusions from a single run.
- Measuring before JIT warmup completes.
- Comparing cold start against warm start.
- Using tiny datasets unrepresentative of production.
- Running baseline and candidate on different machines.
- Changing multiple JVM flags simultaneously so attribution is lost.
- Tracking only average latency while ignoring p95/p99.
- Measuring CPU while ignoring memory and GC.
- Measuring only a vector microbenchmark without whole-application measurements.
- Ignoring CPU throttling, network congestion, and storage page cache effects.

## 12. Compatibility Acceptance Criteria

Oracle classifies compatibility into three areas: source, binary, and behavioral. All three must be tested during a JDK upgrade.

### 12.1. Source Compatibility

Source compatibility asks: does existing source code compile on the target compiler?

Check:

- Are new or relocated packages/modules referenced properly?
- Does the compiler flag overload ambiguities or newly invalid method references?
- Are preview features enabled for the exact release?
- Are incubator modules resolved?
- Are deprecation/removal warnings handled?
- Do annotation processors, code generators, and compiler plugins support the new JDK?

JDK 26 `javac` may reject certain method references previously accepted due to full JLS capture conversion rules. Therefore, do not compile only newly added files; recompile entire modules and generated sources.

### 12.2. Binary Compatibility

Binary compatibility asks: can already-compiled class files link and load on the new runtime?

Check:

- Do third-party libraries call removed APIs?
- Do JNI/JVMTI/native agents make assumptions about internal JDK layouts or representations?
- Do module descriptors, service providers, and reflection still work?
- Were preview class files carried over to another JDK release?
- Do production classpath/module path settings match test configurations?

Never access internal JDK APIs or JVM object layouts directly. If a native library relies on unpublished internal details, upgrading the JDK can break that binary.

### 12.3. Behavioral Compatibility

Behavioral compatibility asks: does the program still behave according to its prior contract?

JDK 26 changes to verify if used by your application:

| Component | Change to Check |
|---|---|
| `HttpRequest.timeout` | Timeout now covers consuming the response body |
| HTTP/1.1 requests without body | `Content-Length: 0` is no longer automatically sent for methods other than POST/PUT |
| Built-in `HttpServer` | `HttpContext` attributes are no longer shared across exchanges by default |
| RMI TLS | Endpoint identification is enabled by default |
| `Cipher.getInstance` | `NoSuchPaddingException` may be thrown directly instead of wrapped in `NoSuchAlgorithmException` |
| `jmethodID` in native code | Must not be assumed to be a direct pointer to a JVM `Method` |

Apply tests strictly to modules using the relevant APIs. The goal is verifying application contracts, not blindly testing every JDK release note in one monolithic suite.

## 13. JDK and Environment Compatibility Matrix

A suitable matrix for a project upgrading to Java 26 may include:

| Lane | JDK | Purpose |
|---|---|---|
| Baseline | Current production JDK, e.g., JDK 25 | Reference behavior and performance prior to upgrade |
| Candidate | Selected JDK 26 GA/update | Verify Java 26 features and changes |
| Forward compatibility | JDK 27 GA if supported | Verify stable APIs and upcoming runtime changes |
| Preview 26 | JDK 26 with `--enable-preview` | Verify only primitive patterns, structured concurrency, PEM, lazy constants |
| Preview 27 | JDK 27 with `--enable-preview` | Verify corresponding JDK 27 preview rounds |
| Vector 26 | JDK 26 with `--add-modules jdk.incubator.vector` | Verify incubator API and SIMD performance |
| Vector 27 | JDK 27 with matching incubator API | Verify module/API changes and performance |
| CPU matrix | x86-64 and AArch64 if production runs both | Verify vector instructions and architecture-specific behavior |
| Network matrix | HTTP/3 enabled/disabled, UDP blocked, proxies, varied TLS peers | Verify protocol negotiation and fallback |

You do not need to run every lane on every commit. Split them into fast smoke checks on pull requests, full regressions before release, and scheduled performance suites. Before release, however, every lane covering production runtimes must pass.

## 14. Building and Testing Properly with Preview and Incubator

### 14.1. Stable APIs

Use `--release` to restrict language rules and Java SE APIs to the target version:

~~~bash
javac --release 26 -Xlint:all -d out src/main/java/example/App.java
java -cp out example.App
~~~

If the project must still run on Java 25, build with `--release 25` and avoid APIs introduced in JDK 26.

### 14.2. Preview on JDK 26

~~~bash
javac --release 26 --enable-preview -Xlint:preview -d out src/main/java/example/PreviewDemo.java
java --enable-preview -cp out example.PreviewDemo
~~~

Enable preview at both compile time and runtime. JDK 26 preview class files belong exclusively to JDK 26 preview; do not reuse them on JDK 27.

### 14.3. Incubator Vector API

~~~bash
javac --add-modules jdk.incubator.vector -d out src/main/java/example/VectorDemo.java
java --add-modules jdk.incubator.vector -cp out example.VectorDemo
~~~

In modular applications, declare `requires jdk.incubator.vector;` in `module-info.java`. Do not confuse `--add-modules` with `--enable-preview`.

### 14.4. Do Not Mix Preview/Incubator into Stable Production Builds

Create separate profiles/lanes to:

- Build stable sources without preview enabled.
- Build preview sources using the exact matching JDK release.
- Build Vector API code with the incubator module.
- Run runtime tests on the same feature release.
- Verify the dependency tree does not pull preview/incubator artifacts into stable artifacts.
- Package production artifacts solely from approved stable lanes.

## 15. Feature-by-Feature Acceptance Matrix Template

Use the table below as a scaffold for your project test plan. Add specific owners, thresholds, and test IDs before release.

| Area | Functionality | Performance | Compatibility |
|---|---|---|---|
| HTTP/3 | Protocol, TLS, bodies, redirects, fallback, and timeouts work | p95/p99, throughput, connection setup, UDP/network overhead | HTTPS, QUIC, proxies, HTTP/2/1.1 peers |
| Primitive patterns | Branches, guards, boundaries, and conversions are right | No significant regression on modified paths | Release-matched preview, compile/runtime flags |
| Structured concurrency | Join, failure, cancellation, timeout, resource cleanup | Task completion, latency, thread/resource usage | Preview API round, interrupt semantics, frameworks |
| Vector API | Scalar-equivalent results, valid mask/tail/boundary behavior | Meaningful speedup on target CPU, memory within budget | Incubator module, CPU architectures, JDK round |
| Security | Policies, trust chains, hostnames, and algorithm rejection work | TLS handshake cost, crypto throughput, and CPU | Providers, truststores, cert chains, peers |
| G1 | Unchanged business results, error-free GC | Throughput, pauses, CPU, heap/RSS | Default GC and JVM flags on target JDK |
| AOT cache | Cache loads or falls back properly | Startup, readiness, warmup, CPU/RSS, cache size | JDK, OS, CPU, app artifact, classpath |
| Runtime migration | APIs and errors match contract | Within regression budget | Source/binary/behavioral across JDK matrix |

## 16. Sample Pre-Release Acceptance Plan

### 16.1. Before Starting

- Finalize JDK vendor, version/update, and runtime environment.
- Record baseline build, JVM flags, dependency versions, and artifact checksums.
- Lock SLOs and regression budgets.
- Classify features as stable, preview, or incubator.
- Inventory affected modules, endpoints, and native agents.

### 16.2. During Testing

1. Compile the entire project on the target JDK.
2. Run unit tests for modified logic.
3. Run integration tests against real or staging HTTP servers, databases, certificates, and dependencies.
4. Run compatibility tests across supported JDKs/OSes/CPUs.
5. Run security tests under production policies.
6. Run load/performance tests using production-like workloads.
7. Collect JFR recordings, GC logs, HTTP traces, and test reports.
8. Compare results against the baseline and agreed thresholds.

### 16.3. Before Release

- All critical functional tests pass.
- Zero unassessed source, binary, or behavioral errors remain.
- Zero security regressions or policy bypasses exist.
- p95/p99 and throughput meet SLOs.
- CPU, RSS, heap, and startup stay within budgets.
- Preview/incubator features are not unintentionally bundled into stable artifacts.
- Fallback/rollback plans exist for runtime or protocol changes.
- Test evidence is archived alongside the released artifact.

## 17. Pass / Fail Decision Rules

### Pass

A change passes acceptance when:

- All mandatory functional requirements have passing tests and evidence.
- Zero unresolved security or compatibility errors exist.
- Performance metrics fall within agreed thresholds.
- Every JDK/OS/CPU in the support matrix passes.
- Any preview/incubator usage is properly isolated with explicit risk sign-off.

### Fail

Block release if any of the following occurs:

- Functional outputs are wrong or non-deterministic.
- Requests/tasks are lost, orphaned, or fail to cancel properly.
- p95/p99, throughput, or memory breaches SLO.
- HTTP/3-only falls back contrary to requirements or TLS validation is skipped.
- Vector results diverge from the scalar reference beyond allowed tolerance.
- Preview class files are deployed to another runtime release.
- An incubator module becomes an implicit dependency of a stable artifact.
- Security policies were disabled to make tests pass.
- Native agents or libraries are incompatible with the new runtime.

### Conditional Approval

Approve conditionally only when:

- The issue does not affect required functionality, security, or SLAs.
- An owner, deadline, and tracking issue exist.
- A fallback or rollout limit is in place.
- Evidence demonstrates the risk is contained.
- The decision is formally recorded in the release review.

Never use "pass with warning" to mask security bugs, data corruption, or compatibility failures.

## 18. Conclusion

Acceptance criteria for Java 26 must separate functionality, performance, and compatibility. A feature is ready only when tests confirm right behavior, benchmarks prove SLO compliance, and runtimes/dependencies are verified across supported environments.

Key points to remember:

- HTTP/3 is a stable API in JDK 26, yet still requires testing QUIC, HTTPS, proxies, discovery, and fallback.
- Primitive patterns, Structured Concurrency, PEM, and Lazy Constants are preview features in JDK 26; Vector API is an incubator.
- Previews must compile and run on the exact matching JDK release; incubators require explicit module resolution.
- JDK 27 advances preview/incubator rounds, so never reuse JDK 26 preview class files.
- Measure throughput, p95/p99, startup, warmup, CPU, memory, GC, and network under realistic workloads.
- Verify source, binary, and behavioral compatibility, paying attention to HTTP Client and runtime default changes.
- Never enable preview/incubator in stable production artifacts without explicit sign-off.
- Release only when test evidence, SLOs, and the compatibility matrix all pass.

Strong acceptance criteria tell the team precisely which changes can ship, which require more testing, and which must wait. They also establish repeatable evidence for future JDK upgrades.

## Official References

- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Oracle JDK 26 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/26/migrate/preparing-migration.html)
- [The javac Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Java SE 26 Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html)
- [Java SE 26 Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html)
- [StructuredTaskScope — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Vector API — Java SE 26 Incubator Module](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html)
- [HttpClient — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
- [HttpOption.Http3DiscoveryMode — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpOption.Http3DiscoveryMode.html)
- [HTTP Client Updates in Java 26 — Inside Java](https://inside.java/2026/03/04/jdk-26-http-client/)
- [JEP 517 — HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517)
- [JEP 522 — G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522)
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530)
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529)
- [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526)
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview, JDK 27)](https://openjdk.org/jeps/532)
- [JEP 533 — Structured Concurrency (Seventh Preview, JDK 27)](https://openjdk.org/jeps/533)
- [JEP 537 — Vector API (Twelfth Incubator, JDK 27)](https://openjdk.org/jeps/537)
- [JEP 538 — PEM Encodings of Cryptographic Objects (Third Preview, JDK 27)](https://openjdk.org/jeps/538)
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments (JDK 27)](https://openjdk.org/jeps/523)
- [JEP 534 — Compact Object Headers (JDK 27)](https://openjdk.org/jeps/534)
