# Checking Features and API Changes Before Upgrading Versions

An HTTP client running stably today can still break when upgrading library versions: source code may no longer compile, old methods may be removed, exceptions may shift, default timeouts may change, or an update may pull in an incompatible HTTP transport. In service-integration systems, these regressions are dangerous because many defects surface only during slow networks, `429` gateway responses, server connection drops, or token expiration.

This lesson belongs to the **Library Selection** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Its scope is **designing a reliable HTTP client**: URIs, headers, methods, and responses; authentication, timeouts, retries, and connections; error handling, observability, and abnormal network testing. Examples use **JDK `HttpClient`, Spring `RestClient`/`WebClient`**, and external service SDKs. The goal is establishing an evidence-based upgrade workflow: knowing exactly which versions change, which changes impact the application, and what to test before deployment.

## 1. What Does "Upgrading a Version" Actually Change?

Upgrading a library is not merely editing a version number in `pom.xml` or `build.gradle`. At least four compatibility layers must be evaluated:

| Layer | Check Question | Typical Failure Symptoms |
| --- | --- | --- |
| **Source compatibility** | Does existing Java/Kotlin code still compile against the new API? | Removed/renamed methods, changed parameter types, return types, builders |
| **Binary compatibility** | Do compiled classes and dependent libraries link properly at runtime? | `NoSuchMethodError`, `NoClassDefFoundError`, `LinkageError` |
| **Behavioral compatibility** | Given the same request, does the client produce identical URIs, headers, bodies, and response handling? | Altered URI encoding, different `4xx/5xx` exceptions, unexpected retries/redirects |
| **Operational / runtime compatibility** | Is the library still compatible with the JDK, framework, transport, TLS, pooling, and deployment environment? | Connection failures, TLS errors, increased latency, pool exhaustion, rising memory |

**Major/minor/patch** numbers are only initial indicators. For libraries following Semantic Versioning, major releases usually introduce breaking changes, minor releases add backward-compatible features, and patches fix bugs. However, each project sets its own rules; a minor bump can still alter defaults, transitive dependencies, or error behavior. **Never conclude "safe" from a version number alone.**

Three kinds of updates must also be separated:

- **Direct library upgrade:** e.g., changing the declared version of an HTTP transport library or SDK.
- **Ecosystem upgrade via BOM/framework:** upgrading Spring Boot or dependency management can simultaneously change Spring Framework, Reactor, Netty, Jackson, and related dependencies.
- **Runtime upgrade:** changing the JDK, TLS stack, or container environment can affect `java.net.http.HttpClient` even when application code stays untouched.

A single upgrade may span multiple categories. Record the **actually resolved** versions at build and runtime, not just the desired versions in configuration files.

## 2. Inventory Libraries and the Request Path

Before reading changelogs, identify *which component actually executes HTTP requests*:

```mermaid
flowchart LR
    A["Business Service / Adapter"] --> B["Partner SDK (if any)"]
    A -. "Can call directly" .-> C["RestClient / WebClient / JDK HttpClient"]
    B --> C
    C --> D["HTTP transport<br/>TLS, pool, proxy, timeout"]
    D --> E["Gateway or external API"]
```

For example, a project calls `RestClient`, yet the underlying request engine may be the JDK HTTP API or Apache HttpClient depending on configuration and classpath libraries. `WebClient` likewise uses whichever transport its connector selects. An SDK may bundle its own HTTP engine; upgrading the SDK can change that engine version without the application declaring it directly.

Before upgrading, capture a short inventory table:

| What to Collect | Details |
| --- | --- |
| Libraries in use and resolved versions | HTTP/REST client, SDK, HTTP transport, JSON codec, reactive runtime, HTTP observability |
| How versions are managed | BOM, dependency management, version catalog, lockfile, direct vs. transitive dependencies |
| Minimum runtime | JDK, Spring Boot/Framework, deployment platform, TLS/proxy environment |
| Request patterns | Synchronous/asynchronous, streaming, upload/download, HTTP/1.1 or HTTP/2 |
| Active policies | Connections/pooling, timeouts, retries, redirects, auth, compression, DNS, proxies |
| Contracts that must hold | Accepted status codes, body structures, exceptions, latency budgets, request send counts |

