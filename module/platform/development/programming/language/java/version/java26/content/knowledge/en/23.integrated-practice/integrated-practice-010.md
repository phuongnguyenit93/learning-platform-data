# Error, Resource, Security Test Suite and Acceptance Report

This lab builds an acceptance test suite for a Java 26 service containing flows that call HTTP endpoints, process results with pattern matching, coordinate concurrent tasks, encrypt payloads, and run on a tuned JVM. The goal is to prove the service meets functional contracts, releases resources on both success and failure, protects data, and produces clear evidence for a release decision.

The test suite must separate stable APIs from preview and incubator features. Mandatory production checks rely solely on officially finalized APIs. Structured Concurrency, primitive patterns, PEM preview, and the Vector API may have dedicated experimental lanes, but must not be made mandatory gates to run a production application if the team has not accepted the risk of depending on unstable APIs.

One version update to note explicitly: JDK 27 was released on 15-09-2026 and is newer than JDK 26. JDK 26 remains the target of this lesson; when accepting new deployments, clearly state whether JDK 26 or JDK 27 is being tested and use the exact patch/build supported by the organization. The related preview/incubator APIs remain experimental in JDK 27, so they cannot be considered stable merely because they have appeared across multiple preview/incubator releases.

## 1. Acceptance Scenario

Suppose a team develops an order processing service. Upon receiving an order creation request, the service:

1. Validates input data and classifies business results.
2. Makes HTTP calls to pricing, inventory, and shipping services.
3. Coordinates independent tasks, enforcing timeouts and cancelling work when a branch fails.
4. Encrypts sensitive payloads before sending or storing them.
5. Records results and transaction state.
6. Runs on a JVM capable of using an AOT cache and a garbage collector configured for the target environment.

The test suite must answer four questions:

- **Functional correctness:** Do APIs return the expected status codes, bodies, error codes, and data states per contract?
- **Resource safety:** Are streams, HTTP clients, statements, connections, executors, and child tasks released when every branch completes?
- **Data security:** Do TLS, JAR signing, HPKE, key lifecycles, and logs avoid leaking data or secrets?
- **Deployment readiness:** Is the right JDK and target used, is the cache loaded, does performance meet agreed thresholds, and is rollback possible?

Do not use a single "application starts and runs" check as a substitute for all four categories of evidence. Each category requires dedicated test cases, logs, or verification artifacts.

## 2. Locking Versions and Feature Status Before Writing Tests

Features in Java 26 do not share the same stability level. The table below is the basis for deciding test lanes:

| Feature | Status in JDK 26 | How to include in acceptance |
|---|---|---|
| HTTP/3 for the HTTP Client API — JEP 517 | Official feature | Can be part of production acceptance if server and network support it |
| Pattern matching for `instanceof`, `switch`, and record patterns finalized in earlier releases | Stable API/language | Use in production code and contract tests |
| Primitive Types in Patterns, `instanceof`, and `switch` — JEP 530 | Fourth Preview | Run only in the preview lane with `--enable-preview` |
| Structured Concurrency — JEP 525 | Sixth Preview | Run only in the preview lane with `--enable-preview` |
| Vector API — JEP 529 | Eleventh Incubator | Run only in the incubator lane with `--add-modules jdk.incubator.vector` |
| PEM Encodings — JEP 524 | Second Preview | Run only in the preview lane with `--enable-preview` |
| HPKE in JCA `Cipher` | Official Java SE API since JDK 26 | Can be used in production once provider and suite are verified |
| AOT Object Caching with Any GC — JEP 516 | Official JVM feature | Verify cache on exact target; measure gains via benchmarks |
| G1 GC throughput — JEP 522 | Official JVM optimization | Evaluate via load and GC measurements, not unit tests |
| Remove the Applet API — JEP 504 | Removed API | Verify dependencies no longer reference the removed API |

JDK 27 continues advancing preview/incubator counts:

| Feature | JDK 27 | Acceptance implication |
|---|---|---|
| Structured Concurrency | JEP 533, Seventh Preview | Still requires preview flag; API continued changing |
| Vector API | JEP 537, Twelfth Incubator | Still an incubator module |
| Primitive Types in Patterns | JEP 532, Fifth Preview | Still not a stable language feature |
| PEM Encodings | JEP 538, Third Preview | Still should not be a default production dependency |

