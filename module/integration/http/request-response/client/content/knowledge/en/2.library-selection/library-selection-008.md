# Dependency, Configuration, Testing, and Maintenance Costs of Each Option

> **Chapter: Library Selection**  
> **Scope:** HTTP clients for service-integration applications in the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module.

## 1. Why Is Selecting an HTTP Client a Lifecycle Cost Decision?

When writing a single HTTP call, differences between libraries may amount to just a few lines of code. However, in a system operated for years, total cost also comes from **dependencies**, configuration governance, testability, version-upgrade effort, network error observability, and future migration cost.

The goal of this module is designing a reliable HTTP client—spanning URIs, methods, headers, responses, and authentication through timeouts, retries, connection pools, observability, and testing abnormal network conditions. Therefore, choosing a library solely on "which API takes fewer lines" misses most of the real work.

A practical perspective:

```text
Total Cost of Ownership of an HTTP client choice
  = Onboarding and integration cost
  + Configuration and standardization cost
  + Writing, running, and maintaining tests cost
  + Operations and incident-troubleshooting cost
  + Security patching and version-upgrade cost
  + Future replacement or migration cost
```

You do not need to force every factor into monetary terms upfront. Instead, evaluate **incremental work**, **risk**, and **who owns maintenance** at each stage. A sensible choice for a plain Java tool may be suboptimal for Spring MVC; a good choice for reactive pipelines may not pay off for an hourly batch job.

**After this lesson, you will be able to:**

- Classify direct dependencies, transitive dependencies, and version-compatibility costs of each HTTP client.
- List the network and security settings you truly own when using JDK `HttpClient`, Spring `RestClient`, and Spring `WebClient`.
- Design a layered testing strategy, from unit tests to controlled network-fault tests.
- Plan maintenance, upgrades, and transport swaps without rippling changes through business logic.
- Choose a library for a **system context** using a decision matrix with verifiable criteria.

## 2. Options Commonly Seen in Java Projects

Within this lesson's scope, the three primary choices are **JDK HttpClient**, **Spring RestClient**, and **Spring WebClient**. Apache HttpComponents Client or OkHttp are referenced as specialized/transport options when specific requirements exist. This is not an absolute ranking.

| Option | API Style | Initial Dependency Needs | Commonly Suitable Contexts | Notable Costs |
| --- | --- | --- | --- | --- |
| **JDK `java.net.http.HttpClient`** | Standard Java; synchronous `send` or asynchronous `sendAsync` | Built into JDK 11+; no extra HTTP library required | Plain Java, SDKs, CLIs, small services, dependency-minimal systems | Must design adapters, JSON mapping, status mapping, metrics, retries, and conventions without framework defaults |
| **Spring `RestClient`** | Synchronous fluent API, part of Spring Framework 6.1+ | Requires `spring-web` and related dependencies; often already present in Spring apps | Spring MVC, imperative apps, synchronous integrations wanting Spring conventions | Tied to Spring and request factory/transport; must control error mapping, timeouts, and integration config |
| **Spring `WebClient`** | Reactive API built on Reactor (`Mono`/`Flux`) | Requires `spring-webflux`, Reactor, and an appropriate HTTP connector/transport | Reactive flows, high-concurrency I/O, streaming, explicit subscription/cancellation control | Async testing, context propagation, scheduler/backpressure management, and more complex connector/pool tuning |
| **Apache HttpClient / OkHttp** | Specialized HTTP APIs; sometimes used as transports beneath Spring | Add dependencies and corresponding modules | Specialized pool/proxy/TLS/HTTP behavior needs or existing organizational standards | Version and transport config management, framework integration, major-version compatibility |

**Important distinction:** `RestClient` and `WebClient` are framework-layer APIs. Connection behavior, pooling, proxies, and some timeouts depend on the **underlying HTTP transport**. Two apps both using `RestClient` can behave differently on the wire if one uses the JDK request factory while the other uses Apache HttpComponents.

### Initial Selection Tree