You can use the following commands **within the corresponding project** to inspect dependencies; these are illustrative commands and do not assume a particular build tool is used:

```bash
# Maven: resolved dependency tree
mvn dependency:tree

# Maven: POM after inheritance and dependency management
mvn help:effective-pom

# Gradle: runtime graph and resolution reason for a version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency reactor-netty --configuration runtimeClasspath
```

In Gradle, configuration names can vary by plugin or module; choose the classpath actually packaged into the application. In multi-module builds, inspect the runnable module. Declaring `A:1.2` does not prove runtime uses `A:1.2` if a BOM, resolution strategy, or another dependency overrides it.

**Minimum output:** one dependency-tree snapshot of the current version and one of the target version. Compare transitive components as well—especially the HTTP engine, JSON codec, TLS/security, Micrometer/OpenTelemetry, and reactive libraries.

## 3. Read Change Documentation in Priority Order

The most reliable source is the project's or vendor's official documentation for the **exact current and target versions**. When upgrading across multiple releases, read every necessary intermediate milestone.

1. **Release notes and migration/upgrade guides:** look for breaking changes, changed defaults, removed APIs, JDK/framework requirements, and replacements.
2. **Official API docs / Javadoc:** compare methods, overloads, exceptions, generic types, nullability, and deprecation status.
3. **Dependency/BOM compatibility matrix:** verify which Spring, Reactor Netty, Jackson, JDK, and build plugin versions are jointly supported.
4. **Vendor security advisories and issue trackers:** check fixes and regressions related to TLS, proxies, HTTP parsing, redirects, and headers.
5. **Source diffs and binary API checks (if needed):** use `japicmp`, `Revapi`, or equivalent tools to diff Java APIs; always cross-reference real changes against the application's call paths.

Not every `@Deprecated` API disappears in the next release; deprecation notices are planning signals, whereas removal timelines live in release documentation. Conversely, even if a method still exists, parameter semantics or defaults may have changed. Searching changelogs solely for the keyword "breaking" easily misses **behavioral changes not labeled as breaking**.

### Review Sheet for Each Change

| Item | Question to Answer |
| --- | --- |
| Where is the change documented? | Which release note, Javadoc, PR, or migration doc, and which version? |
| Does the app use this call path? | Which file or adapter calls the API, and are transitive dependencies involved? |
| What is the impact? | Source, binary, wire request format, error mapping, performance, or security? |
| What action is needed? | Code change, config change, expanded tests, updated operational docs? |
| How will compatibility be proven? | Compilation, regression tests, packet/request assertions, metrics, production-like staging test? |

This sheet prevents two extremes: rewriting working code unnecessarily for new API names, or overlooking critical behavior shifts just because the build stays green.

## 4. HTTP Client API and Feature Changes to Cross-Check

### 4.1. Source Code APIs and Actual Call Paths

For JDK `HttpClient`, verify how `HttpClient.Builder`, `HttpRequest.Builder`, `BodyPublisher`/`BodyHandler`, `send`/`sendAsync`, `HttpResponse` handling, timeouts, proxies, redirects, and version negotiation behave. If upgrading the JDK at the same time, read the target JDK documentation rather than assuming all protocol behavior remains unchanged.

For Spring `RestClient`, review the builder, URI templates, request headers/bodies, `retrieve()`, `onStatus(...)`, DTO conversion, interceptors, and `ClientHttpRequestFactory`. For `WebClient`, review `WebClient.Builder`, `retrieve()`/`exchangeToMono(...)`, `bodyToMono(...)`, codecs, filters, reactive cancellation, timeouts, and connectors. Synchronous and reactive APIs differ in return types and when errors are emitted; do not convert mechanically between them.

For SDKs, also inspect business operation names, request/response models, pagination styles, callbacks, client instantiation methods, credential injection, and **the SDK's own exception model**. SDK errors may not surface as raw HTTP status codes.