As of 28-11-2026, Oracle released JDK 27.0.1.1 on 17-11-2026; corresponding builds from other vendors may carry distinct build numbers. For new deployments, select the latest patch still supported by the vendor and approved by the organization. JDK 26 is the target for this lesson's examples, not the newest release available today.

When upgrading to JDK 27, also check stable changes: JEP 523 makes G1 the default garbage collector in all environments; JEP 527 adds post-quantum hybrid key exchange for TLS 1.3; JEP 536 enables JFR in-process data redaction for command-line arguments, environment variables, and system properties by default. JDK 27 also adds `jcmd VM.security_properties` to inspect effective security properties and reports open file descriptor counts in `VM.info` on supported platforms.

JDK 27 adds `AOTMode=required` as an alias for `AOTMode=on`; release notes recommend using `required` instead of `on` because `on` is expected to be deprecated and removed in the future. The JDK 26 examples in this lesson still use `on`; when targeting JDK 27, update the commands and record the exact mode in the report. Also audit startup scripts to remove deleted launcher options such as `-noverify`, `-Xverify:none`, `-noclassgc`, and `-verifyremote`. Do not retain legacy options merely because earlier JVMs ignored or accepted them.

For JDK 26 preview features, both compilation and execution must enable preview using the exact JDK 26. Incubator modules must be added to the module graph via `--add-modules`; do not conflate this requirement with the preview flag. An artifact compiled with JDK 26 preview features must not be treated as a stable Java artifact runnable arbitrarily on other JDKs.

## 3. Building a Contract-Based Test Plan

Before running tests, explicitly document requirements, preconditions, expected results, and evidence. Each test case needs a stable ID so the acceptance report can trace back to logs, test reports, and builds.

| Category | What to verify | Evidence |
|---|---|---|
| HTTP contract | Method, path, status, headers, schema, timeout, retry | Test report and sanitized response captures |
| Pattern matching | Every result type, error branches, null, and unsupported types | Unit/contract tests |
| Concurrency | Results, timeouts, cancellation, subtask failures, no leaked tasks | Test report, thread/task metrics |
| Resource lifecycle | Closing streams, response bodies, connections, statements, executors | Close-tracking tests and integration tests |
| Security | TLS, HPKE, JAR signatures, key access, secret handling | Verification output, security scans, audit evidence |
| AOT/JVM | Cache compatibility, GC behavior, startup, and warm-up | JVM logs, benchmark reports, target metadata |
| Migration | Removed APIs, preview flags, JDK builds, and dependencies | Compile reports, dependency reports, runtime inventory |

Define severities before executing tests:

- **Blocker:** can leak data/secrets, corrupt business data, bypass signature checks, or prevent the service from starting on a supported target.
- **Major:** timeout/cancellation bugs, resource leaks, broken HTTP contracts, or performance exceeding operational thresholds.
- **Minor:** log/metric discrepancies or messages that do not affect data or core contracts.
- **Observation:** acceptable difference with an assigned owner and tracking plan.

Do not downgrade severities just to achieve a PASS status. A security flaw or data corruption issue must not be reclassified as an observation without remediation and an accountable owner.

## 4. Testing HTTP Client and HTTP/3

JEP 517 adds HTTP/3 to the Java HTTP Client API. Tests must verify both the response contract and the protocol actually negotiated. Calling the API with an `HTTP_3` preference does not by itself prove the connection used HTTP/3; inspect `HttpResponse.version()`.

Example checking an HTTP/3 endpoint in an acceptance environment with a QUIC-capable server:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.junit.jupiter.api.Test;

class Http3AcceptanceTest {
    @Test
    void orderEndpointUsesHttp3AndReturnsAccepted() throws Exception {
        try (HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_3)
                .connectTimeout(Duration.ofSeconds(3))
                .build()) {

            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create("https://orders.test.example/api/orders"))
                    .timeout(Duration.ofSeconds(5))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            """
                            {"customerId":"c-42","sku":"SKU-7","quantity":2}
                            """))
                    .build();

            HttpResponse<String> response =
                    client.send(request, HttpResponse.BodyHandlers.ofString());

            assertEquals(202, response.statusCode());
            assertEquals(HttpClient.Version.HTTP_3, response.version());
        }
    }
}
~~~

The domain and payload in the example are synthetic data. Real tests must use test/staging endpoints and synthetic data.

Separate two policies:

- If the contract requires HTTP/3, tests must assert `response.version()` is `HTTP_3`. The test environment must permit QUIC/UDP, TLS, and the corresponding network path.
- If HTTP/3 is only a preference, test fallback against the list of protocols permitted by your organization. Do not force a test to pass by accepting any protocol if production policy requires HTTP/2 or newer.

Cases to include:

| Suggested ID | Condition | What to verify |
|---|---|---|
| HTTP-001 | Healthy HTTP/3 server | Status, schema, and `HTTP_3` version match |
| HTTP-002 | Server does not support HTTP/3 | Falls back per policy; does not assume HTTP/3 was used |
| HTTP-003 | Untrusted certificate | TLS handshake fails; never disable certificate checks to make tests pass |
| HTTP-004 | Response slower than request timeout | Client terminates according to timeout contract |
| HTTP-005 | Server returns 4xx/5xx | Error codes and Problem Details match contract |
| HTTP-006 | Large body or long stream | Reads full data, closes body, and does not hold connections outside scope |
| HTTP-007 | Connection reset mid-flight | Error mapped properly; retries happen only per policy |
| HTTP-008 | Retry with same idempotency key | Does not create duplicate orders or payments when API promises idempotency |

Do not use a short fixed timeout to measure performance in unit tests. Use a test server capable of controlling delays, resets, and response bodies; wait times must be stable enough to avoid flaky tests. Verify timeouts and retries via final state, call counts, and idempotency records.

## 5. Testing Pattern Matching and Error Contracts

Reference-type pattern matching, switch type patterns, and record patterns have been stable since releases prior to Java 26. They fit classifying API outcomes cleanly without manual casts.

Example result model:

~~~java
import java.time.Duration;
import java.util.UUID;

sealed interface OrderResult
        permits Accepted, Rejected, RetryLater { }

record Accepted(UUID orderId) implements OrderResult { }

record Rejected(String code, int httpStatus)
        implements OrderResult { }

record RetryLater(Duration retryAfter) implements OrderResult { }

final class OrderResultMapper {
    static String metricName(OrderResult result) {
        return switch (result) {
            case Accepted accepted ->
                    "order.accepted";
            case Rejected rejected ->
                    "order.rejected." + rejected.code();
            case RetryLater retry ->
                    "order.retry";
        };
    }
}
~~~

Contract tests must cover every permitted result type:

- `Accepted` contains a valid order ID and success status.
- `Rejected` contains a stable error code and HTTP status matching the API contract.
- `RetryLater` has `retryAfter` within valid bounds.
- `null` is handled per policy; switching on `null` can throw `NullPointerException` without a `null` case.
- If the sealed hierarchy changes, compilation/tests catch unhandled new branches.

Do not use primitive patterns in a JDK 26 production baseline unless preview dependencies are accepted. JEP 530 in JDK 26 is a Fourth Preview; to evaluate it, use a separate lane compiled and run with `--enable-preview`. When moving to JDK 27, re-check JEP 532 and its Javadoc; do not carry preview conclusions from JDK 26 into another release.

Error cases to cover:

| Input | Expected result |
|---|---|
| Missing customer ID | Validation error with public error code |
| Quantity 0 or negative | Rejected before persisting data |
| Non-existent SKU | Not found per contract |
| Insufficient inventory | Conflict or published business code |
| Upstream pricing service timeout | Retryable error or gateway timeout per policy |
| Malformed upstream JSON schema | Upstream error; never mapped into a valid order |
| New `Result` subtype unhandled by mapper | Compile/test catches contract change |

Do not assert entire exception messages unless the message is part of the API contract. Prefer exception types, error codes, HTTP status codes, and post-error data state.

## 6. Testing Concurrency, Timeouts, and Cancellation

In the production baseline, use stable concurrency APIs such as `ExecutorService`, virtual threads, `CompletableFuture`, or other finalized mechanisms. A task group needs explicit timeouts, resource bounds, and a cancellation policy.

If using JDK 26 Structured Concurrency (JEP 525), note it is the Sixth Preview. Acceptance tests in the preview lane should focus on:

- When a child task fails, does the scope report errors according to its policy?
- Does timeout or cancellation signal remaining tasks to stop?
- After the scope closes, do any child tasks continue running beyond the expected lifetime?
- Are child task exceptions preserved with their root causes for diagnostics?
- Are child task resources released when the parent fails or is interrupted?

Do not copy `StructuredTaskScope` examples from older JDKs without reading the JDK 26 Javadoc; the API changed across multiple previews. Compile and run this lane with the exact JDK 26 and `--enable-preview`. If testing on JDK 27, use JDK 27's API and preview flag, and document it as JEP 533 Seventh Preview.

