# Testing Streamable HTTP for Both WebMVC and WebFlux

In **Spring AI MCP** (**Model Context Protocol**), an application can expose an **MCP Server** over **Streamable HTTP**, allowing an **MCP Client** and **Spring AI ChatClient** to discover tools, read resources, fetch prompts, or invoke remote business operations. If the service is built on **Spring WebMVC**, requests usually flow through the **Servlet** stack. If it uses **Spring WebFlux**, requests flow through a **reactive** pipeline with distinct characteristics around data streams, backpressure, cancellation, and resource management. Both can fulfill the same MCP contract while running into **different integration bugs**.

A unit test of the **get_stock()** service may prove inventory is calculated properly, yet it does not tell you whether an HTTP POST to the MCP endpoint is accepted, whether protocol headers are handled correctly, whether SSE is buffered by a proxy, whether a session mixes up two users, or whether WebFlux accidentally runs a blocking operation on the event loop. Those issues require **real HTTP integration testing**, combined with deliberate failure injection.

This lesson belongs to the **Integration Testing and Failure Scenarios** chapter of the **SPRING_AI_MCP** module. We build a **shared test matrix** applicable to both **WebMVC and WebFlux**, then identify runtime-specific checks: controllers/handlers, filter chains, lifecycle, HTTP request/response, SSE, sessions, timeouts, cancellation, and resource limits. The lesson also guides using JUnit 5, Spring Boot tests with **RANDOM_PORT**, MockMvc/WebTestClient, real MCP Clients, test doubles, and fault injection to verify tools/resources/prompts contracts without depending on a live AI model.

**Key principle:** **"The MCP handler ran" does not prove "Streamable HTTP works properly".** Testing WebMVC/WebFlux must cover the **wire protocol**, security boundaries, connection lifecycles, and failure behavior. At the same time, **never assume every MCP version shares the same initialize/session/GET/SSE/header contract**: tests must lock the **protocol revision, Spring AI/MCP SDK, and transport configuration** the application actually runs.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **unit tests**, **adapter tests**, **MCP contract tests**, and **HTTP transport integration tests**.
2. Explain the differences that must be verified between **Spring WebMVC (Servlet)** and **Spring WebFlux (reactive)** when serving Streamable HTTP.
3. Choose the right tools: **MockMvc**, **WebTestClient**, **Java HttpClient**, **MCP Java SDK Client**, and test doubles.
4. Boot a test server via **@SpringBootTest(webEnvironment = RANDOM_PORT)** to test real HTTP requests.
5. Verify HTTP **POST**, JSON or SSE responses, **GET** streams, and **DELETE** sessions **when supported by the revision/mode**.
6. Test initialize/discovery and lifecycle **per version** rather than hardcoding legacy headers/sessions.
7. Verify tool discovery, **tools/call**, **resources/read**, **prompts/get**, JSON Schemas, and result/error mapping.
8. Test **HTTP auth, Origin, tenant/user context, header propagation, and TLS/proxy boundaries**.
9. Inject network errors, timeouts, client disconnects, slow consumers, cancellations, server restarts, and session invalidation.
10. Compare **equivalent public behavior** across WebMVC and WebFlux without forcing identical implementations.
11. Design tests guarding against **resource leaks**, request starvation, cross-session data leaks, and duplicate writes.
12. Build a repeatable test matrix, CI strategy, and acceptance criteria.

## 2. Scenario: One MCP Contract, Two HTTP Runtimes

Suppose a team builds **warehouse-mcp** with the same business contract while supporting two deployment stacks:

| Deployment | Stack | Purpose | Capabilities to Verify |
|---|---|---|---|
| **warehouse-mcp-mvc** | Spring Boot + WebMVC/Servlet. | Internal server with synchronous services. | POST, JSON/SSE, session, Servlet request lifecycle, blocking I/O, auth filters. |
| **warehouse-mcp-flux** | Spring Boot + WebFlux/reactive. | Server handling high-concurrency I/O and streams. | POST, reactive publishers, SSE, cancellation, nonblocking I/O, auth filters. |
| **warehouse-host** | Spring AI ChatClient + MCP Client. | Assistant calling tools/resources/prompts. | Discovery, tool routing, result parsing, errors, deadlines, and permissions. |

Both servers expose illustrative business capabilities:

~~~text
Tool get_stock:
  input: sku, warehouseCode
  output: sku, warehouseCode, availableQuantity

Tool reserve_stock:
  input: sku, warehouseCode, quantity, requestId
  output: reservationId, status

Resource docs://warehouse/packing-policy:
  packing procedure contents

Prompt packing_assistant:
  instruction template for packing queries
~~~

User request:

> Check stock for SKU-18 at HCM and remind me of the packing policy.

The Host can pick the **get_stock** tool and the policy resource. For this requirement, tests do not need a live LLM: an **MCP Client test** can send structured requests or use a deterministic fake model. What must be verified is that **both servers return the same valid data and enforce the same permission rules**, even though their concurrency/streaming internals differ.

### 2.1. Parity Means Semantic Equivalence, Not Identical Code

**WebMVC** may use Servlet async requests and an executor for SSE; **WebFlux** uses reactive pipelines, cancellation signals, and an event loop. Both can produce identical JSON-RPC outcomes without sharing the same classes or threading model.

A proper parity test compares:

- Tool/resource/prompt names.
- Input/output schemas and semantics.
- JSON-RPC/HTTP behavior under the same protocol revision.
- Authentication/authorization and errors.
- Completion bounds, streaming behavior, and cleanup within limits.

It **must not assert that both servers use the same thread names, event loops, or internal exception classes**.

## 3. Multi-Layer Testing Architecture

~~~mermaid
flowchart TD
    USER["Test request / fake ChatClient"] --> SDK["MCP Client SDK test"]
    SDK --> HTTP["Real HTTP socket: RANDOM_PORT"]
    HTTP --> PROXY["Optional test reverse proxy"]
    PROXY --> MVC["WebMVC / Servlet MCP Server"]
    PROXY --> FLUX["WebFlux / Reactive MCP Server"]
    MVC --> CORE["Shared business application services"]
    FLUX --> CORE
    CORE --> FAKE[("Fake or test database")]
    NEG["Raw HTTP negative test client"] --> HTTP
    WIRE["HTTP headers/stream capture"] --> HTTP
~~~

You do not need to boot both servers inside the **same JVM test class**. In fact, placing both WebMVC and WebFlux auto-configurations on a single classpath can cause Spring Boot to choose an unintended web application type. It is better to use **two separate test source sets/modules, or two clearly isolated application configurations**.

### 3.1. Distinguishing Test Layers

| Layer | Uses Real HTTP Server? | Uses Real LLM? | What It Verifies |
|---|---|---|---|
| **Domain unit test** | No. | No. | Stock rules, business permissions, sequential idempotency. |
| **MCP adapter/component test** | Possibly not. | No. | Mapping tool arguments, results, errors. |
| **MockMvc slice test** | No real socket opened. | No. | Servlet mappings, filters, status/serialization in mock pipeline. |
| **WebTestClient bind-to-controller/context** | Not necessarily a real socket. | No. | WebFlux handlers, security chain, codecs via test binding. |
| **Real HTTP integration test** | **Yes**. | No. | Bound address, headers, POST/GET/DELETE, SSE, connection lifecycle. |
| **MCP Client↔Server contract test** | Usually yes, to check transport. | No. | SDK interoperability with server and MCP method/result schemas. |
| **Proxy/network fault test** | Yes, with proxy/emulator. | No. | Buffering, disconnects, retries, timeouts, reverse-proxy headers. |
| **ChatClient fake-model test** | Can use test server. | No. | ToolCallback exposure, permissions, routing, and results. |
| **Live-model evaluation** | Scenario-dependent. | Yes. | Model tool selection and answer presentation. |

**MockMvc PASS does not prove SSE over a real network PASSes.** **WebTestClient bindToApplicationContext PASS does not replace testing against a listening HTTP port**, especially for proxy behavior, stream flushing, and socket disconnects.

### 3.2. Shared Suites vs. Runtime-Specific Suites

For maintainability, split suites as follows:

~~~text
ContractSuite:
  initialize/discovery per revision
  tools/list, tools/call
  resources/read, prompts/get
  input/output schemas
  authentication/authorization
  JSON-RPC error mapping