The example below shows a **hypothetical** SDK change, not a real vendor API:

```java
// Old version (illustrative):
PaymentResponse result = sdk.createPayment(request);

// New version (illustrative):
PaymentResponse result = sdk.payments().create(request, options);
```

Questions to resolve: does `options` have required fields? Does the new method use a different connection pool? Did exceptions, timeout units, idempotency keys, or retry mechanics change? Compiling cleanly after renaming the method only solves source compatibility.

### 4.2. "On-the-Wire" HTTP Behavior

Two versions calling `GET /orders/123` can still send different requests over the wire:

| HTTP Component | What to Compare Before / After |
| --- | --- |
| **URI and query** | Encoding of spaces, `+`, Unicode, `/`, repeated query parameters, and URI templates |
| **Method and body** | Empty body vs. absent body, `Content-Length`/chunked encoding, automatic body-sending rules |
| **Headers** | `Accept`, `Content-Type`, `Authorization`, `User-Agent`, compression, trace-context propagation |
| **Redirects** | Whether `3xx` is followed automatically, max hops, whether sensitive headers are stripped on origin change |
| **HTTP version** | HTTP/1.1 vs. HTTP/2 negotiation, multiplexing, connection reuse, and fallback |
| **Serialization** | JSON field names, dates/times, nulls, enums, decimals, byte encoding, response size limits |
| **Status and error body** | Handling of `204`, `304`, `4xx`, `5xx`, empty or malformed bodies, charsets |

For instance, a query encoding bug can be subtle: a lookup code containing `A+B/C` must be encoded properly for its **query parameter** position. If a library or URI assembly method changes, the server may receive a different value. Never construct URIs via arbitrary string concatenation; use the library's URI-encoding APIs and **assert the actual emitted URI** in tests.

### 4.3. Timeouts, Retries, and Connection Management

This category causes frequent incidents when a library update pulls in a different HTTP engine:

- **Connect timeout** bounds connection setup; **request/response timeout** and **business deadline** cover different scopes depending on the library. Confirm units (`ms`/`s`) and what happens when expiration occurs.
- **Read/response timeout** does not necessarily share identical semantics between buffered responses and streaming; test slow responses and mid-stream drops.
- **Connection pools** may change default connection counts, pending wait limits, idle times, keep-alive, eviction, and shutdown behavior. Confirm the client is still reused over the service's lifecycle.
- **Retries** may exist inside the SDK, HTTP engine, gateway, or application wrapper. Count **total HTTP requests actually sent**, not just Java method invocations. Avoid stacked multi-layer retries.
- **Idempotency** governs whether a retry is acceptable. `GET` is normally suitable for retrying transient errors; order/payment `POST`s must follow the provider's idempotency contract. Never infer "timeout means the server never processed it."
- **TLS, proxies, DNS, and redirects** can alter endpoint selection or certificate validation. Use tests in a realistic network topology to catch behavioral shifts.

Keeping the exact same timeout numbers when changing libraries can still alter runtime behavior if setting meanings differ. Build a mapping table from **old setting → new setting → measured effect**.

### 4.4. Error Handling, Observability, and Security

Separate at least two error groups:

1. **HTTP response received:** `400`, `401`, `404`, `409`, `429`, `500`, `503`; the client has status, headers, and possibly a body. Check which exceptions `retrieve()` or the SDK throws by default.
2. **No valid HTTP response:** DNS failures, connection refused, TLS handshake failures, timeouts, and connection resets while downloading the body. These typically emit I/O or reactive errors with no HTTP status to read.

A new version can reassign some failures to different exception classes. If code catches a specific class, a class change can cause wrong retries, return `500` instead of `503`, or drop metrics. Test **error-handling semantics at the adapter layer**, and confine library-specific exception dependencies strictly to the integration boundary.

Check further:

- **Authentication:** Bearer tokens, API keys, request signing, token refresh, mTLS; especially around `401`/`403`, redirects, and proxies.
- **Telemetry:** metric names/labels, trace propagation, correlation IDs, request/response logs, and retry counts. Instrumentation changes can break dashboards and alerts.
- **Data safety:** prevent leaking `Authorization`, cookies, sensitive query parameters, or user bodies into logs when debug or wiretap logging is enabled.
- **Known security flaws:** inspect advisories and fixes in the target version, and confirm TLS settings, truststores, and server certificates remain valid.

## 5. Controlled Version-Upgrade Workflow

```mermaid
flowchart TD
    A["Establish current baseline<br/>dependencies + tests + metrics"] --> B["Select target version<br/>release notes + compatibility"]
    B --> C["Classify API/default/dependency shifts<br/>and build impact table"]
    C --> D["Upgrade on a separate branch<br/>update code and configuration"]
    D --> E{"Do build and contract tests<br/>pass?"}
    E -- "No" --> F["Identify root cause<br/>fix or revise target version"]
    F --> C
    E -- "Yes" --> G["Test abnormal network conditions<br/>and observe test environment"]
    G --> H{"Are acceptance criteria<br/>met?"}
    H -- "No" --> F
    H -- "Yes" --> I["Monitored canary/rollout<br/>with rollback plan"]
```

### Step 1 — Establish a Baseline

Record resolved versions, JDK/framework versions, active runtime configurations, HTTP contract behavior, and test status. Gather error rates, latency percentiles (e.g., p95/p99), active/waiting connection counts, retry counts, and timeouts if telemetry is already available.

A useful baseline includes not just passing tests but also **critical request paths**: calling payment APIs, polling statuses, uploading files, receiving large responses, or handling streaming.

### Step 2 — Scope the Changes

Pick a concrete version based on vendor compatibility and support policies. Build a comparison table from release notes and dependency graphs. Assign risk to each change by **actual usage in the application**: an unused API has low impact, whereas a changed default timeout affecting all requests warrants high priority.

### Step 3 — Upgrade on a Branch, Compile, and Verify Linkage

Update versions through existing dependency management rather than overriding a BOM with scattered incompatible library pins. Replace changed APIs per migration guides. Run compilation, tests, packaging, and application startup on the target runtime to catch linkage errors.

```bash
# Maven: example pipeline after updating pom.xml
mvn clean verify

# Gradle: example pipeline after updating dependencies
./gradlew clean build
```

These are **example commands to run in a project's verification workflow**, not a claim that a specific project uses Maven and Gradle simultaneously. A passing build proves most source and linkage compatibility across executed paths; it does not prove HTTP runtime behavior remained unchanged.

### Step 4 — Re-Run the HTTP Contract Test Suite

Test against a stub server with exact control over status codes, headers, bodies, latency, and connection errors. A contract test should assert both the **actual sent request** and the **adapter's returned outcome**, not merely verify that a service method was called.

| Test Group | Scenarios to Keep Stable |
| --- | --- |
| **Standard requests** | `GET`/`POST`, URIs with special parameters, headers, JSON, charsets, empty bodies |
| **Standard responses** | `200`, `201`, `204`; valid JSON, missing fields, large bodies, streams |
| **Client errors** | `400`, `401`, `403`, `404`, `409`; no retries on non-transient errors |
| **Overload / transient errors** | `429` with `Retry-After`, `500`, `502`, `503`, `504`; backoff and budget |
| **Network faults** | DNS errors, connection refused, TLS errors, slow connect, slow response, mid-body reset |
| **Resource control** | High concurrency, connection reuse, pool saturation, cancelling reactive requests |
| **Security / observability** | No tokens leaked in logs, trace/correlation IDs propagated, accurate metrics and exception mapping |