Concurrency test matrix:

| Suggested ID | Scenario | Outcome |
|---|---|---|
| CON-001 | Three upstreams succeed together | Aggregated result accurate with no lost data |
| CON-002 | One upstream fails early | Remaining branches cancelled or continued per policy |
| CON-003 | One upstream times out | Request finishes within committed deadline |
| CON-004 | Caller is cancelled | Child tasks stop and resources are released |
| CON-005 | Many concurrent requests | Does not exceed connection/thread/task limits |
| CON-006 | Concurrent retries with same idempotency key | Only one business side effect occurs |
| CON-007 | One child task throws an exception | Exception propagated and reported with true root cause |

Do not use `Thread.sleep` hoping threads execute in a given order. Use latches, barriers, `Future`s, or test servers with controllable response timing. Verify zero lingering live tasks after test completion and collect all task exceptions.

## 7. Testing Resource Lifecycles

A single request can allocate multiple resources: `HttpClient`, response body streams, file streams, JDBC `Connection`, `Statement`, `ResultSet`, executors, and child tasks. Every resource must have a clear owner and closing scope.

### 7.1. HTTP Response Body

When using `BodyHandlers.ofInputStream()`, the caller is responsible for closing the stream. Do not retain a response body past the end of the request scope.

~~~java
try (HttpClient client = HttpClient.newBuilder().build()) {
    HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://files.test.example/export"))
            .GET()
            .build();

    HttpResponse<java.io.InputStream> response =
            client.send(request, HttpResponse.BodyHandlers.ofInputStream());

    try (java.io.InputStream body = response.body()) {
        byte[] payload = body.readAllBytes();
        // Process payload while stream remains open.
    }
}
~~~

If the body is handed off to another consumer, transfer stream ownership explicitly and define which consumer closes it. Never both close it in the caller and assume the consumer can still read from it.

### 7.2. JDBC

With JDBC, close in reverse order: `ResultSet`, `Statement`, `Connection`. Use try-with-resources so closing still runs when SQL statements or data mapping throw exceptions.

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "SELECT id, status FROM orders WHERE id = ?")) {

    statement.setObject(1, orderId);

    try (var resultSet = statement.executeQuery()) {
        if (!resultSet.next()) {
            throw new OrderNotFoundException(orderId);
        }

        return new OrderView(
                resultSet.getObject("id", UUID.class),
                resultSet.getString("status"));
    }
}
~~~

If transactions are framework-managed, follow the framework owner and transaction manager rules; do not manually close a connection held by the framework for an active transaction.

### 7.3. Executors and Child Tasks

Current `ExecutorService` implements `AutoCloseable`, allowing management via try-with-resources in an appropriate scope. Ensure tasks finish or are cancelled before the scope closes. Never wrap a shared executor in a single request's try-with-resources and shut it down after one call; lifecycle must match the executor's owner.

Verify via:

- Stream/statement wrappers recording that `close()` was invoked.
- Mid-execution exception tests confirming all opened resources are closed.
- Integration tests checking that connection pools do not increase leased connections after requests finish.
- Verifying no live tasks/threads remain after cancellation.
- Monitoring file descriptors, connection pool metrics, and heap/thread metrics under stress tests.

On JDK 27, `jcmd VM.info` can display open file descriptor counts on supported platforms. Compare metrics before and after a repeated sequence of requests to spot non-recovering upward trends; do not use a single snapshot as proof of a leak.

Do not hard-code exact file descriptor counts or single-run GC timings as rigid assertions in unit tests. Use thresholds and trends in controlled performance/stress environments.

## 8. Testing HPKE and Sensitive Data

JDK 26 provides the HPKE `Cipher` algorithm per RFC 9180 along with `HPKEParameterSpec`. This is an official Java SE API starting in JDK 26, requiring no `--enable-preview`. HPKE combines KEM, KDF, and AEAD; tests must confirm sender and recipient use the same suite, `info`, and AAD.

Mandatory security cases:

| Suggested ID | Test | Outcome |
|---|---|---|
| SEC-001 | Sender encrypts with recipient public key, recipient decrypts with private key | Plaintext recovered accurately |
| SEC-002 | Modify one byte of ciphertext | Decryption fails |
| SEC-003 | Use different AAD | Authentication fails |
| SEC-004 | Use a different recipient private key | Decryption fails |
| SEC-005 | Mismatched KEM/KDF/AEAD | Initialization rejected or errors per provider contract |
| SEC-006 | Swap encapsulation | Decryption fails |
| SEC-007 | Base mode receives payload | Must not be treated as proof of sender authentication |
| SEC-008 | Replay an old envelope | Application enforces its own replay policy |
| SEC-009 | JDK 27 target requiring PQ hybrid TLS 1.3 | Handshake negotiates a key exchange group within policy |

Base mode does not authenticate the sender's identity. If business rules require sender verification, use HPKE auth mode, PSK mode, or protocol-level signatures/authentication per a reviewed design. HPKE also does not automatically prevent replay across sessions; APIs must check message IDs, counters, or business state.

An example tamper check should assert that decryption throws an authentication error:

~~~java
byte[] damaged = ciphertext.clone();
damaged[0] ^= 1;

assertThrows(
        java.security.GeneralSecurityException.class,
        () -> decryptWithHpke(recipientPrivateKey, encapsulation,
                              info, aad, damaged));
~~~

The `decryptWithHpke` helper in the example represents an adapter using JDK 26's `HPKEParameterSpec` and `Cipher`. In real tests, use plaintext only after `doFinal()` completes successfully; never log sensitive ciphertext alongside key material or plaintext.

## 9. Testing JAR Signatures and Secret Management

Release artifacts must be signed and verified under current algorithm policies. Run `keytool`/`jarsigner` using password prompts or protected secret sources; never place literal passwords on command lines, shell history, CI logs, or repositories.

Acceptance steps:

1. Verify the keystore contains the right alias and private key entry.
2. Verify certificate chain, fingerprint, validity period, and code-signing purpose.
3. Sign the artifact in a job authorized to access the key.
4. Use a trusted timestamp service if release procedures require it.
5. Run strict verification.
6. Publish the artifact only after signature and signer identity pass policy.

Verification command:

~~~sh
jarsigner -verify -strict -verbose -certs app-signed.jar
~~~

Do not pass store passwords or key passwords when only verifying signatures. A cryptographically valid signature does not by itself prove the certificate belongs to the expected organization; match the fingerprint and trust chain.

Additional checks:

- No secrets in logs, crash dumps, or reports.
- Private keys are never packaged inside JARs or runtime containers.
- Keystore read access and HSM usage permissions are granted solely to release jobs.
- Disabled algorithms are never re-enabled merely to accept legacy signatures.
- If using JDK 26's PEM Encodings API (JEP 524), remember it is the Second Preview; isolate it in its own lane and never make it a required production baseline dependency.

JDK 27 adds post-quantum hybrid key exchange for TLS 1.3 via JEP 527. If the deployment target is JDK 27 and policy requires hybrid key exchange, inspect real handshakes and the negotiated `key_share` group. This protects the TLS transport channel; do not confuse it with RFC 9180 HPKE payload encryption.

## 10. Testing AOT Cache and JVM Performance

AOT object caching with any GC (JEP 516) is an official JDK 26 optimization. Acceptance must prove the cache matches the exact application artifact, JDK release, OS, and CPU architecture. A mismatched cache can be silently skipped under `AOTMode=auto`, so fail-fast verification in staging is mandatory.

Steps:

- Build the cache from the exact build and classpath to be deployed.
- Train using representative startup and business workloads.
- Build a separate cache for each target OS/CPU/JDK.
- Verify the cache with `AOTMode=on`.
- Use `AOTMode=auto` in production if fallback is desired when a cache is incompatible.
- Capture AOT logs confirming the cache actually loaded.
- Deploy and roll back the application and its matching cache as an immutable pair.

On JDK 27, use `AOTMode=required` instead of `AOTMode=on` to enforce cache loading and avoid relying on an option slated for replacement. JDK 26 still uses `AOTMode=on` per its release documentation.

JEP 522 improves G1 throughput by reducing synchronization. If production uses G1, measure before/after throughput, pause times, allocation rates, and CPU utilization on the same workload. Never conclude improvements from a single run or a unit test.

If targeting JDK 27, G1 becomes the default collector in all environments per JEP 523. State the actual collector explicitly in the acceptance report rather than relying on an earlier release's defaults; explicit collector flags in JVM options still need target verification.