```mermaid
flowchart TD
    A["Application needs to make HTTP calls"] --> B{"Already depends on Spring?"}
    B -- "No" --> C{"Needs reactive / streaming model?"}
    C -- "No" --> D["Prefer JDK HttpClient<br/>with a business adapter"]
    C -- "Yes" --> E["Evaluate WebClient or<br/>architecture-fit async HTTP"]
    B -- "Yes" --> F{"Is the processing flow reactive?"}
    F -- "Yes" --> G["Evaluate WebClient<br/>with explicit connector"]
    F -- "No" --> H["Evaluate RestClient<br/>with explicit request factory"]
    D --> I["Verify real requirements:<br/>TLS, proxy, pooling, tests, operations"]
    E --> I
    G --> I
    H --> I
```

This diagram is only a starting point. The final decision must pass through functional requirements, deployment environment constraints, and team maintainability.

## 3. Dependency Costs: More Than the Number of Lines in a Build File

### 3.1. Direct and Transitive Dependencies

Suppose a plain Java project uses JDK `HttpClient` to call a JSON API. The **HTTP transport** needs no library outside the JDK, yet the application may still need Jackson/Gson or another JSON processor. If retries, tracing, or circuit breakers are needed, those pieces must also be designed or drawn from existing libraries.

With Spring:

- If the app **already uses Spring Web**, adopting `RestClient` can add virtually zero top-level dependencies. The cost shifts mostly to **configuration and conventions**.
- If a plain Java app needs to call a single API, pulling in Spring just for an HTTP client drags in Spring Core, Web, and unrelated libraries.
- With `WebClient`, the API resides in `spring-webflux` and relies on Reactor types. A common connector choice is Reactor Netty; when adding starters or transports, inspect **actual transitive dependencies** rather than assuming every setup shares the same JAR footprint.
- With Apache HttpClient or OkHttp, check dependency coordinates, Java compatibility, and how they pair with Spring request factories/connectors. Differences across major versions can affect integration APIs.

Illustrative dependency declarations in Gradle Kotlin DSL (**pick only the option you use; do not copy all of them into one project**):

```kotlin
dependencies {
    // JDK HttpClient option:
    // No HTTP dependency needed beyond JDK 11+.

    // RestClient option:
    // implementation("org.springframework:spring-web")

    // WebClient option:
    // implementation("org.springframework:spring-webflux")
    // Add an appropriate HTTP connector if not already provided:
    // implementation("io.projectreactor.netty:reactor-netty-http")
}
```

In Spring Boot projects, starters and BOMs normally manage compatible versions. In non-Boot Spring projects, declare versions explicitly or apply compatible version alignment. Never pick arbitrary versions of Spring, Reactor, and Netty and mix them by hand.

### 3.2. Which Dependencies Create Ongoing Costs?

| Question | Why Ask It? | How to Gather Evidence |
| --- | --- | --- |
| How many direct and transitive dependencies are added? | Expands update surface, download time, artifact size, and tracked components | Inspect the dependency graph under runtime/test configurations of the **actual build** |
| Are BOMs / version alignment in use? | Conflicts or mis-overridden Spring, Reactor, Netty, and TLS/HTTP versions can occur | Check actual dependency resolution, lockfiles, and conflict reports |
| Does the library support current JDK and framework versions? | May require upgrading the JDK/framework before adopting a new API | Cross-check support matrices of chosen versions |
| Are security vulnerabilities patched and maintained? | Production systems need ongoing patching throughout their lifecycle | Run SCA/SBOM scans; track advisories, release cadences, and support policies |
| Are there org constraints on licenses, FIPS, proxies, or TLS? | A technically sound library may be non-compliant in the target deployment environment | Verify licenses and internal security/operations policies |
| Has the org standardized a transport or JSON mapper? | Reusing standard tooling and configs can be cheaper than introducing another stack | Review project technical standards and operational precedent |

**JDK does not mean "zero security cost":** `HttpClient` ships inside the JDK, so patch schedules and support tie to your JDK version and vendor distribution. Avoiding an extra HTTP JAR trims one dependency group, yet **does not exempt you from JDK upgrade testing**.

### 3.3. Framework and Transport Lock-In Risk

If business layers call `RestClient`, `Mono`, `ClientResponse`, or Apache HttpClient APIs directly across the codebase, switching choices later becomes expensive. For tiny projects, direct calls can be pragmatic; as an integration module grows across endpoints, consider isolating a boundary:

```mermaid
flowchart LR
    U["Use case / domain service"] --> I["OrderApi<br/>business-facing interface"]
    I --> A["OrderHttpAdapter"]
    A --> T["JDK HttpClient / RestClient / WebClient"]
    T --> X["Orders API"]
```