To keep tests independent of external networks, prefer an HTTP stub running on loopback. The JUnit 5 example below verifies **a specific property of JDK `HttpClient`**: an HTTP `503` response is still an observable response, and a single call does not emit extra HTTP requests on its own. Re-run such tests when changing the JDK or HTTP-layer settings.

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class HttpClientContractTest {
    @Test
    void observes503WithoutImplicitApplicationRetry() throws Exception {
        AtomicInteger requestCount = new AtomicInteger();
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/status", exchange -> {
            requestCount.incrementAndGet();
            byte[] body = "{\"error\":\"unavailable\"}"
                .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                .set("Content-Type", "application/json");
            exchange.sendResponseHeaders(503, body.length);
            try (var stream = exchange.getResponseBody()) {
                stream.write(body);
            }
        });

        server.start();
        try {
            URI endpoint = URI.create(
                "http://127.0.0.1:" + server.getAddress().getPort()
                    + "/status");
            HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
            HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            assertEquals(503, response.statusCode());
            assertEquals(1, requestCount.get());
        } finally {
            server.stop(0);
        }
    }
}
```

In a real project, JUnit 5 and the JDK `jdk.httpserver` module (if module declarations are enforced by your build/runtime) are required. This test illustrates a **plain `HttpClient` baseline**; if the application adds retries in an SDK or adapter, place the stub behind that entire stack to count actual emitted requests. For Spring `RestClient`/`WebClient`, write equivalent tests targeting the **real client/adapter** rather than testing a standalone client in isolation.

### Step 5 — Test Timeouts, Retries, and Non-Duplication

Suppose the system creates payments via `POST /payments` and a request times out after the server processed it. If the new library automatically retries upon a lost response while the application also retries, duplicate payments can occur. Tests should reproduce a server receiving the request, recording the transaction, and intentionally dropping the connection before sending a response.

Correctness criteria depend on the partner contract:

- If the API supports an **idempotency key**, the same payment intent must send the same key across every attempt; verify the server returns a consistent outcome and creates no duplicate record.
- If the API lacks idempotency support, the adapter may need to return an **unknown outcome** state and call a lookup/reconciliation API instead of retrying `POST` automatically.
- Measure request counts arriving at the stub/gateway, application call counts, total elapsed time, backoff intervals, and expiration behavior; enforce finite limits.

**Each retry layer multiplies the attempts of the layer above.** If an SDK makes up to three HTTP requests per SDK call and the application retries the SDK call up to three times, total requests can reach **nine**. Never say "three retries" without clarifying whether that includes the initial attempt or only extra attempts.

### Step 6 — Integration Testing in a Production-Like Environment

Stubs are great for contract checks, yet they do not fully simulate gateways, mTLS, internal CAs, DNS, proxies, HTTP/2, or load balancers. Run an integration pass against an authorized partner sandbox or staging environment. Track latency, error rates, retries, `429`s, pools, and heap/threads; compare against the baseline under equivalent load.

At rollout, use canary or progressive traffic shifting if supported. Keep the previous build artifact ready along with concrete rollback triggers and a data remediation plan if formats or side effects changed. Monitor **business errors** (such as duplicate payments), not only HTTP `5xx`.

## 6. Decision Example: Upgrading a Shipping Partner SDK

**Hypothetical scenario:** `ShippingService` calls `PartnerSdk 2.x` via an adapter. The vendor announces `PartnerSdk 3.x` with a new tracking lookup API and an upgraded bundled HTTP engine. There is no proof yet whether timeouts or retries actually changed: that is what must be checked.

| Finding After Investigation | Action Before Acceptance |
| --- | --- |
| Old client constructor deprecated/removed | Check migration guide, switch to new builder/factory, recompile |
| SDK bundles a newer HTTP engine version | Diff dependency tree; test proxy, TLS, pool, and timeout settings |
| Return type of `getTracking` changed | Update adapter; verify mapping for "no data yet" and `404` |
| Docs state retry policy is configurable | Check old vs. new defaults; designate a single layer to own retries |
| Token attachment or telemetry changed | Test `401`/token refresh, trace propagation, and redaction |
| Build is green, yet `429` test emits too many requests | Block upgrade, adjust retry budget, and re-verify against stub |

Example technical decision record:

```text
Scope: PartnerSdk 2.x -> 3.x (hypothetical example)
Owner: ShippingPartnerAdapter
Inputs:
  - 3.x release notes / migration guide
  - Before and after dependency trees
  - Inventory of actually called endpoints