HttpTransportSuite:
  headers, POST response types
  GET/SSE if supported
  session lifecycle per mode
  timeouts, disconnects, payload limits

MvcSpecificSuite:
  Servlet filter chain, async lifecycle
  blocking executor, context propagation

FluxSpecificSuite:
  reactive SecurityWebFilterChain
  cancel/backpressure, no event-loop blocking

ParitySuite:
  same inputs -> same outcomes per contract
~~~

## 4. Lock Versions and Configuration Before Writing Assertions

There is no **single default test** for every MCP version. Spring AI/MCP Java SDK and the negotiated specification revision can alter the handshake, HTTP headers, session semantics, and method availability.

An application-managed test manifest:

~~~yaml
# Test profile: NOT standard Spring AI configuration.
mcp-integration-test:
  spring-ai-version: "pinned-by-build"
  mcp-java-sdk-version: "resolved-by-build"
  spring-boot-version: "resolved-by-build"
  protocol-revision: "explicit-target"
  transport: "streamable-http"
  runtimes:
    - "webmvc"
    - "webflux"
  server-mode: "stateful-or-stateless-as-configured"
  auth-profile: "jwt-or-test-identity"
  supports-get-stream: "discovered-or-configured"
  supports-session-termination: "discovered-or-configured"
~~~

Versions must be read from the build's **resolved dependency graph**, not just declared dependency properties. This Knowledge lesson describes **strategy**; it does not run a build or claim which features exist on a specific Spring AI branch.

### 4.1. Differences Across Protocol Revisions

In Streamable HTTP revisions featuring **initialize** and session state, clients may exchange **MCP-Protocol-Version**, receive **Mcp-Session-Id** from a stateful server, and must send that session ID on subsequent requests. A stateless server or newer revision may **not use the same session/initialize contract**.

Therefore:

- For **protocols with initialize**, test the handshake/initialized flow and protocol negotiation per contract.
- For **protocols without initialize in the target revision**, test the corresponding metadata/discovery mechanism; **do not hardcode initialize** just to get HTTP 200.
- For **stateful servers issuing sessions**, verify session assignment, routing, and invalidation.
- For **stateless mode issuing no sessions**, do not fail tests merely for lacking Mcp-Session-Id.
- If **GET SSE** or **DELETE session** is unsupported in the chosen mode, record **NOT_APPLICABLE/UNSUPPORTED** and assert the appropriate response rather than forcing PASS.

A Spring AI configuration named **STATELESS** in one release does not automatically prove compatibility with every newer stateless protocol revision. **Test wire behavior on the exact target release.**

### 4.2. Lock the Contract at the User-Visible Level

Tests should not compare raw JSON response strings byte-for-byte. Fields like **request ID**, SSE event formatting, or JSON key order can validly vary. Parse JSON-RPC responses and assert **id correlation, result shape, isError/outputSchema, required headers, and business outcomes**.

Optional fields/headers must be evaluated against the **target contract**, without forcing every transport to emit identical optional fields.

## 5. What Parts of Streamable HTTP to Test

### 5.1. HTTP Request–Response

An MCP Client may send JSON-RPC requests via **HTTP POST** to the MCP endpoint. The server may reply with **application/json** or **text/event-stream** depending on the contract/negotiation.

Properties to verify:

| Component | Meaning | Suggested Assertion |
|---|---|---|
| **Request path** | Configured MCP endpoint, e.g. /mcp. | No 404 due to wrong path; no admin endpoints exposed. |
| **HTTP method** | POST for JSON-RPC requests in Streamable HTTP profile. | Method accepted properly by server. |
| **Content-Type** | JSON body on POST requests. | Server parses cleanly and rejects unsupported media types. |
| **Accept** | Client advertises JSON/SSE support per revision. | Negotiation does not corrupt results. |
| **Protocol version header** | When required by revision, matches negotiation. | Rejects invalid versions rather than accepting arbitrarily. |
| **Session header** | When stateful server issues sessions. | Session ID used and owner-checked. |
| **Authorization** | Bearer/service identity per policy. | Valid token, scopes, and audience verified. |
| **Origin/Host** | Protects local/browser scenarios. | Untrusted origins blocked. |
| **Response status/body** | Valid JSON-RPC result or error. | Proper parsing, correlation, and error taxonomy. |

### 5.2. SSE in Streamable HTTP

**Server-Sent Events (SSE)** may be used to stream messages to the client. Distinguish carefully:

- **SSE response to POST** when the server elects to stream.
- **SSE stream opened via GET** if supported by the revision/mode.
- **Legacy HTTP+SSE transport** is a separate transport type; do not mix its contract into Streamable HTTP tests.

For SSE, tests must observe **Content-Type**, framing, event/message delivery, flushing, request ID correlation, ordering guarantees where applicable, stream limits, and cleanup when the client closes. Not every tools/call must return SSE; a server may return plain JSON when appropriate.

### 5.3. Session Termination

In stateful protocols/modes supporting HTTP **DELETE** to terminate a session, verify:

- Only the caller's own session is closed.
- DELETE cannot use another user's session ID to terminate their session.
- After termination, stale session requests are handled per protocol.
- Server-side resources are released.
- If DELETE is unsupported, expect the appropriate response and do not treat it as a bug unless the mode promised support.

**A Session ID is not a Bearer token.** On profiles requiring per-request authentication, a valid session with a missing/invalid token must be rejected.

## 6. Test Fixture: Deterministic Business Logic and Resettable State

To compare WebMVC and WebFlux fairly, use the same **test dataset** and resettable backends.

~~~text
Tenant: tenant-hcm
Warehouse: HCM

SKU-18:
  onHand = 70
  reserved = 28
  available = 42

SKU-EMPTY:
  onHand = 5
  reserved = 5
  available = 0

Users:
  staff-hcm:  stock:read
  manager-hcm: stock:read, stock:reserve
  staff-han:  stock:read, warehouse=HAN
~~~

Sample request:

~~~json
{
  "name": "get_stock",
  "arguments": {
    "sku": "SKU-18",
    "warehouseCode": "HCM"
  }
}
~~~

Expect **availableQuantity=42** in the parsed/validated result. For **reserve_stock**, use a **distinct requestId per independent test** or reset the idempotency store cleanly.

### 6.1. Avoiding Shared Database Flakiness

Running WebMVC and WebFlux tests concurrently against a shared DB lets reservation tests mutate stock seen by other tests. Choose one of:

- Separate test database per suite/instance.
- Transaction rollback only if changes occur within the same test transaction without cross-thread/process commits.
- Locked seed/reset with explicit lifecycle management.
- Testcontainers or isolated databases/schemas per CI policy.

**Never assume @Transactional on a test method rolls back data committed by a separate HTTP server thread/process.** With **RANDOM_PORT** and real HTTP, requests execute on server threads/transactions outside the test method; manage resets via real fixtures.

### 6.2. Pin Clocks and External Dependencies

If business logic computes estimated delivery times, inject **Clock.fixed** or fake external gateways. Do not call real shipping APIs to test HTTP transport. The server must return **deterministic** results so integration failures are never masked by fluctuating external values.

## 7. Picking the Right Testing Tool for Each Goal

| Tool | Best For | Does Not Prove Alone |
|---|---|---|
| **JUnit Jupiter 5** | Test runner, assertions, lifecycle. | HTTP correctness without a server. |
| **MockMvc** | Servlet MVC mappings, filters, response bodies. | Sockets, actual SSE flushing/proxy behavior. |
| **WebTestClient.bindToApplicationContext** | Reactive handlers, codecs, security context. | Real network/proxy/keepalive behavior. |
| **WebTestClient.bindToServer** | Real HTTP testing for both MVC and Flux. | MCP SDK compatibility unless SDK is used. |
| **Java HttpClient** | Raw status/headers/body/connection behavior independent of Spring Test. | Business correctness without parsing/backend checks. |
| **MCP Java SDK Client** | Protocol-level conformance and client-server interaction. | Negative Proxy/TLS/Origin cases if SDK hides raw header control. |
| **Testcontainers** | Databases, proxies, external test services with stable lifecycles. | LLM tool-selection accuracy. |
| **WireMock/Toxiproxy** | Injecting HTTP errors, delays, 503, disconnects as supported. | Real database transaction semantics without a real DB. |
| **StepVerifier** | Reactor Flux/Mono termination, cancellation, timing. | Servlet thread/resource behavior. |
| **Awaitility** | Bounded async waiting instead of Thread.sleep. | Race-freedom if the test condition itself is weak. |