The `OrderApi` interface can return `Order` or `OrderResult` instead of HTTP details. Inside the adapter, handle URIs, DTOs, auth, timeouts, and status mapping. This pays off when there are many callers, implementations might swap, or business logic should be tested independently. Avoid over-abstracting a tiny app with a single call site.

## 4. Configuration Costs: Decisions That Never Disappear When Switching Libraries

A fluent API makes writing requests cleaner, yet **URI encoding, auth, timeouts, TLS, proxies, redirects, pooling, and error handling** still need an owner.

| Configuration Scope | JDK HttpClient | Spring RestClient | Spring WebClient |
| --- | --- | --- | --- |
| URI, base URL, and query | Typically `URI` / custom URI builder; avoid manual string concatenation | Has base URL, URI templates, and Spring URI building tools | Has base URL, URI templates, and Spring URI building tools |
| Method, headers, body | `HttpRequest.Builder`, body publishers/handlers | Fluent API and Spring message converters | Fluent API, codecs, and Reactor types |
| Connect timeout | Configured on `HttpClient.Builder` | Depends on selected request factory/transport | Depends on selected connector/transport |
| Request/response timeout | `HttpRequest.Builder.timeout` plus caller cancellation/limits | Depends on factory/transport; check timeout definitions | Configurable on transport and `timeout` operator; distinguish the two |
| Proxy, TLS, redirects | JDK client settings, SSL context, proxy selector, redirect policy | Depends on request factory and transport; framework may apply defaults | Depends on connector/transport and reactive configuration |
| Pooling and connection reuse | JDK manages reuse internally; avoid creating a client per request | Underlying transport determines limits and reuse | Underlying connector determines pool, idle TTL, and limits |
| Retry, backoff, idempotency | Design manually or add a compatible resilience library | Configured in service layer, interceptor, or retry library | Has reactive operators, but still requires HTTP semantics, backoff, and deadlines |
| Mapping 4xx/5xx | `send` returns `HttpResponse`; inspect `statusCode()` manually | `retrieve()` fails by default on many 4xx/5xx; customize status handling | `retrieve()` turns 4xx/5xx into reactive errors; use `exchangeToMono()` for detailed control |
| Tracing, metrics, logs | Manual integration or instrumentation wrapper | Integrates cleanly with Spring observability depending on config | Integrates cleanly with Spring/Reactor observability; watch context propagation |

An often-overlooked point: **identical "timeout" names can mean different things across transports**. Connect timeout bounds establishing a connection; read/response timeout may bound gaps between reads, waiting for headers, or something else depending on the library. A workflow's total deadline can include DNS, connect, TLS, multiple HTTP requests, backoff, and business processing. Therefore:

1. Document **which timeout**, starting from what event, and bounding which phase.
2. Enforce an **overall deadline** at the application layer when needed.
3. Test with slow servers, servers hanging before headers, and servers trickling body bytes.
4. Check whether downstream work continues after the caller cancels.

Never assume switching from JDK `HttpClient` to `WebClient` preserves existing timeout behavior automatically.

### 4.1. Java Example: JDK HttpClient

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class JdkOrderClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String findOrder(long id, String token)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                    "https://orders.example.com/v1/orders/" + id))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

        HttpResponse<String> response =
                http.send(request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 200) {
            return response.body();
        }
        if (response.statusCode() == 404) {
            return null; // Brief example; use an explicit result type in production.
        }
        throw new IOException(
                "Orders API returned HTTP " + response.statusCode());
    }
}
```

**Adoption cost:** minimal HTTP dependencies and a stable Java API inside the JDK, yet the team must standardize status mapping, JSON parsing, safe token injection, logging/tracing, and retry policies. This snippet uses `long id`, avoiding encoding issues; for paths/queries derived from user input, use a URI builder and proper encoding.

With synchronous `send`, the caller blocks until a result or exception arrives. `sendAsync` avoids directly blocking the calling thread, though it returns `CompletableFuture` and does not turn the whole system into a reactive pipeline.

### 4.2. Java Example: Spring RestClient

The example below explicitly picks the **JDK request factory**, making it obvious which transport runs underneath. Specific Spring and transport versions must be kept compatible in the project.

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public final class RestOrderClient {
    private final RestClient rest;

    public RestOrderClient() {
        HttpClient jdk = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        rest = RestClient.builder()
                .baseUrl("https://orders.example.com")
                .requestFactory(new JdkClientHttpRequestFactory(jdk))
                .build();
    }

    public String findOrder(long id, String token) {
        return rest.get()
                .uri("/v1/orders/{id}", id)
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .body(String.class);
    }
}
```

