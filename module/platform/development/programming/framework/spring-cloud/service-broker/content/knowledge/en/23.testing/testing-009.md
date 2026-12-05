# Simulating Provider APIs, Network Failures, and Timeouts

## Objectives and Context

Spring Cloud Service Broker routinely calls provider APIs to create databases, provision users, configure queues, create buckets, or revoke access permissions. These APIs run outside the broker process and can be slow, drop connections, return transient errors, or complete a side effect while the response never reaches the broker.

If you test only with mocked methods returning success, you will not know whether the broker behaves properly when the provider returns 429/503, closes sockets mid-stream, returns malformed JSON, or times out after creating a resource. A broker must be tested against both normal responses and faults across the wire and at the backend.

This lesson guides you through simulating provider APIs, network faults, and timeouts to test a service broker in a controlled manner. Topics include provider stubs, contract tests, WireMock/MockWebServer, fault injection, multi-layer timeouts, safe retries, idempotency, and Open Service Broker API (OSB API) operation states.

After this lesson, you will be able to:

- Decouple provider adapters from business logic so backends are easily swappable in tests.
- Spin up HTTP stubs that return success, error, or delayed responses.
- Simulate connect timeouts, read timeouts, connection resets, HTTP 429/5xx, and malformed payloads.
- Verify timeouts, retries, backoff, circuit breakers, and bulkheads.
- Distinguish failed requests from unknown backend outcomes.
- Verify asynchronous operations and the `last_operation` endpoint.
- Test that retries neither create duplicate resources nor leak credentials.
- Design stable, repeatable tests suitable for CI.

## 1. Why Simulate Provider APIs?

A service broker has two primary boundaries:

- The OSB API boundary between Cloud Foundry/Kubernetes or another platform and the broker.
- The provider API boundary between the broker and the system actually provisioning resources.

A test that merely mocks `CloudProviderClient.createDatabase()` typically bypasses HTTP client bugs, serialization, TLS, connection pools, timeouts, and response parsing. Conversely, a test that calls a provider stub without passing through the application service cannot prove the broker updates operations or returns valid OSB responses.

Multiple test layers should be combined:

~~~mermaid
flowchart TD
    A[OSB API request] --> B[Application Service]
    B --> C[Provider Adapter]
    C --> D[HTTP Client]
    D --> E[Provider Stub / Fault Proxy]
    E --> F[Mock Backend State]
    B --> G[(Broker Database)]
    G --> H[Operation / last_operation]
    E -->|Faults| X[Timeout / 429 / 503 / Disconnect]
~~~

The provider stub simulates the HTTP contract the broker uses. The fault proxy simulates transport issues. The broker database and operation endpoint reveal how the application handled failure outcomes.

### 1.1. Scenarios That Must Be Tested

| Scenario | What to Verify |
|---|---|
| Provider returns 200/201 | Broker parses response and saves external resource ID |
| Provider returns 400 | Broker classifies configuration/request error and avoids infinite retries |
| Provider returns 401/403 | Broker detects issues with its own broker credentials/permissions |
| Provider returns 404 | Broker handles missing resources appropriately for the context |
| Provider returns 409 | Broker handles conflicts or pre-existing resources |
| Provider returns 429 | Broker respects rate limits and `Retry-After` |
| Provider returns 500/502/503/504 | Broker performs bounded retries if the operation is safe |
| DNS/connect failure | Broker does not hang requests indefinitely |
| Slow response | Timeouts are enforced at the proper layers |
| Connection reset | Broker classifies errors and recovers safely |
| Invalid response JSON | Broker does not mark the operation succeeded |
| Backend completes but response is lost | Broker looks up the outcome before re-creating the resource |

## 2. Decoupling Provider Adapters for Swappable Test Backends

Application services should not depend directly on a specific HTTP client or SDK. Define an interface expressing the business capabilities the broker needs:

~~~java
public interface ProviderDatabaseGateway {

    Mono<ProviderDatabase> create(
            CreateDatabaseCommand command
    );

    Mono<ProviderDatabase> findByExternalId(
            String externalId
    );

    Mono<ProviderDatabase> findByRequestKey(
            String requestKey
    );