Acceptance criteria:
  - Compile, test, package, and startup succeed
  - URI, auth, and response/error mapping match contract
  - Retries/timeouts stay within business budget
  - Error rate and latency stay within agreed thresholds
  - No duplicate transactions or credential leaks
Fallback: revert to previous build artifact and corresponding config
Decision: Not approved until all evidence is gathered
```

The `2.x` and `3.x` values in this example **do not represent real versions** of any specific SDK. In real work, populate the record with verified data from release notes and measurements.

## 7. Common Pitfalls

| Mistake | Why It Is Risky | How to Avoid It |
| --- | --- | --- |
| Running only the compiler and declaring compatibility | Defaults, error mapping, and network failure behavior can change | Run contract and fault-injection tests |
| Reading only the main library's changelog | Changes may reside in a transitive HTTP engine or codec | Diff the full dependency tree and BOM |
| Assuming patch/minor updates are always harmless | Bug fixes can alter behavior or default settings | Read release notes for every intermediate version |
| Raising global timeouts to make failing tests green | Masks network slowness, extends wait times, and exhausts resources | Separate connect/request/deadline timeouts; measure root cause |
| Adding retries at multiple layers | Multiplies requests and risks duplicating side effects | Enforce one cohesive retry policy end-to-end |
| Asserting response bodies without asserting requests | Wrong URIs, headers, or auth might still receive `200` from stubs | Assert method, path, query, headers, and payload |
| Rolling back only a single direct dependency | BOM, lockfiles, and transitive dependencies may remain shifted | Roll back the entire tested build artifact and config |

## 8. Pre-Approval Upgrade Checklist

### Compatibility and Scope

- [ ] Documented current/target versions and JDK/framework runtime.
- [ ] Compared actual resolved dependency trees and key transitive libraries.
- [ ] Read relevant migration guides, release notes, API docs, and advisories.
- [ ] Inventoried APIs used by the application, deprecated/removed APIs, and changed defaults.
- [ ] Verified support conditions across the framework, transport, and JSON/telemetry libraries.

### Request/Response Behavior

- [ ] Verified URI encoding, queries, headers, bodies, serialization, and status handling.
- [ ] Verified auth, proxies, redirects, TLS, and protection of sensitive data.
- [ ] Compared timeouts, retries, idempotency, and connection pooling under **actually effective** configuration.
- [ ] Tested `2xx`, `4xx`, `5xx` responses along with DNS/TLS/timeout/reset errors.
- [ ] Verified exception mapping and collection of metrics/logs/traces.

### Rollout

- [ ] Build, contract tests, integration tests, and performance checks meet defined criteria.
- [ ] Gathered evidence of actual HTTP request counts sent during retry scenarios.
- [ ] Prepared canary/rollout plan and artifact-plus-config rollback plan.
- [ ] Assigned clear ownership for upgrade approval, monitoring, and incident response.

## 9. Self-Check Questions

1. **Why is a passing `mvn clean verify` or `gradlew build` not enough to accept an HTTP client upgrade?** Because request construction, runtime defaults, network error types, timeouts, and retries can change even when code compiles and ordinary tests pass.
2. **Why compare the dependency tree when upgrading only an SDK?** Because an SDK can pull in a different HTTP engine, codec, or telemetry library, altering behavior indirectly.
3. **If a method still exists in the new API, is behavior guaranteed to be compatible?** No; defaults, exception types, encoding rules, or retry policies can still differ.
4. **If a client times out after a `POST`, may it retry unconditionally?** No; the server may have already processed the request. An idempotency contract or lookup/reconciliation mechanism is needed.
5. **When both an SDK and a gateway retry, which metrics should be tested?** Total requests reaching downstream, total elapsed duration, backoff timing, side effects, and actual failure metrics.

**Remember:** Upgrading an HTTP client version is a change to the **communication contract and operational behavior**, not just a dependency edit. A reliable upgrade decision always rests on three kinds of evidence: **official change documentation**, **actual dependency/configuration comparison**, and **request–response testing under both normal and abnormal network conditions**.