**Adoption cost:** clean URI authoring and response reading, plus reuse of Spring converters, configuration, testing, and observability. However, this snippet **does not yet set a dedicated response read timeout or business deadline**, and `retrieve()` has different HTTP error policies from JDK `send`; add these before production. When switching to an Apache HttpComponents request factory, re-verify pooling, proxies, TLS, and timeout definitions.

In Spring apps, create and reuse `RestClient` via shared configuration or appropriate beans rather than instantiating it per request. Spring Boot offers built-in configuration hooks depending on version, though you must verify the final effective configuration.

### 4.3. Java Example: Spring WebClient

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveOrderClient {
    private final WebClient webClient = WebClient.builder()
            .baseUrl("https://orders.example.com")
            .build();

    public Mono<String> findOrder(long id, String token) {
        return webClient.get()
                .uri("/v1/orders/{id}", id)
                .header("Authorization", "Bearer " + token)
                .retrieve()
                .bodyToMono(String.class)
                .timeout(Duration.ofSeconds(5));
    }
}
```

**Adoption cost:** the call returns `Mono<String>`; only upon subscription does the pipeline execute. The `timeout` operator bounds publisher completion within its enclosed scope; it does not replace connect timeouts, pooling, proxies, or transport settings. If business flows must convert from imperative to reactive, factor in the effort of async flow design, context propagation, and cancellation handling. Never call `block()` on a non-blocking path just to turn `Mono` into a synchronous value.

**These three snippets are not behaviorally equivalent.** They illustrate API and configuration costs, not production-ready implementations. The `RestClient` and `WebClient` snippets use `retrieve()`, which handles 4xx/5xx differently from the JDK snippet; for a fair comparison, align error contracts, timeouts, auth, and return models first.

### 4.4. The Cost of "Scattered Configuration"

Suppose a service calls five APIs and every call site constructs its own HTTP client with arbitrary timeouts. Adding safe retries or changing a proxy may require editing dozens of files. Prefer instead:

- One configuration **per downstream**: base URL, connect timeout, request timeout, deadline, pool, proxy, and credentials.
- One place defining **status mapping**, JSON codecs, sensitive-data masking, and metric tags.
- Explicit retry policies by **method and business operation**, never enabled blindly for every request.
- Client/transport reuse with clean resource shutdown tied to the application lifecycle.
- Ability to override endpoints and timeouts in **test environments** without touching business logic.

Shared conventions lower maintenance, yet never force one singleton with identical timeouts and retries onto downstreams with different SLAs.

## 5. Testing Costs: Clean APIs Do Not Guarantee Easy Network Fault Testing

Testing cost spans request/response mocking, configuration verification, simulating unstable networks, reliable CI repeatability, and failure diagnostics.

### 5.1. Testing Across Different Layers

| Layer | Objective | Suggested Tools / Approaches | Limitations |
| --- | --- | --- | --- |
| **Unit: business logic** | Caller handles success, not found, conflict, and transient errors per contract | Mock/fake the `OrderApi` adapter interface | Does not prove real HTTP requests are formatted properly |
| **Client contract: HTTP messages** | Method, path/query encoding, headers, auth, body, 2xx/4xx/5xx mapping | Local mock HTTP server like WireMock, MockWebServer, or Java `HttpServer` | May not reflect production proxy/TLS/pool behavior |
| **Framework-level tests** | Verify filters, status handlers, converters/codecs | Spring `MockRestServiceServer` for `RestClient`, stub `ExchangeFunction` for `WebClient` | Mock layers can bypass real connections, TLS, and pooling |
| **Integration / network tests** | DNS/connect/TLS/read timeouts, resets, early closes, slow responses, proxy errors | Test server + fault-injection proxy like Toxiproxy, test TLS setup | Higher setup and timing-control cost than unit tests |
| **Performance / resilience tests** | Concurrency, pool limits, memory, file descriptors, tail latency, retry amplification | Load tests in a controlled environment with metrics/traces | Requires dedicated environment and proper measurement criteria |
| **Staging / real upstream contract** | API, auth, schema, and deployment-infrastructure compatibility | Sandbox or staging API with test data | Should not be the sole verification method due to slowness and flakiness |

Tests can pass with mocked `RestClient` or `WebClient` and still fail in production due to TLS handshakes, DNS, proxies, or connection pools. Therefore, at least one test suite must traverse the **real chosen transport**.

### 5.2. Testing Effort Differences Across Libraries

**JDK HttpClient**

- Well-suited to testing against a local HTTP server to inspect real wire requests. Java offers `com.sun.net.httpserver.HttpServer` in `jdk.httpserver` on supporting JDKs, or external mock servers.
- If business code constructs `HttpClient` inside every method, unit tests become hard to isolate; inject adapters or factories as needed.
- Exceptions like `IOException`, `HttpTimeoutException`, and `InterruptedException` must translate cleanly into domain errors instead of being caught indiscriminately and masked with fake values.
- Changing JDK versions can affect TLS, connection reuse, or HTTP/2 handling; keep smoke tests exercising real connections.

**Spring RestClient**

- `MockRestServiceServer` can bind to `RestClient.Builder` to assert requests and responses without opening sockets.
- Convenient for testing Spring beans/configuration, though Spring test contexts run slower than plain Java unit tests; use appropriately scoped test slices.
- Add tests running through the selected request factory; Spring mocks do not validate pool/SSL/transport settings.
- When migrating from `RestTemplate` or JDK to `RestClient`, pay special attention to default error-status handling, converters, and redirects.

**Spring WebClient**

- Stub `ExchangeFunction` to verify request construction, response mapping, and filter logic.
- Use Reactor `StepVerifier` to assert emitted values/errors, completion/cancellation, and retry/backoff behavior in the pipeline. Use virtual time when testing scheduled operators.
- Explicitly test **subscription**, asynchronous error handling, side-effect duplication on retries, and resource cleanup on cancellation.
- Real-transport tests remain necessary for connection pools, proxies, TLS, and read timeouts. Reactive tests alone do not verify these details.

### 5.3. Abnormal Network Scenarios to Automate

| Fault Scenario | Expected Behavior to Verify | Common Mistake |
| --- | --- | --- |
| Unresolvable host | Categorized error; no endless retries | Misclassifying as HTTP `404` or hiding root cause |
| Connection refused | Fail fast per timeout/connection policy | Missing connect timeout; creating new clients repeatedly |
| TLS handshake failure or invalid cert | Never bypass certificate checks as a "quick fix" | Leaving trust-all / disabled hostname verification outside tests |
| Server accepts request but sends no headers | Request/response deadline triggers | Configuring only connect timeout |
| Server sends headers then trickles body slowly | Actual end-to-end completion stays within budget | Bounding only header wait or idle gaps |
| Server closes connection mid-body | Reports incomplete-data failure | Treating partial responses as success |
| Gateway returns `429` with `Retry-After` | Proper backoff respecting limit | Immediate retries increasing load |
| Gateway returns `502`/`503`/`504` | Conditional retries with deadline and cap | Client and gateway retrying together, amplifying load |
| `POST` processed but response lost | No duplicate transactions created | Blind retries without idempotency keys |
| Pool exhausted or idle connection closed | Does not hang forever; recovers per policy | Leaking response bodies/connections or missing limits |
| Cross-host redirect | No token leakage; explicit redirect policy | Forwarding `Authorization` indiscriminately |
| Cancellation or caller interrupted | Cancels work properly and preserves interrupt flag | Swallowing `InterruptedException` or continuing to issue requests |

Fault tests should trigger **deterministically** rather than relying on flaky Internet issues. For instance, a test server stalling 300 ms against a 100 ms deadline proves timeouts, though CI timing jitter exists; leave clear margins, apply overall test timeouts, and log diagnostics.

### 5.4. Testing a Shared Error Contract

Before comparing or swapping clients, establish a **normalized result table**:

| HTTP-Layer Outcome | Domain-Layer Outcome (Example) | Auto-Retry? |
| --- | --- | --- |
| `200` + schema-valid body | `Success<Order>` | No |
| `404` | `OrderNotFound` | No |
| `401` / `403` | `AuthFailure` / `Forbidden` | Do not retry verbatim |
| `409` | `Conflict` | Per business contract, never guessed |
| `429` | `RateLimited(retryAfter)` | Possibly, if budget and policy allow |
| `502` / `503` / `504` | `UpstreamUnavailable` | Conditionally and bounded |
| Timeout or lost response | `OutcomeUnknown` for side-effecting calls | Only when idempotency is guaranteed |
| Schema-invalid JSON body | `InvalidUpstreamResponse` | Generally do not retry indefinitely |

The three libraries have different exceptions and defaults. Standardizing **outcome representation** at the adapter boundary lets you test and swap implementations without callers ever seeing `HttpResponse`, `RestClientResponseException`, or `WebClientResponseException`.

## 6. Maintenance Costs: An HTTP Client Across Multiple Upgrades

### 6.1. Who Owns Updates?

| Item | JDK HttpClient | Spring RestClient | Spring WebClient |
| --- | --- | --- | --- |
| Primary transport upgrades | Follows JDK upgrade cadence and JDK configuration | Follows chosen request factory/transport and Spring | Follows chosen connector/transport, Reactor/Spring |
| CVE tracking | JDK security advisories + supporting libraries | Spring + transport + transitive dependencies | Spring WebFlux + Reactor + connector + transitive dependencies |
| Source API changes | Often minimal if sticking to stable JDK APIs; still test runtime | Subject to Spring major versions and config changes | Subject to Spring/Reactor/connector changes, especially reactive integration |
| TLS / HTTP version bumps | Test new JDK and partner behavior | Test actual stack for the selected factory | Test actual stack for the selected connector |
| Network incident debugging | Relies on self-integrated logs/metrics | Leverages Spring ecosystem, yet still requires transport knowledge | Leverages Spring/Reactor, yet still requires context and event-loop knowledge |

Never declare an option "safer" purely from dependency count. A well-maintained library with regular updates, clear docs, and an explicit owner can carry lower risk than an unverified custom wrapper.

### 6.2. Changes Prone to Regressions

1. **JDK upgrades:** truststores/certificates, accepted TLS ciphers, DNS behavior, HTTP/2, and timeouts can change.
2. **Spring/Boot upgrades:** auto-configuration, default request factories/connectors, exception mapping, or observability wiring may shift.
3. **Transport swaps:** a read-timeout setting from the old client may not map one-to-one to the new transport; pooling and proxies must be re-declared.
4. **Gateway or network changes:** `502/503/504` handling, body limits, header forwarding, keep-alive, and idle timeouts can shift even with unchanged app code.
5. **Upstream contract changes:** body schemas, status codes, rate limits, idempotency, and response times can invalidate client policies.
6. **Runtime environment shifts:** containers, JVM flags, DNS, CA bundles, egress proxies, service meshes, and file-descriptor limits can alter behavior.

To reduce risk, maintain a stable HTTP contract test suite across upgrades, paired with real-connection smoke tests and latency/error/retry/pool dashboards.

### 6.3. Ownership and Observability Commitments

A library may have readable syntax yet prove painful to operate if nobody knows how to tune its pool, timeouts, or failure points. Clarify:

- **Ownership:** who bumps dependencies, remediates CVEs, verifies compatibility, and authors rollback steps?
- **Dependency topology:** app → HTTP API → transport → proxy/gateway → upstream; what timeout and retry values exist at each layer?
- **Observability:** metrics for request counts, latency, errors by status and exception, retry counts, pool utilization/queue wait; downstream tracing; credential-redacted logs.
- **Runbooks:** when `504` spikes or pools saturate, which dashboard/log is checked first, which trace ID is queried, and who contacts the upstream team?
- **Test environments:** test certificates, test proxies, stub servers, and dropped-connection scenarios must be maintained as part of the system.

Low maintenance cost usually stems from **consistency and team fluency**, not whichever library takes the fewest lines of code.

## 7. Migration Costs and Limiting Blast Radius

Suppose a team starts with JDK `HttpClient`, later adopts Spring, and wants to move to `RestClient`. If every controller and service consumes `HttpResponse<String>`, many layers are impacted. With an `OrderApi` and `OrderHttpAdapter`, changes remain largely confined to the adapter and configuration.

Example business-oriented interface:

```java
public interface OrderApi {
    OrderResult fetchById(long orderId);
}