    Mono<Void> delete(String externalId);
}
~~~

The production implementation uses `WebClient` or a provider SDK. In tests, swap it for an HTTP stub or a fake implementation holding backend state in memory.

The application service continues orchestrating operations:

~~~java
public Mono<ProvisionResult> provision(
        ProvisionCommand command) {

    String requestKey = command.stableRequestKey();

    return providerGateway.create(
                    command.toProviderCommand(requestKey)
            )
            .map(providerDatabase ->
                    new ProvisionResult(
                            providerDatabase.id(),
                            providerDatabase.endpoint()
                    )
            );
}
~~~

This is a simplified example. In a real broker, request keys must remain stable across retries, operations and resource identities must be persisted durably, and backend outcomes must commit before marking an operation complete.

Decoupling adapters allows testing application services without knowing whether the provider uses HTTP, an SDK, or another protocol. At the same time, HTTP integration tests can verify the adapter independently against a mock server.

## 3. Using WireMock to Simulate Provider APIs

WireMock spins up an HTTP server in tests and lets you declare responses matched by method, path, headers, or request body. Tests can control status codes, response bodies, headers, and latency.

A stub returning a created database:

~~~java
stubFor(post(urlEqualTo("/v1/databases"))
        .willReturn(aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "id": "db-test-100",
                      "host": "db.test.internal",
                      "port": 5432
                    }
                    """)));
~~~

A stub returning a transient error:

~~~java
stubFor(post(urlEqualTo("/v1/databases"))
        .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "code": "PROVIDER_UNAVAILABLE",
                      "message": "Temporary maintenance"
                    }
                    """)));
~~~

A stub returning a rate limit:

~~~java
stubFor(post(urlEqualTo("/v1/databases"))
        .willReturn(aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "2")
                .withBody("""
                    {
                      "code": "RATE_LIMITED"
                    }
                    """)));
~~~

Examples use WireMock's Java API. Exact dependencies, packages, and server startup depend on the WireMock version chosen by the project. You can use WireMock's JUnit extension or start the server on a dynamic port inside tests.

### 3.1. Verifying Requests Sent by the Broker to the Provider

Stubs do more than return responses; they can also verify the broker sent accurate payloads:

~~~java
verify(postRequestedFor(urlEqualTo("/v1/databases"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(matchingJsonPath("$.name", equalTo("orders-db")))
        .withRequestBody(matchingJsonPath("$.storageGb", equalTo("100"))));
~~~

Verify additionally:

- `Authorization` header matches the mechanism required by the provider.
- Idempotency key remains stable across retries.
- Resource names or tenant tags are transmitted accurately.
- The broker does not send disallowed parameters.
- No secrets appear in URLs or query strings unless required by the provider.

Never dump full request headers/bodies to test logs if fixtures contain credentials. Use placeholders and dummy data.

### 3.2. `MockWebServer` as an Alternative

OkHttp `MockWebServer` also provides a mock HTTP server, queued responses, and request recording inspection. It works well when you want to control ordered request/response sequences without declaring many mappings.

Conceptual example:

~~~java
mockWebServer.enqueue(
        new MockResponse()
                .setResponseCode(201)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                    {"id":"db-test-100","host":"db.test.internal"}
                    """)
);

URI providerUri = mockWebServer.url("/").uri();
~~~

The adapter receives the test server's base URL instead of the real provider endpoint. After invoking the adapter, tests can retrieve recorded requests to verify methods, paths, headers, and bodies.

Pick WireMock or `MockWebServer` based on your team's needs. Avoid using both if they provide identical capabilities for the same test category.

## 4. Simulating Error Responses and Malformed Payloads

Providers may return unexpected responses. Tests must verify the adapter handles both HTTP statuses and body contents.

| Fault Fixture | Example | Expectation |
|---|---|---|
| JSON body missing fields | Missing external ID | Do not mark provisioning succeeded |
| Wrong `Content-Type` | Returns `text/plain` instead of JSON | Protocol/decoding error is classified |
| Invalid JSON syntax | Truncated or malformed body | Do not save fake resource references |
| Field wrong type | `port` is an invalid string | Parse/validation failure |
| Oversized body | Response exceeds limit | Bounded and handled safely |
| Missing header | Missing mandatory request ID or version | Adapter handles per contract |
| Unexpected status | `3xx` or `418` | Do not treat automatically as success |

Example testing a malformed response body:

~~~java
stubFor(post(urlEqualTo("/v1/databases"))
        .willReturn(aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("{ invalid-json ")));
~~~

HTTP status 201 alone is not enough to conclude a resource is managed successfully by the broker. If the body cannot be parsed or lacks the required external ID, the broker must preserve an error/unknown state and perform reconciliation when possible.

Never allow a decoder exception to collapse into `null` and then save an operation as `SUCCEEDED`.

## 5. Distinguishing Timeout Types

A provider request can stall at several stages. Setting a single overall timeout is insufficient to diagnose root causes.

| Timeout | Stage | Example Causes |
|---|---|---|
| DNS resolution timeout | Hostname resolution | Slow or unreachable DNS |
| Connection pool acquire timeout | Waiting for a connection | Pool exhausted or too many queued requests |
| Connect timeout | Establishing TCP/TLS connection | Unresponsive provider or broken network route |
| TLS handshake timeout | TLS negotiation | Certificate or endpoint issues |
| Response/read timeout | Waiting for response bytes or idle gap | Slow provider processing or hung socket |
| Overall request timeout | Total pipeline duration | Request exceeds business deadline |

Timeouts should match the operation. A metadata read may need a tight deadline; a resource creation command may take longer at the provider but should be orchestrated as an async operation rather than holding an HTTP request open.

### 5.1. Configuring `WebClient` Timeouts with Reactor Netty

Configuration example:

~~~java
ConnectionProvider connectionProvider =
        ConnectionProvider.builder("provider-pool")
                .maxConnections(32)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();

HttpClient httpClient =
        HttpClient.create(connectionProvider)
                .option(
                        ChannelOption.CONNECT_TIMEOUT_MILLIS,
                        2_000
                )
                .responseTimeout(Duration.ofSeconds(4));

WebClient providerWebClient =
        WebClient.builder()
                .clientConnector(
                        new ReactorClientHttpConnector(httpClient)
                )
                .build();
~~~

Values are illustrative. Size connection limits based on provider quotas and broker capacity. Client timeout settings should be tested against the exact Reactor Netty version in use.

An additional deadline can be applied to the reactive pipeline:

~~~java
return providerWebClient.post()
        .uri("/v1/databases")
        .bodyValue(command)
        .retrieve()
        .bodyToMono(ProviderDatabase.class)
        .timeout(Duration.ofSeconds(6));
~~~

A Reactor timeout caps how long the subscription waits for results. It does not guarantee the server stopped processing or canceled backend side effects. Therefore, configure HTTP client timeouts and design idempotency/reconciliation for mutating operations.

### 5.2. Do Not Use One Timeout for Every Provider

Timeouts should account for:

- Provider SLA and real latency.
- Concurrent request volume.
- Connection pool size and pending acquire limits.
- Operation type (read/create/delete).
- Overall OSB request deadline.
- Retry and backoff policy.
- How long the platform or worker can wait.

If timeouts are too short, the broker generates unnecessary retries. If too long, threads/connections and operations stay pinned, increasing queueing and reducing throughput.

## 6. Simulating Network Faults via Fault Injection

HTTP stubs simulate controlled responses. Fault proxies or network fault injection simulate transport-layer failures where the provider fails to deliver a complete HTTP response.

Faults to test:

- Adding latency between the broker and provider.
- Dropping connections before the request reaches the provider.
- Resetting connections after the request has been sent.
- Sending a partial response and closing the socket.
- Exhausting the connection pool.
- Blocking routes or simulating DNS failures.
- Failing TLS handshakes.
- Introducing packet delay or packet loss in staging environments.

### 6.1. Toxiproxy

Toxiproxy creates a proxy capable of injecting toxics to simulate latency, timeouts, bandwidth caps, or connection drops. In integration tests, the broker points to the proxy; the proxy forwards to the provider stub.

~~~mermaid
flowchart LR
    T[Test / Broker] --> P[Toxiproxy]
    P --> S[Provider Stub]
    P -. latency / timeout / disconnect .-> S
~~~

Example test setup:

1. Start the provider stub.
2. Start Toxiproxy via Testcontainers or the test environment.
3. Create a proxy from the broker test port to the provider stub.
4. Configure `WebClient` to target the proxy address.
5. Enable a latency or timeout toxic.
6. Send a request from the service broker.
7. Verify timeouts, retries, operation state, and side-effect count.
8. Remove the toxic afterward so subsequent cases remain unaffected.

Toxiproxy should be used only in controlled test environments. Never enable arbitrary fault injection against production providers.

### 6.2. DNS and TLS Faults

DNS failures can be simulated with unresolvable hostnames or a test DNS environment. TLS failures can use expired certificates, hostname mismatches, or untrusted test CAs.

Never disable certificate verification in production just to make tests pass. Tests must prove the broker rejects invalid certificates and never sends credentials to untrusted endpoints.

## 7. Retries Must Depend on Error Type and Idempotency

Retries can improve resilience, but retrying the wrong call can double side effects. The broker must classify errors before deciding.

| Error | Automatic Retry |
|---|---|
| DNS/connect failure before sending request | Bounded retry allowed |
| HTTP 429 | Yes, respecting `Retry-After` and quotas |
| HTTP 500/502/503/504 | Retry allowed if operation is safe |
| HTTP 400/401/403 | Never retry blindly |
| HTTP 409 | Read state/look up resource before deciding |
| Invalid JSON/schema | Do not retry identical response; handle contract issue |
| Timeout after sending create | Outcome unknown; look up before retrying |
| Cancellation | Do not assume backend rolled back |

Example retry for a read-only operation:

~~~java
return providerGateway.find(resourceId)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(200))
                        .maxBackoff(Duration.ofSeconds(2))
                        .jitter(0.5)
                        .filter(this::isTransientFailure)
        );
~~~

Do not apply this pattern blindly to every create/delete command. For creates, retry only when the provider supports idempotency keys or the broker can look up resources via a stable request key.

### 7.1. Exponential Backoff and `Retry-After`

Backoff increases the wait interval after each attempt. Jitter adds randomness so multiple broker instances do not retry simultaneously after a provider outage.

If the provider returns `Retry-After`, the broker should respect it within operational deadlines and policies. Never hammer a provider with tight retries upon receiving 429, as that worsens overload.

Bound the following:

- Retry attempt count.
- Total retry duration.
- Concurrent retry requests.
- Pending operations waiting for retry.
- Per-provider or per-tenant retry budgets.

### 7.2. Timeouts Do Not Mean Failed Operations

An important scenario:

1. Broker sends POST create database.
2. Provider creates the database successfully.
3. Response is lost on the network.
4. Broker sees a timeout.
5. Worker retries.

The broker does not know whether the database was created. This is an unknown-outcome state.

How to handle it:

- Use a stable idempotency key on create requests if supported by the provider.
- Otherwise, use a stable resource name or metadata tag.
- Query the provider by request key or external reference before sending create again.
- If the resource exists and ownership matches, persist the external ID and continue.
- If confirmed absent, retry per policy.
- If unverifiable, keep the operation awaiting reconciliation.

Never generate a new idempotency key on every retry. Doing so causes the provider to treat each attempt as a brand-new request.

## 8. Testing OSB API Asynchronous Operations

Provision, update, and deprovision may require async handling. When the platform sends `accepts_incomplete=true` and the broker cannot finish inline, the broker can save the operation, return `202 Accepted` with an operation token, and continue in a worker.

Tests must verify:

1. Operation and job request are persisted durably before the `202` response.
2. Worker calls the provider through the adapter.
3. Transient provider errors move the operation to `RETRY_WAIT` or equivalent internal state.
4. When the provider recovers, the worker retries with the same idempotency key.
5. Upon success, the broker updates the instance and operation.
6. `last_operation` reflects `in progress`, `succeeded`, or `failed` at the right times.

Example test logic with a provider stub returning 503 then 201:

~~~java
stubFor(post(urlEqualTo("/v1/databases"))
        .inScenario("provider-recovers")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("available"));

stubFor(post(urlEqualTo("/v1/databases"))
        .inScenario("provider-recovers")
        .whenScenarioStateIs("available")
        .willReturn(aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"id":"db-test-100"}
                    """)));