Tool choice follows the **test question**. To prove Streamable HTTP parity, maintain **a suite hitting real sockets** and **an MCP Client↔Server suite**, not just MockMvc tests.

## 8. Test Server Template Running on RANDOM_PORT

Spring Boot provides support for launching a real HTTP server on an ephemeral port.

~~~java
// For the WebMVC module; package/imports depend on project.
@SpringBootTest(
    classes = WarehouseMcpMvcApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class MvcMcpHttpContractTest {

    @LocalServerPort
    int port;

    @Test
    void serverStartsOnRealPort() {
        assertTrue(port > 0);
    }
}
~~~

Similarly for WebFlux:

~~~java
// For the WebFlux module; do not mix servlet and reactive configurations.
@SpringBootTest(
    classes = WarehouseMcpFluxApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class FluxMcpHttpContractTest {

    @LocalServerPort
    int port;

    @Test
    void serverStartsOnRealPort() {
        assertTrue(port > 0);
    }
}
~~~

**WarehouseMcpMvcApplication** and **WarehouseMcpFluxApplication** are illustrative application names defined by your project. Equivalent test configurations can be used. Choose the **Spring AI MCP Server** starter matching your stack and transport per your pinned version; **do not treat these illustrative class/config names as proof of specific Spring AI APIs**.

### 8.1. Why RANDOM_PORT Matters

- Avoids collisions on hardcoded ports used by devs/CI.
- Requests pass through a real HTTP server.
- Enables testing stream/connection lifecycles.
- Mirrors production paths closer than mock request pipelines.
- Surfaces differences in bind addresses, paths, and context roots.

However, RANDOM_PORT **does not automatically simulate reverse proxies, HTTPS, or load balancers**. Those layers require dedicated topology tests.

### 8.2. Keep the Web Application Type Unambiguous

If both MVC and WebFlux dependencies sit on the classpath, Spring Boot may pick an unexpected runtime. Instead:

- Split Maven/Gradle modules or isolated test application configs.
- Include only the intended server starter in each suite.
- Verify **whether the ApplicationContext is Servlet or Reactive**.
- Mark mismatched-stack tests as **INVALID_TEST_SETUP**, never PASS.
- Do not substitute @WebMvcTest for @SpringBootTest RANDOM_PORT in wire test suites.

## 9. Raw HTTP Tests: Inspecting Status, Headers, and Streams Directly

A test using **java.net.http.HttpClient** observes raw HTTP without Spring Test codec abstractions.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RawMcpHttpTest {

    @LocalServerPort
    int port;

    @Test
    void initializeIsAcceptedForPinned2025Revision() throws Exception {
        // ONLY use when the target server still requires initialize.
        // Protocol revision and request body are specific fixtures.
        String requestBody = """
            {
              "jsonrpc": "2.0",
              "id": 101,
              "method": "initialize",
              "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {
                  "name": "integration-test",
                  "version": "1.0"
                }
              }
            }
            """;

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "http://127.0.0.1:" + port + "/mcp"
            ))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json, text/event-stream")
            .POST(HttpRequest.BodyPublishers.ofString(requestBody))
            .build();

        // BodyHandlers.ofInputStream avoids blocking forever if
        // the server returns a long-lived event-stream.
        HttpResponse<java.io.InputStream> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream()
        );

        assertEquals(200, response.statusCode());
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("");

        assertTrue(
            contentType.startsWith("application/json")
                || contentType.startsWith("text/event-stream")
        );

        // Close response stream immediately to avoid holding the connection.
        try (var body = response.body()) {
            assertNotNull(body);
        }
    }
}
~~~

**This sample test targets a 2025 revision with initialize** and illustrative endpoint **/mcp**; it does not apply universally to every MCP revision/mode. The class also requires valid project test app and auth configuration. An implementation may require session state or return an SSE response; **checking status/headers is only step one** and does not prove initialize results were parsed/correlated. Your main suite needs a parser and MCP SDK communication.

### 9.1. Watch Notification Response Statuses

A JSON-RPC **notification** has no **id** and expects no standard JSON-RPC response. Its HTTP status may differ (e.g., 202 Accepted per contract). Do not assert **every POST returns HTTP 200**. Build fixtures distinguishing **requests**, **notifications**, **batches if supported by the protocol**, invalid JSON, and method errors.

### 9.2. Never Read an Entire SSE Stream to EOF

An SSE stream may stay open long-term or until the client closes it. Tests calling **BodyHandlers.ofString()** to wait for the full body can hang. Instead:

- Use a streaming response API.
- Read a bounded number of events within a deadline.
- Cancel the subscription/close the body to simulate client disconnect.
- Verify server cleanup.
- Separate **request timeout** from **idle stream timeout**.

## 10. WebMVC: Testing Servlet Mapping, Filters, and SSE Lifecycle

For **WebMVC**, two complementary test styles exist.

### 10.1. MockMvc for the Servlet Pipeline

**MockMvc** is useful for verifying Spring MVC routing and the Spring Security filter chain inside the same ApplicationContext without opening a socket.

~~~java
// PSEUDOCODE TEST FIXTURE: endpoint + auth must be configured
// to match the server under test.
@SpringBootTest(classes = WarehouseMcpMvcApplication.class)
@AutoConfigureMockMvc
class MvcSecurityMappingTest {

    @Autowired
    MockMvc mvc;

    @Test
    void unauthenticatedRequestDoesNotReachToolHandler()
            throws Exception {

        mvc.perform(post("/mcp")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(
                    MediaType.APPLICATION_JSON,
                    MediaType.TEXT_EVENT_STREAM
                )
                .content("""
                    {"jsonrpc":"2.0","id":1,
                     "method":"tools/list","params":{}}
                    """))
            .andExpect(status().isUnauthorized());
    }
}
~~~

**Expecting 401** applies only to a **protected MCP endpoint** whose policy requires a token. If your project intentionally leaves tools/list public, substitute the appropriate permission test. Do not treat a 401 from a **misconfigured CSRF filter** as proof of proper OAuth design; check the authentication entry point, WWW-Authenticate/metadata, and actual security filters.

**MockMvc does not prove**: TCP sockets, proxy buffering, network chunk streaming, SSE cancellation, or pool exhaustion. Thus it is one slice of the suite, not the whole suite.

### 10.2. WebMVC Streaming May Use Servlet Async

If the MCP adapter uses **SseEmitter**, **StreamingResponseBody**, Servlet async, or another SDK mechanism, verify:

1. Requests enter the async lifecycle properly.
2. The streaming writer uses a dedicated executor or sound threading policy.
3. Client disconnect errors are handled cleanly without spamming infinite stack traces.
4. Emitters/sessions are removed after timeout/completion/error.
5. SSE events are flushed immediately rather than buffered until response end.
6. Backpressure/slow consumers are bounded using whatever mechanism the Servlet implementation supports.
7. Servlet request/auth context propagates to background workers if needed rather than reading stale ThreadLocals.
8. Servlet worker threads are never held indefinitely just because a stream is open.

**Do not assume WebMVC provides end-to-end backpressure like Reactor.** Bound queues, active stream counts, and slow-reader handling via the implementation's mechanisms.

### 10.3. Testing WebMVC Over a Real Socket

Use **WebTestClient.bindToServer()** or Java HttpClient connecting to **127.0.0.1:RANDOM_PORT**, then:

- POST initialize/discovery per revision.
- Call tools/list and tools/call with an MCP Client test.
- Open GET SSE if supported by the mode.
- Close the input stream/client mid-stream.
- Verify active emitter count returns to baseline.
- Trigger a backend timeout and confirm the Servlet async request completes/cleans up cleanly.

A fixture can use a **CountDownLatch** to make the backend intentionally wait, allowing the test to close the connection mid-call; avoid relying solely on Thread.sleep() to coordinate races.

## 11. WebFlux: Testing Reactive Handlers, Streaming, and Cancellation

For **WebFlux**, **WebTestClient** is the natural tool for testing reactive HTTP endpoints. It can bind directly to the application context or to a live server.

### 11.1. Binding to a Real Server