public sealed interface OrderResult
        permits OrderFound, OrderMissing, OrderUpstreamFailure {}

public record OrderFound(String json) implements OrderResult {}
public record OrderMissing() implements OrderResult {}
public record OrderUpstreamFailure(
        String reason, boolean retryable) implements OrderResult {}
```

This illustrative model uses modern Java `record` and `sealed interface` features. In production systems, `OrderFound` should carry a validated `Order` DTO, and `reason` should be a structured error code **free of tokens or sensitive data**.

A safe migration strategy:

1. Define the `OrderApi` contract and the statuses/errors business logic genuinely uses.
2. Build contract tests covering both old and new implementations: URIs, auth, bodies, status codes, timeouts, and retries.
3. Compare both against the same stub responses and fault scenarios, specifically testing `404`, `429`, and post-POST timeouts.
4. Exercise the new implementation under production-like deployment conditions: proxies, TLS, HTTP versions, limits, connection pools, and observability.
5. Roll out per downstream or behind feature flags with a rollback plan; watch error rates, p95/p99 latency, pools, and retries post-switch.

Moving **synchronous → reactive** usually costs much more than swapping transports: callers may need to change method signatures, error flows, transaction boundaries, logging context, and tests. Do not adopt `WebClient` merely to "modernize" a synchronous flow without clear, measurable gains.

## 8. Decision Matrix Grounded in Real Engineering Work

There is no "best library" independent of architecture. List mandatory requirements first, then score the lifecycle costs of remaining candidates.

### 8.1. Criteria to Record on a Decision Sheet

| Criterion Group | Questions to Answer | Desired Evidence |
| --- | --- | --- |
| **Architectural constraints** | Plain Java, Spring MVC, or reactive? Is streaming required? | Actual call chain, threading model, use cases |
| **Dependencies** | Which Spring/transport jars exist? How does adding a library impact builds, CVEs, and licenses? | Resolved dependency graph, BOM, SCA/SBOM |
| **Configuration** | Are there proxies, mTLS, cert rotation, custom DNS, redirects, or bounded pools? | Working PoC configured for the target environment |
| **HTTP behavior** | Encoding, multipart, large payloads, compression, HTTP/2, streaming, redirects? | HTTP message and edge-case tests |
| **Timeouts / resilience** | Can deadlines, request timeouts, retries, and idempotency be controlled? | Slow headers/body, 429, 503, and post-side-effect fault tests |
| **Testing** | Can it be stubbed cleanly in unit tests and exercised over real connections? | CI-executable test suite in a controlled environment |
| **Operations** | Are latency, pool, error, retry, and trace metrics emitted per downstream? | Verifiable dashboards, traces, and alerts |
| **Maintenance** | Can the team understand, patch, troubleshoot, and migrate it? | Designated owner, runbooks, update cadence, fallback plan |

Flag **disqualifying constraints** first: for example, an organization mandating mTLS through a specialized proxy, or a service requiring multi-hour streams. An option that violates a mandatory requirement cannot be rescued by scoring well on "minimal dependencies."

### 8.2. Weighted Scoring Without False Precision

If multiple candidates satisfy all mandatory requirements:

```text
Total score of an option
  = Σ (criterion weight × evidence-backed score for the option)