The Vector API in JDK 26 remains in its Eleventh Incubator. If experimenting with it, compare vector outputs against a scalar reference across empty inputs, single elements, lengths not divisible by vector lanes, boundary values, and overflow cases. Benchmark separately on target CPUs; do not assume every CPU shares the same vector width or speedup.

Benchmarking rules:

- Run warm-up and multiple iterations; record JDK build, CPU, OS, GC, and heap.
- Separate cold start, warm start, and steady-state throughput.
- Feed identical inputs to scalar and vector implementations.
- Verify results via checksum or equality so dead-code elimination does not optimize away the benchmarked code.
- Never put rigid millisecond thresholds inside unit tests.
- Adopt optimizations in production only when measured gains outweigh added complexity and compatibility risks.

## 11. Stable, Preview, and Incubator Lanes in CI

An acceptance pipeline should have at least three independent lanes:

| Lane | Components | Execution conditions | Release gate |
|---|---|---|---|
| Stable production | HTTP Client HTTP/3, finalized pattern matching, HPKE, keytool/jarsigner, AOT/G1 | Supported JDK build; preview disabled | Mandatory PASS |
| Preview evaluation | Structured Concurrency, primitive patterns, PEM preview | JDK 26 with `--enable-preview` when evaluating JDK 26; other JDKs must use their exact release and APIs | Not a default production gate |
| Incubator evaluation | Vector API | `--add-modules jdk.incubator.vector` and exact JDK incubator version | Not a default production gate |

Example compile/run commands for the preview lane on JDK 26:

~~~sh
javac --release 26 --enable-preview -d out-preview src-preview/*.java
java --enable-preview -cp out-preview com.example.PreviewAcceptance
~~~

Example for the Vector API incubator:

~~~sh
javac --release 26 --add-modules jdk.incubator.vector \
  -d out-vector src-vector/*.java

java --add-modules jdk.incubator.vector \
  -cp out-vector com.example.VectorAcceptance
~~~

If a module uses both preview features and the Vector API, compile and run must pass both appropriate flags. Do not add `--enable-preview` for an incubator API unless another preview feature requires it.

Preview/incubator lanes must record:

- JDK vendor, full version string, and feature release.
- JEP/API version under evaluation.
- Compiler and runtime flags.
- Test cases executed.
- Justification for testing and accountable owner.
- Plan to remove, update, or replace if the API changes.

Never ship preview/incubator dependencies merely because the experimental lane passed. Production adoption requires architecture approval, migration-cost assessment, and a fallback plan.

## 12. Consolidated Test Matrix

The table below serves as a starter set of test IDs. Teams should adapt expected results to the service's actual contracts.

| ID | Category | Scenario | PASS criteria |
|---|---|---|---|
| INT-001 | HTTP | HTTP/3 endpoint succeeds | Status/body accurate and protocol matches policy |
| INT-002 | HTTP | Upstream timeout | Request finishes by deadline without partial orders |
| INT-003 | HTTP | Upstream 5xx | Accurate error mapping, bounded retries |
| INT-004 | Pattern | Each `OrderResult` subtype | Mapper returns expected output |
| INT-005 | Pattern | Null or invalid subtype | Errors conform to null/error contract |
| INT-006 | Concurrency | One child task fails | Cancellation and error handling follow policy |
| INT-007 | Concurrency | Caller cancelled | Zero tasks remain outside scope |
| INT-008 | Resource | HTTP body stream read completes | Stream closed by single owner |
| INT-009 | Resource | JDBC query fails mid-flight | `ResultSet`, `Statement`, and `Connection` closed |
| INT-010 | Resource | Pool stress | No growth in leaked/borrowed connections |
| INT-011 | Security | HPKE round-trip | Plaintext recovered accurately |
| INT-012 | Security | Tamper ciphertext/AAD | Decryption fails |
| INT-013 | Security | Replay envelope | Replay policy rejects or returns idempotent result per contract |
| INT-014 | Security | JAR signature | Strict verification and signer identity meet policy |
| INT-015 | Security | Secret scan | Zero passwords/private keys/tokens found in logs/artifacts |
| INT-016 | JVM | Target-matched AOT cache | `AOTMode=on` loads successfully |
| INT-017 | JVM | Mismatched cache | Fails fast in staging or falls back with logged warning per policy |
| INT-018 | JVM | G1 workload | Throughput/pauses meet agreed thresholds |
| INT-019 | Vector | Vector vs. scalar comparison | Identical results across test inputs |
| INT-020 | Compatibility | Production lane compile | No preview/incubator usage outside allowlist |
| INT-021 | Compatibility | Dependency scan | No dependence on removed APIs like the Applet API |
| INT-022 | Compatibility | JDK matrix | Tests pass on all declared target JDKs |
| INT-023 | Security/JDK 27 | TLS 1.3 post-quantum hybrid key exchange | Negotiated `key_share` group satisfies policy |

## 13. Acceptance Criteria

A build may be marked ACCEPTED only when all agreed mandatory conditions are met:

- All Blocker and Major tests in the stable production lane PASS.
- Zero unresolved data corruption, partial transactions, or resource leaks.
- Zero secrets or sensitive plaintexts in logs/artifacts.
- HTTP/TLS and JAR signatures satisfy trust policies.
- HPKE tests verify ciphertext/AAD tampering is rejected and sender authentication matches requirements.
- AOT cache is validated on the exact target with logs proving load status.
- Performance meets predefined thresholds on representative workloads.
- Preview/incubator usage is documented separately and not mistaken for stable dependencies.
- Rollback evidence exists for both the application artifact and matching cache.
- Every accepted observation has an owner and due date.

If any Blocker exists, the result is REJECTED. If only approved Major exceptions remain, the status must be CONDITIONAL ACCEPTANCE with owner, deadline, blast radius, and rollback plan. Never mark unrun tests as PASS; record NOT RUN with the reason.

## 14. Acceptance Report Template

Use the following template to archive alongside build artifacts or release records. Never place passwords, private keys, access tokens, personal data, or sensitive plaintexts inside the report.

~~~text
ACCEPTANCE REPORT
Project:
Service:
Build ID / Commit:
Test date:
Environment:
JDK vendor:
JDK full version:
OS / CPU architecture:
Container image digest:
Application checksum:
Classpath checksum:
GC:
AOT cache ID / checksum:

RESULT: ACCEPTED | CONDITIONAL ACCEPTANCE | REJECTED

SUMMARY
- Total test cases:
- PASS:
- FAIL:
- NOT RUN:
- Blockers:
- Major issues:
- Observations:

FUNCTIONAL
- HTTP/3 policy:
- HTTP status/schema:
- Pattern matching contract:
- Error mapping:
- Idempotency:

RESOURCE
- HTTP body/stream cleanup:
- JDBC cleanup:
- Executor/task cleanup:
- Connection pool:
- Leak/stress evidence:

SECURITY
- TLS/certificate validation:
- TLS key exchange group, if required by policy:
- HPKE suite and tamper tests:
- Sender authentication policy:
- Replay policy:
- JAR signature and signer identity:
- Secret scan:
- JFR command-line/environment/property redaction, if using JDK 27:
- Security warnings:

JVM / PERFORMANCE
- AOT cache compatibility:
- AOT cache load evidence:
- GC:
- Cold start:
- Warm start:
- Throughput / p95 / p99:
- Vector comparison, if applicable:

PREVIEW / INCUBATOR
- JEP/API:
- JDK release:
- Compiler/runtime flags:
- Result:
- Production dependency: YES | NO

DEFECTS / EXCEPTIONS
- ID:
- Severity:
- Impact:
- Owner:
- Due date:
- Mitigation:
- Rollback plan:

EVIDENCE
- Test report path:
- Sanitized logs:
- Signature verification output:
- AOT/JFR/GC evidence:
- Benchmark report:

APPROVED BY:
DATE:
~~~

Store the report as a pipeline artifact keyed by build ID without overwriting prior builds' reports. When attaching logs, strip `Authorization` headers, cookies, key material, passwords, tokens, and sensitive payloads before archiving.

## 15. Common Acceptance Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Checking only status 200 | Fails to verify schema, protocol, or side effects | Inspect body, headers, version, and persisted state |
| Sending HTTP/3 preference and assuming HTTP/3 was used | Client may fall back to another protocol | Check `HttpResponse.version()` |
| Using preview APIs in a stable build | Increases compatibility and operational risk | Isolate a preview lane and enable exact flags |
| Using Vector API with no scalar baseline | Cannot prove numerical correctness | Compare vector/scalar outputs across boundary inputs |
| Testing concurrency only when every task succeeds | Misses cancellation, timeouts, and task leaks | Inject failures per branch and verify scope cleanup |
| Closing HTTP client while forgetting the body stream | Response body continues holding resources | Close stream via try-with-resources |
| Mocking JDBC and concluding rollback works | Mocks do not verify real database transactions | Run integration tests against a real database |
| Treating HPKE base mode as sender authentication | Base mode does not verify sender identity | Use auth/PSK mode or signatures per threat model |
| Testing only HPKE round-trip | Misses tampering, bad AAD, or replays | Add negative and replay tests |
| JAR verified without checking the signer | Valid signature does not mean a trusted signer | Match fingerprint, chain, and trust policy |
| Treating `AOTMode=auto` success as proof the cache loaded | JVM falls back silently if cache fails to load | Test staging with `AOTMode=on` and inspect logs |
| Putting performance thresholds in unit tests | Easily flakes under machine load | Use dedicated benchmark/performance environments |
| Marking unexecuted tests as PASS | Undermines acceptance credibility | Mark NOT RUN with justification |
| Putting secrets into reports or logs | Creates extra copies of secrets | Sanitize before archiving evidence |
| Carrying JDK 26 tests onto JDK 27 without updating flags | Preview/incubator APIs and JEPs changed | Maintain separate matrices per JDK release |

## 16. Final Pre-Signoff Checklist

- [ ] Exact JDK vendor, full version string, OS, and CPU architecture recorded.
- [ ] Production lane verified to use only stable APIs.
- [ ] Preview and incubator JEPs plus compiler/runtime flags documented separately.
- [ ] HTTP contract verifies status, schema, timeout, protocol, and retry.
- [ ] Pattern matching handles all subtypes and `null` per contract.
- [ ] Concurrency tests cover failure, cancellation, timeouts, and task-leak checks.
- [ ] HTTP bodies, streams, JDBC resources, and executors are closed by their proper owners.
- [ ] Transactions leave no partial data on error.
- [ ] HPKE has round-trip, tamper, wrong-key, AAD, and sender-auth tests.
- [ ] TLS certificates and JAR signers are verified against trust policies.
- [ ] Zero passwords, tokens, private keys, or sensitive plaintexts in logs/reports.
- [ ] AOT cache is matched to the exact application artifact and target.
- [ ] `AOTMode=on` passes in staging; production fallback is monitored.
- [ ] G1/AOT/Vector performance measured with representative workloads.
- [ ] No dependence on the removed Applet API or obsolete APIs.
- [ ] All Blockers/Majors have explicit dispositions.
- [ ] Report includes evidence, owner, signoff, and rollback plan.
- [ ] Publish artifacts only after acceptance meets policy.

## References

- [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): status of JEPs in JDK 26, including HTTP/3, Structured Concurrency, Vector API, primitive patterns, PEM, AOT, and G1.
- [Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): HTTP Client, HTTP/3 changes, and runtime improvements.
- [Java SE 26 Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html): exact inventory of preview APIs in JDK 26.
- [JEP 517 — HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517): HTTP/3 support in the Java HTTP Client.
- [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): status and goals of the concurrency API in JDK 26.
- [JEP 529 — Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529): incubator status and vector computation model.
- [JEP 530 — Primitive Types in Patterns, instanceof, and switch (Fourth Preview)](https://openjdk.org/jeps/530): preview scope of primitive patterns.
- [RFC 9180 — Hybrid Public Key Encryption](https://www.rfc-editor.org/rfc/rfc9180): KEM, KDF, AEAD model, and HPKE modes.
- [Java SE 26 — HPKEParameterSpec](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/spec/HPKEParameterSpec.html): parameters and suites for HPKE in JDK 26.
- [Java SE 26 — Cipher](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/crypto/Cipher.html): encryption API, AAD, and `doFinal` operations.
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): AOT object caching and compatibility across garbage collectors.
- [JEP 522 — G1 GC: Improve Throughput by Reducing Synchronization](https://openjdk.org/jeps/522): G1 throughput change in JDK 26.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): current JDK 27 status, continued preview/incubator features, and upgrade checks.
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): structured concurrency, Vector API, primitive patterns, PEM, and TLS 1.3 hybrid key exchange in JDK 27.
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): default collector change in JDK 27.
- [JEP 527 — Post-Quantum Hybrid Key Exchange for TLS 1.3](https://openjdk.org/jeps/527): post-quantum hybrid key exchange for TLS 1.3 in JDK 27.
- [JEP 536 — JFR In-Process Data Redaction](https://openjdk.org/jeps/536): in-process redaction of sensitive data before writing JFR recordings in JDK 27.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured HTTP error format.