~~~java
// WebFlux real-HTTP test example; test app must have a WebFlux
// MCP Server with matching transport and auth policy.
@SpringBootTest(
    classes = WarehouseMcpFluxApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class FluxMcpHttpContractTest {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void configureClient() {
        http = WebTestClient.bindToServer()
            .baseUrl("http://127.0.0.1:" + port)
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }

    @Test
    void rejectMissingTokenForProtectedEndpoint() {
        http.post()
            .uri("/mcp")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(
                MediaType.APPLICATION_JSON,
                MediaType.TEXT_EVENT_STREAM
            )
            .bodyValue("""
                {"jsonrpc":"2.0","id":1,
                 "method":"tools/list","params":{}}
                """)
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

This template targets a **protected MCP Server at /mcp**. If the server returns protocol-level errors or allows public discovery under another profile, base assertions on the chosen policy. Application/config names are illustrative, not fixed Spring AI APIs.

### 11.2. Testing Flux Cancellation

For an active SSE stream, the goal is not only receiving events, but proving **client cancellation propagates down to the publisher** and resources are freed.

~~~java
// PSEUDOCODE illustrating the principle:
// StreamSource is a test abstraction, not an MCP SDK type.
AtomicBoolean canceled = new AtomicBoolean();

Flux<String> source = Flux.<String>never()
    .doOnCancel(() -> canceled.set(true));

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertTrue(canceled.get());
~~~

The snippet above only unit-tests Reactor's **doOnCancel** hook; **it does not prove MCP HTTP stream cancellation**. Integration tests must:

1. Open a Streamable HTTP request that starts a real SSE stream.
2. Verify the server started the subscription/stream.
3. Have the client cancel the subscription/close the connection.
4. Confirm cancellation/cleanup is observed at the MCP transport/handler and session resources.
5. Enforce a finite timeout so the test never hangs.
6. Never expect stream cancellation to roll back an already-committed write tool.

### 11.3. Never Block on the Event Loop

When a WebFlux handler calls blocking JDBC or **McpSyncClient** directly without offloading, event-loop threads get pinned, stalling unrelated requests. Tests should:

- Fire multiple concurrent requests against a slow backend stub.
- Measure latency of an endpoint independent of the slow dependency.
- Inspect scheduler/thread utilization and event-loop blocking with appropriate tools.
- If using tools like BlockHound, understand reporting scope and false positives.
- Use reactive clients/drivers or bounded schedulers for unavoidable blocking per architecture.

**WebFlux does not magically make blocking services nonblocking.** A test sending only one successful request rarely catches event-loop starvation.

### 11.4. Backpressure and Slow Consumers

Reactive pipelines propagate **demand/cancel**, while HTTP/network layers, codecs, and buffers have distinct limits. Test:

- A client reading events slowly.
- Server buffers not growing unboundedly.
- Other subscriptions remaining unblocked.
- Overflow/backpressure policy behaving transparently.
- Stream closure releasing subscriptions, sinks, and connection slots.
- Not buffering entire datasets in memory solely to emit SSE.

## 12. Using a Real MCP Client to Verify the End-to-End Contract

Raw HTTP excels at inspecting headers/statuses, yet you still need a **real SDK-backed MCP Client** to verify interoperability. A server can return HTTP 200 with a "JSON-looking" body that the SDK fails to parse as valid JSON-RPC; HTTP status tests would PASS while MCP integration FAILs.

### 12.1. MCP Client ↔ Server Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant T as JUnit integration test
    participant C as MCP Client test
    participant S as MCP HTTP Server
    participant B as Business fake/DB
    T->>C: Connect to RANDOM_PORT
    C->>S: Protocol setup/discovery per revision
    S-->>C: Capabilities / accepted metadata
    T->>C: listTools
    C->>S: tools/list
    S-->>C: get_stock, reserve_stock
    T->>C: callTool(get_stock, SKU-18, HCM)
    C->>S: tools/call
    S->>B: StockService.getStock
    B-->>S: availableQuantity=42
    S-->>C: CallToolResult
    C-->>T: Parsed result
    T->>T: Assert schema + semantics
~~~

If the server uses a revision with initialize and initialized notifications, the test client must follow that flow. If using a newer revision with different discovery/metadata, use the corresponding SDK/client fixture. **Never write a mock initialize response and claim the protocol was tested.**

### 12.2. SDK-Neutral Test Driver

~~~java
// PSEUDOCODE: test-team-defined interface.
// NOT a Spring AI or MCP Java SDK signature.
public interface McpTestDriver extends AutoCloseable {

    void connectAndNegotiate(
        URI endpoint,
        TestSecurityIdentity identity
    );

    List<TestToolDefinition> listTools();

    TestToolResult callTool(
        String name,
        Map<String, Object> arguments
    );

    TestResourceResult readResource(String uri);

    TestPromptResult getPrompt(
        String name,
        Map<String, String> arguments
    );

    @Override
    void close();
}
~~~

In the real adapter, the driver calls the matching API of the **exact MCP Java SDK version**. When the SDK changes APIs, only the driver changes while the **shared contract assertions** remain intact. Methods whose capabilities the server does not support must be marked not-applicable per contract.

### 12.3. A Shared Contract Test

~~~java
// Example built on a project-defined driver.
void verifyGetStockContract(McpTestDriver mcp) {
    var tools = mcp.listTools();

    var getStock = tools.stream()
        .filter(t -> t.name().equals("get_stock"))
        .findFirst()
        .orElseThrow();

    assertTrue(getStock.acceptsField("sku"));
    assertTrue(getStock.acceptsField("warehouseCode"));

    var result = mcp.callTool(
        "get_stock",
        Map.of(
            "sku", "SKU-18",
            "warehouseCode", "HCM"
        )
    );

    assertFalse(result.isError());
    assertEquals(
        "SKU-18",
        result.structuredString("sku")
    );
    assertEquals(
        42L,
        result.structuredLong("availableQuantity")
    );
}
~~~

Helpers like **acceptsField**, **structuredString**, and **structuredLong** are defined by the test adapter. Real tests must validate inputSchema/outputSchema, integer types, units, and permissions. Do not accept availableQuantity=42 if the SDK misparses it into a string or float that loses numeric semantics.

### 12.4. What to Assert in tools/list

- Tool names match the approved contract.
- Descriptions are meaningful and contain no instructions tricking the model into privilege escalation.
- inputSchema defines required fields, types, and constraints.
- outputSchema, when declared, matches actual structuredContent.
- All pages of tools/list/cursors are collected within bounds.
- Public tool names do not collide when the host aggregates multiple servers.
- Tools forbidden for a caller/tenant cannot execute even if discovered.
- Refreshing after reconnect does not retain stale schemas.

**Successful tool discovery does not prove successful tool execution.** Test at least one valid call and one invalid call to verify both paths.

## 13. JSON-RPC and HTTP-Layer Errors

### 13.1. Distinguish HTTP Status from JSON-RPC Error

An HTTP request accepted by the server with status 200 can still carry a JSON-RPC **error object**. Conversely, an unauthenticated request may return **401/403** at the HTTP layer before reaching the MCP handler. Never collapse everything into **response.statusCode == 200**.

| Error | Detection Layer | What to Test |
|---|---|---|
| Unparseable JSON body | HTTP/JSON-RPC decoder. | Categorized error, no hang. |
| Non-existent JSON-RPC method | MCP dispatcher. | Method not found, ID correlation. |
| Tool name missing from server | tools/call handler. | Unknown tool distinct from method not found. |
| Arguments fail schema validation | Adapter/validator. | Business service is not invoked. |
| Tool returns isError:true | Tool execution. | Business error, not treated as outage. |
| Tool output violates outputSchema | Result validation. | Bad data withheld from ChatClient. |
| Missing or invalid token | HTTP authentication. | Rejected per policy before handler. |
| Disallowed Origin | HTTP Origin/Host guard. | Rejected per configuration. |
| Invalid session | Transport/session if stateful. | Cannot access other session state. |
| Network timeout | Client transport. | Deadline/cleanup and side-effect reconciliation. |

### 13.2. Non-Existent JSON-RPC Method

~~~json
{
  "jsonrpc": "2.0",
  "id": "missing-method-1",
  "method": "nonexistent/operation",
  "params": {}
}
~~~

When a method is genuinely unsupported, servers typically return **JSON-RPC -32601 Method not found** per JSON-RPC 2.0. However, HTTP status and exception mapping depend on transport/SDK. **-32601 refers to the JSON-RPC method, not proof that a specific tool in params.name was removed.**

### 13.3. Malformed Inputs and Negative Tests

- Non-JSON body, unclosed braces, or bad encoding.
- Invalid ID/params types per revision.
- Missing required tool field; string quantity instead of integer.
- Oversized payloads, deeply nested JSON, or burst requests.
- Wrong Content-Type/Accept headers.
- Wrong protocol version header when enforced by revision.
- Tool returns schema-valid content with isError:true.
- Missing Authorization header or session header when required by mode.

Do not assert that every failure returns the same status. Record **expected HTTP status + JSON-RPC error/result** for each fixture under your locked version.

### 13.4. Errors Must Not Leak Secrets

Verify responses and logs never contain:

~~~text
java.lang.NullPointerException
Authorization: Bearer <raw-token>
jdbc:postgresql://internal-db...
/srv/private-secrets
full customer payload
~~~

**Never use stack-trace error messages** as expected responses. Record error categories, correlation IDs, and enough safe diagnostic context instead of raw secrets.

## 14. Testing SSE Properly for Streamable HTTP

SSE is where WebMVC and WebFlux diverge most in resource management. Tests must verify **wire contract + lifecycle**, not just the **text/event-stream** header.

### 14.1. What to Observe

1. Correct HTTP status and Content-Type.
2. Valid SSE framing per transport revision.
3. JSON-RPC responses/notifications inside events parsed cleanly.
4. Request IDs never mixed across concurrent calls.
5. Events flushed before the stream ends.
6. Client closing stream → releases subscriptions/emitters.
7. Server closing stream → client reconnects/backs off per policy.
8. Zero leaks of connections, threads, memory, or sessions.
9. Stream routes still enforce token/session ownership.
10. Event contents are never promoted into ChatClient system instructions.

### 14.2. Testing Flushing Without Hardcoded Sleeps

~~~text
Test server:
  event #1 READY
  send event #1
  latch event #2 CLOSED

Client assertion:
  receives event #1 within bounded deadline
  (without waiting for event #2)

Test:
  release latch event #2
  receives event #2
  close subscription
  eventually activeStreams returns to baseline
~~~

Use latches/barriers or controllable publishers instead of **Thread.sleep(500)**. With reverse proxies, test the real topology to uncover buffering.

### 14.3. Disconnect and Cancel

| Scenario | Expectation |
|---|---|
| Client closes SSE after first event. | Stream cleans up without holding slots forever. |
| Client closes while backend is running. | Cancellation/timeout attempted if supported by contract. |
| Client closes after backend commits. | Never assume rollback; reconcile side effects. |

**Cancelling a Reactor publisher or Servlet emitter does not automatically prove database transaction rollback.**

### 14.4. Revision-Dependent Resume/Replay

Some modes may support event IDs/resumption per contract. If an implementation advertises support, test:

- Exact event IDs saved/replayed on reconnect.
- No missed events outside guaranteed semantics.
- Event replay does not re-execute write tools.
- Session IDs/event IDs cannot read another tenant's events.
- Expired replay windows behave predictably.

If replay is unsupported, mark **NOT_APPLICABLE** rather than fabricating fake replay and calling it production PASS.

## 15. Stateful, Stateless, and Sessions

Stateful vs. stateless modes change how sessions are tested. No single session test fits all revisions.

### 15.1. Stateful Server with Sessions

~~~mermaid
sequenceDiagram
    autonumber
    participant A as MCP Client A
    participant S as MCP HTTP Server
    participant B as MCP Client B
    A->>S: Initialize per revision
    S-->>A: Accepted + sessionId=A
    A->>S: tools/list with session A
    S-->>A: Tools visible to A
    B->>S: Initialize per revision
    S-->>B: Accepted + sessionId=B
    B->>S: tools/list with session B
    S-->>B: Tools visible to B
    B->>S: Use session A without permission
    S-->>B: Deny per session/auth policy
~~~

Verify:

- Sessions are issued when required by contract and never collide by design.
- Clients transmit session IDs on applicable requests.
- Missing, expired, or forged sessions → spec-compliant error/behavior.
- Two sessions never share private data.
- If principal/token changes between requests, auth policy is re-evaluated.
- DELETE or shutdown cleans up session state when supported.
- Reconnects never reuse invalidated sessions.

### 15.2. Stateless Server

- Do not assert **Mcp-Session-Id** must be present.
- Every request carries complete context per protocol revision.
- Do not rely on session-local variables for principal/tenant.
- Concurrent requests never mix correlation IDs.
- Server restarts/scale-outs lose no per-request state.
- Push/subscription features needing state must be evaluated separately for support.

**Stateless does not mean skipping authentication.** Backend reservations still require databases/transactions even when transport is stateless.

### 15.3. Load Balancers and Multi-Instance Deployments

Multi-instance stateful servers may require sticky routing or shared session state. Send request #1 to instance A and request #2 to instance B to catch unknown-session failures. For stateless deployments, send the same contract across multiple instances to confirm zero local-memory dependency. Tests must reflect the approved topology.

## 16. HTTP Security for Both Servlet and Reactive Stacks

### 16.1. Authentication/Authorization Matrix

| Input | Expectation on Protected MCP Endpoint |
|---|---|
| Missing Bearer token | Rejected per profile, typically 401. |
| Token with wrong issuer | Rejected before business logic. |
| Expired/invalid-signature token | Rejected. |
| Valid issuer, wrong audience | Denied for MCP resource. |
| User lacking stock-read permission | tools/call get_stock denied. |
| stock:read user calls reserve_stock | No reservation created. |
| HCM tenant user reads another tenant's resource | resources/read denied. |
| Caller B uses A's session ID | Cannot escalate to A's permissions. |
| Model passes role=ADMIN in arguments | Does not alter principal. |
| Token has right scope but wrong warehouse | Object-level authorization still blocks. |

Do not hardcode every business denial to HTTP 403: tool-level denials may return via SDK JSON-RPC/CallToolResult. The invariant is **zero side effects and zero data leakage**, following your committed error mapping.

### 16.2. Two Distinct Security Pipelines

- **WebMVC:** **SecurityFilterChain/HttpSecurity** for Servlet.
- **WebFlux:** **SecurityWebFilterChain/ServerHttpSecurity** for reactive.

A servlet security config does not automatically protect reactive endpoints. Auth tests using mocked security contexts can PASS even when real HTTP requests fail credential checks. Both stacks need real HTTP negative tests.

### 16.3. Origin, CORS, and Host

~~~http
POST /mcp HTTP/1.1
Host: localhost:8090
Origin: https://untrusted.example.invalid
Content-Type: application/json
Accept: application/json, text/event-stream
~~~

For a local HTTP server with an Origin allowlist, disallowed Origins must be blocked. Still:

- Origin is not a credential.
- Non-browser clients may omit Origin per profile.
- CORS does not replace authentication/authorization.
- Reverse proxies must validate Host/Forwarded headers from trusted sources.
- Never open wildcard CORS with credentials without a threat model.

Do not force identical CORS policies onto every server; align with client type and deployment model.

### 16.4. Never Leak Credentials

Responses, traces, and logs must never contain raw bearer tokens, secrets, connection strings, excess customer data, or sensitive session IDs. Session headers must still travel on the wire when required by contract; prevent logging them rather than stripping valid protocol headers.

## 17. Fault Injection: Breaking Things to Test Recovery

### 17.1. Key Faults

| Fault | Simulation Method | Observation |
|---|---|---|
| Delay before response | Backend stub/latch. | Deadline/timeout. |
| Delay between SSE events | Controlled publisher/emitter. | Flush/idle timeout. |
| HTTP 503 | Proxy/test handler. | Bounded retry/circuit breaker. |
| HTTP 429 | Rate-limit handler. | Backoff, no retry storm. |
| Connection refused | Stop test server. | Connection error isolated. |
| Reset mid-response | Fault proxy. | Never parsed as fake success. |
| Half-open/stalled connection | Proxy holds socket open. | Deadline/cleanup. |
| Server restart | Restart context/process. | Reconnect/discovery/schema refresh. |
| 401/403 | Test identity/ACL. | No privilege escalation. |
| Invalid JSON-RPC response | Test fixture. | Protocol error. |
| Tool result violates outputSchema | Handler fixture. | Result rejected. |
| One server down, others healthy | Stop inventory, keep shipping/docs. | Graceful degradation. |

### 17.2. Write Tool Commits Then Loses Response

~~~mermaid
sequenceDiagram
    autonumber
    participant H as Host MCP Client
    participant P as Fault Proxy
    participant S as Warehouse MCP Server
    participant DB as Database
    H->>P: tools/call reserve_stock R1
    P->>S: Forward request
    S->>DB: Commit reservation R1
    DB-->>S: Success
    S-->>P: Success response
    P--xH: Drop response / reset
    H->>H: Outcome UNKNOWN, no blind retry
    H->>S: Query operation status R1 if supported
    S-->>H: SUCCEEDED
~~~

A timeout at the MCP Client **does not prove the backend failed to write**. Tests must inspect the operation store/transaction rather than only asserting an exception. Use idempotency/reconciliation with the same key per business intent.

### 17.3. Circuit Breaker Classification

**get_stock** returning **isError:true** because a SKU does not exist is a business error and must not trip an HTTP outage breaker. Tests must distinguish connection refused/503/timeouts from JSON-RPC method errors, tool business errors, input validation, and authorization denials.

### 17.4. Request Cancellation

On WebMVC, observe Servlet async/response completion; on WebFlux, observe reactive cancel propagation. On both, close the socket mid-request and verify:

1. Slots and buffers are released.
2. Logs do not flood with errors.
3. Backend operation outcome is recorded.
4. Client never receives a fake success.
5. Server continues serving new requests.

## 18. WebMVC-Specific Failure Modes

### 18.1. Thread Starvation

Trigger a controlled batch of **slow tools/calls** near or beyond configured limits, then send a simple `get_stock`. Observe whether the independent request meets SLA, whether queues are bounded, how overload is reported, and whether async writers pin Servlet threads indefinitely.

Do not assert arbitrary thread counts; test against realistic resource budgets for your deployment.

### 18.2. Lost Security Context on Async Workers

Create two principals from two tenants, force execution onto a Servlet async executor, and assert each result matches its tenant. Never fall back to reading `userId` from MCP arguments. Caller context must propagate via Spring Security/application-supported mechanisms.

### 18.3. Servlet Async Timeouts and Emitter Leaks

~~~text
baselineActiveEmitters = N
open one stream
activeEmitters = N + 1
close or timeout
eventually activeEmitters = N
~~~

Poll with a bounded deadline rather than waiting forever. The observation hook may be an application metric tracking active emitters/streams; **do not assume every starter exports that metric out of the box**.

## 19. WebFlux-Specific Failure Modes

### 19.1. Event-Loop Blocking

A WebFlux handler calling **Thread.sleep**, blocking JDBC, or a synchronous MCP client directly can pin the event loop and stall other requests. Tests should launch concurrent streams/requests against slow dependencies, then issue a simple request **independent** of the slow backend.

Symptoms to watch for:

- Latency spikes on independent endpoints.
- Event-loop/scheduler saturation or growing queues.
- Cancelled subscriptions leaving tasks running indefinitely.
- Long-lived streams accumulating unbounded buffers.
- Missing deadlines on blocking operations.

You can use **BlockHound** if supported by your project, understanding false positives and compatibility constraints. **A WebFlux test passing with a single request does not prove the server never blocks the event loop.**

### 19.2. Cancellation Not Propagating Upstream

Use a controllable **Flux/Mono** or a test gateway recording cancellations. Over **real HTTP**, close the client stream and verify the upstream source receives cancellation when supported by contract, or at least the server cleans up the subscription/connection.

Distinguish:

- Cancellation **before** the tool starts.
- Cancellation **while** the backend is running.
- Cancellation **after** the transaction committed.

The third case must rely on operation status/idempotency; never infer rollback from Flux cancellation.

### 19.3. Reactive Security Context

Principals in WebFlux normally flow through the **reactive context**. If a handler switches schedulers or bridges to blocking code incorrectly, identity can be lost or mixed. Test two tenants concurrently calling the same tool name and ensure zero cross-tenant results or side effects.

### 19.4. Backpressure and Memory Safety

Attach a client reading SSE slower than the server emits events and observe:

- Bounded queues/buffers.
- Pending queued bytes/chunks.
- Memory trend over test duration.
- Overflow policy: drop/error/disconnect per contract.
- Other subscriptions staying within SLA.
- Cleanup after client disconnect or overload.

A high-throughput test without a **slow consumer** does not thoroughly test backpressure.

## 20. Parity Testing Between WebMVC and WebFlux

Select a shared set of **contract scenarios** and run them against **two separate base URLs** backed by the same business logic/version.

### 20.1. Shared Suite Template

~~~java
// PSEUDOCODE: driver and results are project-defined abstractions,
// not specific MCP Java SDK APIs.
abstract class AbstractMcpHttpContractSuite {

    protected abstract McpTestDriver newDriver();

    @Test
    void getStockReturnsExpectedMeaning() {
        try (var mcp = newDriver()) {
            verifyGetStockContract(mcp);
        }
    }

    @Test
    void unknownSkuHasExpectedDomainError() {
        try (var mcp = newDriver()) {
            var result = mcp.callTool(
                "get_stock",
                Map.of(
                    "sku", "DOES-NOT-EXIST",
                    "warehouseCode", "HCM"
                )
            );
            assertTrue(result.isError());
        }
    }
}
~~~

Two concrete test subclasses can instantiate **McpTestDriver** pointing to the MVC or Flux server. The driver manages connection/negotiation, credentials, teardown, and protocol revision. **Do not use a live model to test the JSON-RPC wire contract.**

### 20.2. Parity Compares Semantics, Not Internals

| Observation | Must Be Equivalent? | Reason |
|---|---|---|
| Published tool names and input/output schemas | Yes, for the same business version. | Application contract. |
| availableQuantity for the same fixture | Yes. | Business output cannot depend on MVC/Flux. |
| Tenant/warehouse permissions | Yes. | Security invariant. |
| Business error taxonomy | Yes. | Callers expect identical meaning. |
| HTTP methods/headers for same revision | Yes. | Transport contract. |
| JSON vs. SSE when both fit spec | Not necessarily identical. | Negotiation permits two valid forms. |
| Thread names/schedulers | No. | Implementation details. |
| TCP chunk boundaries | No. | Not an application contract. |
| Exact per-request latency | Need not match. | Compare against individual SLAs. |
| Disconnect cleanup | Equivalent outcome. | Neither may leak. |
| GET/DELETE if unsupported by mode | Per capability/mode. | Do not force optional behavior. |

**Proper parity tests** verify invariants relied upon by MCP Clients and users. **Bad parity tests** compare raw JSON strings, JSON key order, TCP chunk sizes, or internal exception names.

## 21. WebMVC/WebFlux Streamable HTTP Test Matrix

Each case should record **protocol revision, mode, request, expected outcome, and evidence**. **BOTH** means run on both MVC and Flux; runtime-specific checks are labeled individually.

| ID | Scenario | Runtime | Expectation |
|---|---|---|---|
| **H01** | Server boots on RANDOM_PORT. | BOTH | Real socket, valid port. |
| **H02** | MCP endpoint on exact path. | BOTH | Proper routing, no admin path leaks. |
| **H03** | Protocol setup/discovery on target revision. | BOTH | SDK negotiates successfully. |
| **H04** | Wrong protocol revision. | BOTH | Rejection/compat behavior matches contract. |
| **H05** | Valid POST tools/list. | BOTH | Accurate tools catalog. |
| **H06** | POST tools/call get_stock. | BOTH | Exact availableQuantity. |
| **H07** | Valid write tool reserve_stock. | BOTH | Single reservation when authorized. |
| **H08** | resources/read if capability present. | BOTH | Valid URI and authorized content. |
| **H09** | prompts/get if capability present. | BOTH | Valid prompt, no data leak. |
| **H10** | Paginated tools/list/cursor. | BOTH | Collects within bounds. |
| **H11** | Unknown JSON-RPC method. | BOTH | Proper error, no hang. |
| **H12** | tools/call with unknown tool name. | BOTH | Distinct from method not found. |
| **H13** | Malformed JSON. | BOTH | Proper error, handler not invoked. |
| **H14** | Wrong Content-Type. | BOTH | Reject/behavior per contract. |
| **H15** | Accept for JSON/SSE. | BOTH | Proper response negotiation. |
| **H16** | Notification without ID. | BOTH | Does not expect bogus JSON-RPC reply. |
| **H17** | Input missing required field. | BOTH | Validation error, no side effects. |
| **H18** | Wrong type for quantity. | BOTH | Rejected per schema. |
| **H19** | structuredContent violates outputSchema. | BOTH | Client detects violation. |
| **H20** | Tool returns isError:true. | BOTH | Does not mark transport DOWN. |
| **H21** | JSON-RPC error in HTTP response. | BOTH | Classified at the right layer. |
| **H22** | POST returns SSE when supported. | BOTH | Proper framing/parsing. |
| **H23** | GET SSE when supported. | BOTH | Receives stream and cleans up. |
| **H24** | DELETE session when supported. | BOTH | Terminates and cleans up. |
| **H25** | Stateless mode without session. | BOTH | Does not require absent header. |
| **H26** | Stateful mode with session. | BOTH | Session ID matches contract. |
| **H27** | Forged/expired session. | BOTH | Cannot access state. |
| **H28** | User B uses session A. | BOTH | Cannot escalate to A's privileges. |
| **H29** | Client proactively closes SSE. | BOTH | Stream cleans up. |
| **H30** | SSE event #1 arrives before gate #2 opens. | BOTH | Flushing verified. |
| **H31** | Slow SSE client reader. | BOTH | Bounded buffers/queues. |
| **H32** | Multiple concurrent SSE streams. | BOTH | Concurrency bounded. |
| **H33** | Missing token on protected endpoint. | BOTH | Auth policy rejects. |
| **H34** | Wrong issuer/audience token. | BOTH | Never reaches business logic. |
| **H35** | Read-only user calls reserve_stock. | BOTH | No reservation written. |
| **H36** | Tenant A reads Tenant B's resource. | BOTH | Object access denied. |
| **H37** | Disallowed Origin/Host. | BOTH | Rejected per threat model. |
| **H38** | Spoofed Forwarded header. | BOTH | Does not spoof principal/URL. |
| **H39** | HTTP 503 from dependency. | BOTH | Bounded retry/breaker. |
| **H40** | HTTP 429. | BOTH | No retry storm. |
| **H41** | Connection refused. | BOTH | Bounded deadline. |
| **H42** | Connection reset mid-response. | BOTH | Never parsed as fake success. |
| **H43** | Slow backend exceeds deadline. | BOTH | Timeout/cancel/cleanup. |
| **H44** | Write tool commits then response lost. | BOTH | UNKNOWN/reconciliation. |
| **H45** | Server restart/reconnect. | BOTH | Discovery/catalog refresh. |
| **H46** | tools/list_changed when supported. | BOTH | Refreshes per capability. |
| **H47** | Lost notification. | BOTH | Reconnect/TTL fallback. |
| **H48** | Duplicate tool name on another server. | BOTH | Routes to exact serverId. |
| **H49** | One MCP Server fails, others healthy. | BOTH | Does not take down all servers. |
| **H50** | Concurrent read tool calls. | BOTH | Request IDs do not mix. |
| **H51** | Two concurrent principals. | BOTH | Security contexts do not mix. |
| **H52** | Very large response/payload. | BOTH | Byte/memory limits hold. |
| **H53** | Client disconnects mid-processing. | BOTH | Cleanup and accurate side effects. |
| **H54** | Servlet async emitter timeout. | WebMVC | Emitter/slot cleaned up. |
| **H55** | Servlet async context propagation. | WebMVC | No cross-tenant leak. |
| **H56** | Bounded Servlet executor under slowdown. | WebMVC | No starvation beyond SLA. |
| **H57** | Reactive cancel propagation. | WebFlux | Publisher/stream cleaned up. |
| **H58** | WebFlux event-loop blocking probe. | WebFlux | Event loop not starved. |
| **H59** | Reactive overflow/backpressure. | WebFlux | Bounded memory. |
| **H60** | WebFlux context across scheduler switch. | WebFlux | No principal mix-up. |
| **H61** | Shutdown while SSE streams remain open. | BOTH | Graceful drain/cleanup. |
| **H62** | Run tests in reversed order. | BOTH | No shared-state dependency. |

You do not have to run all **62 tests** on every commit. Split fast vs. slow tiers by risk, while keeping core contracts, authorization, business logic, and critical transport faults in regular CI.

## 22. Organizing Test Suites and Data for Reuse

~~~text
mcp-integration-tests/
  contract/
    ToolContractTestSuite
    ResourceContractTestSuite
    PromptContractTestSuite
    ProtocolErrorTestSuite
  http/
    HttpHeadersTestSuite
    SseStreamTestSuite
    SessionLifecycleTestSuite
    AuthorizationTestSuite
  webmvc/
    MvcRealHttpTest
    MvcServletAsyncTest
    MvcFilterSecurityTest
  webflux/
    FluxRealHttpTest
    FluxCancellationTest
    FluxBackpressureTest
  faults/
    TimeoutAndResetTest
    RestartAndReconnectTest
    UnknownCompletionTest
  fixtures/
    StockDataFixture
    TestIdentityFixture
    McpTestDriver
    ControlledEventSource
~~~

This is a **suggested organizational layout**, not files pre-created or bundled in Spring AI.

### 22.1. Test Isolation

- Give each test its own tenant/test ID or controlled database reset.
- Use distinct requestIds or idempotency namespaces per test.
- Close streams/subscriptions/sessions during teardown.
- Use RANDOM_PORT instead of hardcoded ports.
- Avoid unreset singleton fake repositories across classes.
- If running in parallel, partition data or intentionally serialize shared suites.
- Use latches/barriers and bounded polling rather than relying solely on Thread.sleep.
- Enforce finite timeouts on every network test so CI never hangs.

### 22.2. Test Identity Provider

To test JWT issuer/audience/signature checks, use a test identity provider, JWKS fixture, or dedicated test key pair. Never use production credentials. If production uses a special proxy/IdP, add staging tests verifying forwarded headers/claims are processed properly.

### 22.3. Separating HTTP Errors from Business Logic with Deterministic Fixtures

~~~text
get_stock(SKU-18,HCM) -> availableQuantity=42
get_stock(UNKNOWN,HCM) -> business NOT_FOUND
reserve_stock(SKU-18,HCM,43,R1) -> INSUFFICIENT_STOCK
reserve_stock(SKU-18,HCM,5,R2) -> SUCCEEDED
~~~

Place these fixtures in the shared application service so MVC and Flux never run divergent rules. When parity FAILs, it becomes easy to tell adapter/transport bugs apart from backend data issues.

## 23. CI Pipeline, Observability, and Outcome Classification

### 23.1. Pipeline Tiering

| Stage | Tests | Goal |
|---|---|---|
| Every commit | Domain/unit and adapter/component. | Fast feedback without sockets/models. |
| Pull request | Real HTTP WebMVC + WebFlux core contracts. | tools/list/call, security, schema, JSON-RPC. |
| Critical PR | DB transactions, SSE lifecycle, selected fault tests. | Races, leaks, timeouts. |
| Pre-release | Full parity, proxy/TLS/staging security, slow consumers. | Production-like topology. |
| After Spring AI/MCP SDK upgrade | Protocol/version matrix. | Contract drift and auto-config changes. |
| Scheduled | Soak/reconnect and live-model evaluation if needed. | Long-term leaks / AI quality. |

Never rely on one giant live-model test as the sole quality gate. It cannot replace deterministic assertions on protocol, auth, and storage.

### 23.2. Observability Signals

| Conceptual Metric | Meaning |
|---|---|
| **activeMcpConnections** | Number of active MCP connections. |
| **activeSseStreams** | Open streams, verifies cleanup. |
| **mcpRequestLatency** | Latency per method/server. |
| **mcpHttpStatusCounts** | Status classes per endpoint. |
| **mcpJsonRpcErrorCounts** | Protocol/method/params errors. |
| **mcpToolErrorCounts** | Business isError; separate from transport. |
| **mcpTimeouts** | Transport/backend deadlines. |
| **mcpCanceledStreams** | Cancellations/cleanups. |
| **mcpSessionCount** | When stateful. |
| **mcpConnectionPoolUsage** | Socket/pool saturation. |
| **mcpAuthDeniedCounts** | Authentication/authorization denials. |
| **mcpUnknownCompletions** | Write tools with unverified outcomes. |

These names are **conceptual application metric suggestions**, not default names guaranteed by Spring AI starters. Logs need correlation IDs without raw tokens, sensitive session IDs, or user payloads.

### 23.3. PASS, FAIL, and NOT_APPLICABLE

~~~text
Scenario: GET SSE stream
Protocol target: pinned revision
Server mode: stateless
Capability: unsupported in this deployment
Result: NOT_APPLICABLE
Reason: server does not implement GET stream in this mode
Evidence: validated configuration + supported-method behavior
~~~

**Never turn SKIPPED into PASS.** If a capability is required by product specifications yet unimplemented, the outcome must be FAIL/BLOCKER, not NOT_APPLICABLE.

### 23.4. Consistent Dependency Baseline

When upgrading the MCP SDK, WebFlux may change behavior while WebMVC does not, or vice versa. Record **Spring AI version, Boot/Security, MCP Java SDK, protocol revision, and server mode** for every parity run. If the two runtimes run different releases, do not blame the frameworks for version drift.

## 24. Hands-On Exercise: WebMVC/WebFlux MCP Server Pair

Prepare **two test applications** sharing the same business service:

- **warehouse-mcp-mvc**: Spring MVC/Servlet transport.
- **warehouse-mcp-flux**: Spring WebFlux/reactive transport.

Both expose tools **get_stock**, **reserve_stock**, a policy resource, and an illustrative prompt when supported by the SDK/revision. Tests use mock data, never production secrets or customer records.

### 24.1. Part A — Core Contract

1. Lock Spring AI, Boot, MCP Java SDK, and protocol revision versions.
2. Pick the matching starter/transport without mixing web application types.
3. Start each server on RANDOM_PORT and seed SKU-18 available=42.
4. Use a real MCP Client test to connect/negotiate under the target revision.
5. Verify tools/list returns accurate names and schemas.
6. Call get_stock, parse structuredContent, and assert 42.
7. Call tools missing SKU/quantity and verify error mapping.
8. Test resources/read and prompts/get if advertised.
9. Compare parity between MVC and Flux on the same fixture.

### 24.2. Part B — HTTP/SSE/Session

1. Use raw HTTP or WebTestClient to check Content-Type/Accept/headers.
2. Test JSON request responses and SSE when supported by transport.
3. Use a latch gating event #2 behind event #1 to verify flushing.
4. Close streams and assert active streams return to baseline.
5. If stateful, create two sessions and test isolation.
6. If stateless, test independent requests without sessions.
7. For unsupported GET/DELETE, record NOT_APPLICABLE with reason.
8. Add proxy tests if production uses SSE buffering/ingress.

### 24.3. Part C — Security and Deliberate Faults

1. Test missing token and wrong issuer/audience.
2. Read-only staff calls reserve_stock → zero DB writes.
3. Two concurrent tenants → zero mixed results.
4. Disallowed Origin → rejected per local HTTP policy.
5. Inject 503, 429, connection resets, timeouts, slow consumers.
6. Open multiple streams and close abruptly; verify cleanup.
7. WebMVC: test Servlet async lifecycle and security context propagation.
8. WebFlux: test reactive cancellation, event-loop blocking, and backpressure.
9. Simulate write tool committing then losing response; test idempotency/reconciliation.
10. Restart server and refresh MCP catalog per version.
11. Shut down one server and confirm others keep serving.
12. Verify logs/metrics contain no credentials or personal data.

### 24.4. Acceptance Criteria

~~~text
Criterion                                              | Expected Result
-------------------------------------------------------+----------------------------
Both runtimes boot on the right web stack              | PASS
Real HTTP RANDOM_PORT verified                         | PASS
Protocol setup/discovery matches revision              | PASS
tools/list and tools/call via real SDK                 | PASS
Input/output schemas and business results accurate     | PASS
JSON and SSE handled properly when supported           | PASS
Legacy SSE not mixed with Streamable HTTP              | PASS
Session/stateless matches configured mode              | PASS
401/403 and per-tool/per-resource auth enforced        | PASS
Origin/Host policy matches environment                 | PASS
WebMVC Servlet async cleanup                           | PASS
WebFlux cancellation/backpressure cleanup              | PASS
Timeouts and disconnects leave no hung resources       | PASS
Timed-out write tools never retried into duplicates    | PASS
No tenant/user/correlation ID mix-ups                  | PASS
Unsupported capabilities never marked PASS             | PASS
No live LLM required to verify wire contract           | PASS
Logs/metrics classify errors without leaking secrets   | PASS
~~~

## 25. Self-Check Questions

**Question 1.** Why is a passing MockMvc test not enough to conclude Streamable HTTP works?

**Hint:** MockMvc does not test TCP sockets, network SSE flushing, proxy buffering, disconnects, or lifecycle cleanup.

**Question 2.** Is a live LLM needed to test tools/list and tools/call?

**Hint:** No. Use an MCP Client SDK test sending deterministic requests, then assert JSON-RPC/results and side effects.

**Question 3.** Must WebMVC and WebFlux emit identical TCP chunk boundaries to achieve parity?

**Hint:** No. Contract, permissions, and business semantics must match; chunk boundaries and internal threads are not part of the contract.

**Question 4.** If a server does not support GET SSE in the chosen mode, should the GET test FAIL or be NOT_APPLICABLE?

**Hint:** If optional per product specs and unsupported per contract, record NOT_APPLICABLE; if mandatory, record FAIL/BLOCKER.

**Question 5.** Why should SSE tests not read until EOF?

**Hint:** Streams may be long-lived; use a bounded deadline, consume required events, then cancel/close.

**Question 6.** Does an MCP Session ID replace a Bearer token?

**Hint:** No. Session/state does not replace authentication/authorization.

**Question 7.** Does a client closing the connection after tools/call reserve_stock mean the backend did not commit?

**Hint:** No. You need an idempotency key or operation status lookup.

**Question 8.** Does a WebFlux endpoint succeeding on a single request prove it never blocks the event loop?

**Hint:** No. You need concurrency/slow-dependency tests and scheduler/event-loop observation.

**Question 9.** Why does @Transactional on a test method not roll back changes from a RANDOM_PORT HTTP request?

**Hint:** HTTP requests execute on separate server threads/transactions; you need explicit fixture resets.

**Question 10.** If the SDK changes initialize/session behavior in another revision, how should tests adapt?

**Hint:** Lock the protocol, use the matching driver, test the new lifecycle, and keep shared business/contract assertions intact.

## 26. Summary

1. **Streamable HTTP must be tested over real HTTP**, not only MockMvc/handler tests.
2. **WebMVC and WebFlux share contract goals yet differ in runtime behavior**: Servlet async/executors versus reactive cancellation/backpressure/event loop.
3. **Lock protocol revision and SDK**; initialize, sessions, GET/DELETE, SSE, and headers vary by version and mode.
4. **RANDOM_PORT tests real sockets** without simulating production proxies or TLS by default.
5. **MCP SDK client tests verify protocol compliance**, while raw HTTP/WebTestClient verify status/headers/stream lifecycles.
6. **JSON-RPC errors, tool isError, and HTTP auth errors are distinct**; never retry them as a single error class.
7. **SSE tests must check framing, flushing, cancellation, and cleanup**, not only Content-Type.
8. **Session IDs do not replace credentials**; stateless mode must not be forced to issue sessions.
9. **Security must be verified on both Servlet and reactive filter chains**, including tool/object-level permissions.
10. **Fault injection covers timeouts, 503/429, resets, restarts, slow consumers, and disconnects**.
11. **Timed-out write tools yield outcome UNKNOWN**, never blind retries; use idempotency/reconciliation.
12. **WebMVC tests must check executors/starvation/async ownership**, while WebFlux tests must check event-loop blocking, cancellation, and bounded buffers.
13. **Parity compares semantics/contracts**, not raw JSON strings, TCP chunks, or internals.
14. **Unsupported capabilities must be explicitly reported**, never turning skips into PASS.
15. **One failing MCP Server must not bring down healthy servers**, and partial results must be reported honestly.

When all these test layers are in place, **SPRING_AI_MCP** can reliably serve tools, resources, and prompts over **Streamable HTTP** on both **Spring WebMVC** and **Spring WebFlux**. **The goal is not identical runtime source code, but ensuring the MCP Client, ChatClient, and users receive the exact same valid, protected contract that recovers predictably and causes zero unintended side effects on failure.**