```

You can use a 1–5 scale where **5 = strong fit / low cost** and **1 = poor fit / high cost**, or another scale agreed upfront by the team. Weights are a **project** decision, not intrinsic library properties. Record evidence for each score, such as "proxy verified in staging," "fault-injection suite passes," or "team operates Reactor in three services." Never claim "WebClient is 30% faster than RestClient" without benchmarking your own workload.

### 8.3. Three Sample Contexts

**Context A — Plain Java Job Calling Simple APIs**

A job runs every 10 minutes, calls two endpoints with small JSON payloads; no Spring and low traffic.

- **Starting choice:** JDK `HttpClient`, adding a JSON mapper if needed.
- **Rationale:** minimal HTTP dependencies beyond the JDK and a simple model; extra framework overhead yields little return.
- **Costs still accounted for:** timeouts, auth, error mapping, mock-server tests, JDK upgrades, and logging/tracing.

**Context B — Spring MVC App with Multiple Downstream APIs**

The app already uses Spring Web and Micrometer; controllers/services are mostly synchronous and need a consistent HTTP client policy.

- **Starting choice:** Spring `RestClient` with centralized configuration and an explicitly selected request factory.
- **Rationale:** matches synchronous call chains and leverages existing configuration, converters, testing, and observability.
- **Costs still accounted for:** Spring version compatibility, transport timeouts, pooling, 4xx/5xx mapping, auth, and contract tests.

**Context C — Reactive API Gateway with High Concurrent I/O**

The service runs Reactor, uses streaming, and needs end-to-end cancellation across pipelines.

- **Starting choice:** Spring `WebClient` with explicitly configured connector and pool.
- **Rationale:** aligns with the active non-blocking model; `Mono`/`Flux` flows across layers.
- **Costs still accounted for:** operator semantics, context management, backpressure, reactive retries, subscription/cancellation testing, and event-loop operations.

These examples are **conditional starting recommendations**, not substitutes for measurement. A Spring MVC app can validly use `WebClient` for an isolated async use case; a non-Spring system can also pick an external HTTP transport if concrete requirements justify it.

## 9. Practice Exercise: Evaluate Before Choosing

You maintain an integration service named `InventorySync`, running on JDK 21 and Spring Boot. It reads inventory from three vendors:

- **Vendor A:** GET JSON, 50 requests/second, returns `429` when over quota.
- **Vendor B:** HTTPS via a corporate forward proxy, occasionally slow to send responses.
- **Vendor C:** POST status update supporting `Idempotency-Key`, occasionally dropping connections after the server processes the request.

The team is weighing: (1) using JDK `HttpClient` directly inside each service, (2) using `RestClient` with one configured client per downstream, and (3) using `WebClient` at every call site.

**Tasks:**

1. List dependencies **already present** in the project and dependencies **actually added** for each option; do not guess from the Spring Boot name alone.
2. Draft per-downstream client configs: base URL, auth, proxy, connect timeout, request/response timeout, deadline, retry policy, and connection count.
3. Write a minimal test suite covering A (`429` + `Retry-After`), B (proxy/TLS + slow responses), and C (POST processed while caller loses response).
4. State who owns updating JDK, Spring, Reactor/Netty, or the HTTP transport, tracking CVEs, and maintaining dashboards.
5. Select one option, provide two evidence-based reasons, and identify the single biggest risk to verify before production.

**Evaluation hint:** If the application is genuinely synchronous Spring MVC across call sites, `RestClient` is typically worth trying first to reuse the ecosystem. Still, proxy config for B, idempotency for C, and `429` tracking for A must be verified through the real transport. Choosing `WebClient` would not by itself fix a broken retry design for C.

## 10. Library Selection Handover Checklist

Before finalizing a library or signing off an HTTP client adapter, confirm:

- [ ] Determined the actual **processing model**: synchronous, `CompletableFuture`, or Reactor.
- [ ] Inspected direct/transitive dependencies, BOMs, Java/framework compatibility, licenses, and security patch cadences.
- [ ] Identified the actual HTTP transport / factory / connector running underneath.
- [ ] Configured URL/URI handling, auth, TLS, proxies, redirects, and body limits per contract.
- [ ] Separated connect timeout, read/response timeout, and overall deadline; tested slow headers and slow bodies.
- [ ] Explicitly defined retries/backoff/jitter/idempotency with no uncontrolled multi-layer retries.
- [ ] Included business unit tests, HTTP contract tests, real-transport tests, and controlled network-fault scenarios.
- [ ] Set up safe logging, tracing/metrics sufficient for root-cause analysis, and pool/connection observability where supported by the transport.
- [ ] Assigned ownership, upgrade policies, regression suites, and a transport-swap plan if needed.
- [ ] Recorded the decision with verifiable criteria and known limitations of the current choice.

**Conclusion:** The costs of JDK `HttpClient`, Spring `RestClient`, and Spring `WebClient` live in different places. The JDK reduces upfront HTTP dependencies; `RestClient` reduces integration work in synchronous Spring apps; `WebClient` fits when the system needs and has mastered the reactive model. The right choice is the one that makes **configuration, testing, operations, and upgrades** easiest to govern in your specific context, with HTTP behavior verified by tests rather than guessed from a library's name.