~~~

Tests should use an appropriate clock/retry scheduler to avoid waiting long real durations. After the worker finishes, call `last_operation` and confirm `succeeded`, the external resource ID is persisted, and the backend creation count matches idempotency policy.

### 8.1. Distinguishing Errors Before and After Returning 202

If an error happens before the broker accepts the operation, the broker can return the corresponding HTTP error. Once the broker returns 202, that initial response can no longer become a 503 later.

Errors arising inside the worker must be saved to the operation and exposed via `last_operation`. Never synthesize a new HTTP response for an already-completed request.

Bind and unbind in the standard OSB API are synchronous operations. Do not extrapolate from async provision tests to assume every binding operation shares the same operation token and polling flow.

## 9. Testing Timeouts and Cancellation

Timeout tests must verify both response latency and backend side effects.

Example intentionally slow provider stub:

~~~java
stubFor(get(urlEqualTo("/v1/databases/db-test-100"))
        .willReturn(aResponse()
                .withFixedDelay(5_000)
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"id":"db-test-100"}
                    """)));
~~~

If the client times out after three seconds, tests verify:

- The application receives a classified timeout exception.
- The request does not hang indefinitely.
- Operations are not marked succeeded without a result.
- Unsafe operations are not retried blindly.
- Metrics record the timeout.
- Connections or tasks are released as supported by the client.

For create commands, separately test when the provider creates the resource while the response exceeds the timeout. Use a stateful stub that records the side effect before delaying the response. After timeout, the broker must look up the resource before deciding to create again.

Cancellation in Reactor only stops waiting on the subscription on the client side. Some blocking SDKs or providers continue executing. Tests must verify the broker does not treat client disconnection as proof of backend rollback.

## 10. Circuit Breakers and Bulkheads on Repeated Provider Failures

If a provider repeatedly times out or returns 503, the broker can accumulate failing requests and exhaust connection pools. A circuit breaker temporarily halts provider calls past a failure threshold; a bulkhead caps concurrent calls.

Typical circuit breaker states:

- `CLOSED`: allows requests through.
- `OPEN`: fails fast during the wait window.
- `HALF_OPEN`: permits a few probes to check whether the provider recovered.

In tests:

1. Stub the provider to return repeated 503s.
2. Send enough requests to trip the breaker open.
3. Confirm subsequent requests fail fast without calling the provider.
4. Switch the provider to return 200 after the open window.
5. Confirm half-open probes succeed and the breaker closes again.

Bulkhead tests should verify concurrent calls do not exceed the cap. When overloaded, the broker returns or records overload errors per policy instead of growing unbounded queues.

Do not use a circuit breaker to replace retries or operation persistence. It is a dependency protection mechanism, whereas the operation record remains the source of truth for lifecycle progress.

## 11. Testing Provider Contracts and Schemas

Provider stubs must reflect the exact contract the adapter expects. If stubs return only fields invented by the test author, tests may stay green even after the real provider changes its schema.

Keep representative response fixtures:

- Create success.
- Resource lookup success.
- Delete success.
- Not found.
- Rate limited.
- Authentication failure.
- Temporarily unavailable.
- Validation error.
- Malformed response.

If the provider publishes an OpenAPI specification or formal contract, use it to validate request/response schemas. Whenever the provider changes API versions, run contract tests to catch mismatches before deploying the broker.

Do not turn fixtures into rigid copies of every provider detail if the adapter uses only a subset of fields. However, critical fields like external IDs, statuses, endpoints, and credential references must be verified.

### 11.1. Contract Tests vs. Unit Tests

| Test Type | What It Verifies |
|---|---|
| Unit test | Exception classification, retry policies, data mapping |
| Adapter integration test | HTTP methods, URLs, headers, serialization, status handling |
| Provider contract test | Requests/responses match the agreed contract |
| OSB API test | Broker endpoints return statuses/bodies per OSB API |
| End-to-end test | Platform flow from provision through bind to deprovision |
| Fault injection test | Broker recovery under network/provider faults |

You do not need to call production providers in CI to prove adapters work. Use stubs/contract fixtures for repeatable tests; live provider testing can run in a separate environment with sandbox accounts and test resources.

## 12. Using Virtual Time to Test Retries and Backoff

If a retry policy uses Reactor `Retry.backoff`, tests might otherwise wait real clock time. Reactor Test provides `StepVerifier.withVirtualTime` to control time in pipelines supporting virtual schedulers.

Conceptual example:

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.defer(() -> attemptCounter.incrementAndGet() < 3
                ? Mono.error(new ProviderUnavailableException())
                : Mono.just("ok"))
            .retryWhen(
                    Retry.backoff(2, Duration.ofSeconds(1))
                            .jitter(0)
            )
)
.thenAwait(Duration.ofSeconds(3))
.expectNext("ok")
.verifyComplete();
~~~

Illustrative examples must construct the publisher inside `withVirtualTime`'s supplier so the scheduler is substituted before the pipeline is assembled. For HTTP clients or custom schedulers, virtual time may not control real socket timeouts; use stub delays or a fault proxy in integration tests for those cases.

Virtual time is valuable for verifying attempt counts and backoff schedules without slowing down CI. Never use it to conclude TCP, TLS, or DNS work properly; those require network-layer tests.

## 13. Security in Provider Tests

Provider requests may carry API tokens, client secrets, or tenant information. Tests must confirm the broker never exposes such data when failures occur.

Checks:

- `Authorization` headers do not appear in logs.
- Error responses sent to the platform contain no provider tokens.
- Exception messages are sanitized before persisting descriptions.
- Fixtures use only dummy credentials.
- Never commit `.env` files or real secrets.
- TLS certificate verification is never disabled in production configurations.
- Request bodies contain no out-of-schema fields.
- Provider stubs do not bind external network ports unnecessarily.

When testing 401/403 errors from the provider, distinguish credentials the broker uses with the provider from credentials the platform uses with the broker. A provider rejecting the broker does not mean the platform caller was unauthenticated.

## 14. Provider and Network Failure Test Matrix

A matrix prevents missed edge cases:

| Category | Fault | Expected Broker Behavior |
|---|---|---|
| HTTP | 400 | Persist terminal error or return appropriate validation/dependency error |
| HTTP | 401/403 | Alert on provider credentials/permissions; never retry blindly |
| HTTP | 404 | Distinguish missing resource from wrong endpoint |
| HTTP | 409 | Look up state and handle duplicate/conflict |
| HTTP | 429 | Back off, respect `Retry-After` |
| HTTP | 500/502/503/504 | Bounded retry if operation is idempotent |
| Network | DNS failure | Controlled timeout/failure |
| Network | Connect refused | Do not hang request |
| Network | Connection reset | Classify outcome; look up if side effect possible |
| Network | Read timeout | Do not assume create failed |
| Network | TLS validation error | Reject connection, send no secrets |
| Payload | Invalid JSON | Do not mark succeeded |
| Payload | Missing external ID | Keep operation in error/unknown state |
| Load | Pool exhausted | Bulkhead/backpressure protects broker |
| Recovery | Provider recovers | Retry or reconciliation completes exactly one resource |

For every case, inspect all three layers:

1. HTTP response or operation state visible to the platform.
2. Instance/operation records in the broker database.
3. Actual side effects and resources in the provider stub.

Checking only the status code is insufficient. A request returning 503 after creating two databases is still a failed test.

## 15. Organizing Tests in Spring Boot

A suggested test structure:

~~~text
src/test/java/
  .../
    provider/
      ProviderDatabaseGatewayTest.java
      ProviderContractTest.java
      ProviderTimeoutTest.java
    broker/
      ProvisionControllerTest.java
      LastOperationControllerTest.java
      BindingLifecycleTest.java
    resilience/
      RetryPolicyTest.java
      CircuitBreakerTest.java
    support/
      ProviderStubConfiguration.java
      ProviderFixtures.java
~~~

This is a suggested layout; follow your current project's conventions.

Use `@SpringBootTest` for integration tests needing a real application context. Use `WebTestClient` for WebFlux endpoints and WireMock/`MockWebServer` for provider APIs. When real databases or queues need testing, use Testcontainers to launch isolated dependencies.

Every test should:

- Use dynamic ports.
- Use unique resource IDs.
- Reset stub mappings and request journals between cases.
- Clean up containers/proxies after tests.
- Avoid depending on test execution order.
- Avoid fixed sleeps whenever polling assertions or virtual time can be used.
- Bound total execution time so tests never hang CI.

### 15.1. Verifying Side-Effect Counts

For provisioning, count both how many times the provider received create commands and how many resources were actually created. With valid retries, multiple HTTP attempts may occur while only one logical resource is created.

Example:

~~~java
verify(lessThanOrEqualTo(3),
        postRequestedFor(urlEqualTo("/v1/databases")));

assertThat(providerState.resources())
        .containsOnlyKeys("db-test-100");
~~~

Exact verify syntax depends on the WireMock version and fake provider state used by tests. What matters is distinguishing HTTP request count from final resource count. Idempotency may permit multiple request transmissions while ensuring at most one side effect.

## 16. Common Testing Pitfalls

- **Mocking only Java methods:** skips serialization, HTTP statuses, headers, and real timeouts.
- **Using production providers in unit tests:** couples tests to network, quotas, and live data.
- **Stubbing only happy-path responses:** fails to exercise failure modes.
- **Setting only a Reactor timeout:** ignores connect/read timeouts while backend work continues.
- **Retrying every exception:** can create duplicate resources or repeat permanent errors.
- **Generating a new idempotency key per retry:** provider fails to recognize the same operation.
- **Treating timeouts as definite failures:** can miss already-created resources.
- **Skipping `last_operation` checks:** async operations can stall even though the API returned 202.
- **Skipping side-effect checks:** status assertions pass while the fake backend created duplicates.
- **Forgetting to reset WireMock/Toxiproxy:** causes order-dependent or flaky tests.
- **Using fixed sleeps:** makes CI slow and unstable.
- **Disabling TLS verification to make tests pass:** hides security vulnerabilities.
- **Logging tokens in test logs:** leaks secrets even in CI environments.

## 17. Workflow for Building a Fault-Tolerance Test Suite

When integrating a new provider or modifying the HTTP client, proceed in order:

1. Define the provider contract and the operations the broker invokes.
2. Separate the provider adapter from the application service.
3. Build stubs for success, validation errors, auth errors, and transient failures.
4. Verify HTTP methods, URLs, headers, bodies, and response parsing.
5. Configure connection pools, connect timeouts, response timeouts, and overall deadlines.
6. Add tests for slow responses, connection resets, DNS/TLS failures, or fault proxies.
7. Classify retryable vs. permanent errors.
8. Use stable idempotency keys for retryable side effects.
9. Test unknown outcomes after timeouts using lookup/reconciliation.
10. Test circuit breakers, bulkheads, and rate limits where present.
11. Test OSB operations and `last_operation` for async workflows.
12. Verify audits/logs expose no credentials.
13. Run integration tests repeatedly and confirm test resource cleanup.
14. Monitor timeouts, retries, provider latency, and operation age in staging environments.

## Conclusion

Simulating provider APIs and network faults tests how a service broker actually behaves when dependencies slow down, drop connections, or return anomalous results. WireMock and `MockWebServer` fit HTTP contract testing; Toxiproxy or fault injection fit transport-level failure simulation; virtual time verifies retry/backoff schedules without long waits.

In Spring Cloud Service Broker, verify OSB responses, operation state, and provider side effects together. A timeout does not prove an operation never happened; retries are safe only with stable idempotency keys or lookup/reconciliation mechanisms. Combining decoupled adapters, multi-layer timeouts, bounded retries, fault injection, and recovery tests ensures the broker maintains consistent state even when providers or networks fail.
