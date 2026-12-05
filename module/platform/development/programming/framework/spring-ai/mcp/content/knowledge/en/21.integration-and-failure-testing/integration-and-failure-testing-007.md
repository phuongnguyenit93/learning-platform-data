# Simulating Timeouts, Network Drops, Malformed Responses, and Sudden Server Crashes

## Objectives and Starting Scenario

In **Spring AI MCP** (`SPRING_AI_MCP`), AI applications use an MCP Client to discover tools, read resources, fetch prompts, and expose tools to `ChatClient` via tool callbacks. Calls may travel over **STDIO** (a locally launched MCP Server process) or **Streamable HTTP** (an MCP Server running on another host/service). When healthy, both transports exchange consistent MCP/JSON-RPC messages; when faults hit, **symptoms, failure points, and recovery mechanisms** differ substantially.

For example, a customer-support assistant calls `get_order_status` to read order status and `create_return_request` to open a return request. If the network drops right after the server created the request yet before the response reached the client, the application **must not** blindly assume "request failed, I'll retry" and create a duplicate request. If a STDIO Server exits mid-tool-call, the client must capture the error, release resources, and restart only per policy. If the server returns malformed JSON, the client cannot equate that with a business error result.

In the **Integration Testing and Failure Scenarios** chapter, this lesson guides you through designing and executing deliberate tests for **four primary failure categories**:

1. **Timeouts:** slow startup, slow `initialize`, slow `tools/call`, incomplete responses, exceeding the user's time budget.
2. **Network drops:** connection refused, connection reset, cut HTTP/SSE streams, proxy packet loss, or unavailable downstreams.
3. **Malformed responses:** unparseable JSON, invalid JSON-RPC structure, mismatched request IDs, schema-violating content, STDIO stdout polluted by logs.
4. **Sudden server stops:** exit/crash during startup, mid-request, post-commit/pre-response, restarts, and reconnects.

After this lesson, you will know how to:

- Pick the **right testing layer** across unit, protocol contract, integration, transport failure, and chaos tests.
- Build **controllable test fixtures**, avoiding live production servers or live LLMs for every scenario.
- Inject faults across both the **MCP lifecycle** and tool execution, then verify outcomes, retries, and cleanup accurately.
- Distinguish **transport errors**, **JSON-RPC errors**, and **tool-level `isError`**.
- Write Java/JUnit tests for an HTTP fault endpoint, complementing real MCP SDK tests against a fixture server.
- Verify time budgets, concurrency, idempotency, access control, and `ChatClient` honesty when dependencies fail.
- Collect telemetry, define PASS/FAIL criteria, and produce reproducible failure reports.

> **Scope and APIs:** `spring.ai.mcp.client.*` properties, `McpSyncClient`/`McpAsyncClient` types, event handlers, exception mappings, and transport factories vary across Spring AI/MCP Java SDK versions. **JSON-RPC** snippets show protocol structure; **Java JDK/JUnit** snippets show fixtures ready for test projects; **pseudocode** steps are not guarantees of exact SDK method names. Lock protocol version, BOM, and SDK version before writing integration tests. Never run fault injection against production services or real customer data.

## 1. Viewing Faults Across the Full MCP Connection Lifecycle

Not every fault strikes at `tools/call`. An MCP connection typically progresses through:

~~~mermaid
flowchart LR
    Launch["Process launch / HTTP connect"] --> Init["initialize + capabilities"]
    Init --> Ready["notifications/initialized"]
    Ready --> Discover["tools/list, resources/list, prompts/list"]
    Discover --> Call["tools/call, resources/read, prompts/get"]
    Call --> Notify["Progress / notifications if supported"]
    Notify --> Result["Response or error"]
    Result --> Continue["More requests / shutdown / reconnect"]
~~~

This diagram is general: notifications are not mandatory for every operation, and `list`/`get` calls may happen multiple times per session. **Tests must target specific timing points**, because a server dying before initialize behaves completely differently from a server dying after committing a transaction.

### 1.1. Phase × Failure Matrix

| Phase | Timeout | Network/Pipe Drop | Malformed Response | Server Crash |
| --- | --- | --- | --- | --- |
| Launch/connect | Spawn/connection deadline exceeded | DNS/TCP unreachable | Invalid pre-handshake HTTP response | Process dies immediately on launch |
| Initialize | No initialize response | Stream breaks mid-handshake | Bad `protocolVersion`/capabilities/JSON | Server exits before ready |
| Discover | `tools/list` responds too slowly | Connection reset | `tools` not an array / bad schema | Crash while scanning registration |
| Tool call | Business logic exceeds deadline | Response lost mid-flight | Wrong `isError`/content/id shape | Crash before or after side effect |
| Notifications | Delayed progress | Stream severed | Notification with invalid `id`/payload | Server dies after 80% progress |
| Reconnect/shutdown | Shutdown hangs | Session/transport gone | Stale session metadata incompatible | Child process not reaped |

You do not need to test every cell over every transport. Select **plausible failure modes impacting your product**; for each selected cell, specify inputs, fault injection point, oracle, timeout bound, and cleanup criteria.

### 1.2. The Happy Path Is a Mandatory Baseline Control

Before injecting faults:

1. Start the MCP Server fixture and connect via the target transport.
2. `initialize` succeeds with compatible protocol version/capabilities.
3. Call `tools/list` and verify tool names/schemas.
4. Call a **read-only tool** with valid input; receive the response.
5. When needed, also call `resources/read` or `prompts/get` to confirm scope.
6. Close session/process cleanly and verify zero leaked threads/pipes/connections.

If the happy path does not PASS yet, a timeout test proves nothing about resilience: the failure may stem from bad config, auth, or SDK version mismatch rather than the injected fault.

## 2. Classifying the Three MCP Error Layers Properly

MCP builds on JSON-RPC, yet a **tool error** differs structurally from a **protocol error** and a **transport error**.

| Error Layer | Examples | Oracle to Check | Retry? |
| --- | --- | --- | --- |
| **Transport** | Connection refused, EOF, HTTP disconnect, timeout | Client returns no valid result; SDK surfaces connection/timeout failure | Only per policy, deadline, and idempotency |
| **JSON-RPC** | `error` with `code`/`message`, matching request ID | Structured protocol error | Usually do not retry invalid params/method |
| **Tool-level** | `tools/call` result with `isError:true` | Valid result envelope yet business/tool failure | Depends on operation; usually no blind retry |
| **Authentication/authorization** | HTTP 401/403; handler denial | Caller cannot bypass permissions | Never bypass via another token/server |
| **Malformed response** | Missing braces, wrong shape, wrong ID | Rejected by parser/schema/correlation | Classify as contract/transport; alert |

### 2.1. A Tool-Level Error Is Still a JSON-RPC Result

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order is not eligible for return."
      }
    ],
    "isError": true
  }
}
~~~

This response is **structurally valid for `tools/call`** when content matches the schema, even though the operation failed. A protocol-error test must not misclassify `isError:true` as broken JSON. Conversely, the application must not treat `HTTP 200 + result` as business success while ignoring `isError`.

### 2.2. JSON-RPC Protocol Error

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
~~~

This is an **error object**, distinct from `result`. Never assume every Java exception serializes to this exact code; the MCP SDK/transport layer and application policy dictate error mapping. Unit/contract tests should verify codes and payloads where mandated by protocol, while avoiding asserting that all business failures share one JSON-RPC code.

### 2.3. Truncated Responses Are Not Business Errors

~~~text
{"jsonrpc":"2.0","id":17,"result":
~~~

This is truncated JSON that cannot finish parsing. Clients should treat it as a **protocol/transport failure**, never return a `ToolResult` saying "success", and never feed parser stack traces into model context. If the server crashed after emitting this fragment, **side-effect status remains unknown**.

## 3. Building Fault-Injectable Fixtures

To pinpoint root causes cleanly, separate the **system under test** from the **fault generator**.

~~~mermaid
flowchart TB
    Test["JUnit / test orchestration"] --> Client["Spring AI application + MCP Client"]
    Client --> Fault["Fault adapter / proxy / fake endpoint"]
    Fault --> Server["MCP Server fixture"]
    Server --> Data["Fake backend / test database"]
    Test --> Fault
    Test --> Observer["Metrics, spans, process handles"]
    Test --> Data
~~~

### 3.1. Three Fixture Levels

| Fixture Level | When to Use | Example |
| --- | --- | --- |
| **Pure unit fake** | Testing exception mapping, retry, and timeout budgets | Fake gateway throwing controlled exceptions |
| **Protocol/transport fault fixture** | Testing parsers, HTTP/STDIO connections, sessions | Loopback HTTP emitting malformed JSON; STDIO child exiting |
| **Real MCP Server + proxy** | Testing real app/SDK under slow/broken networks | MCP Java SDK Server + Toxiproxy/netem or test proxy |

**Never use a mocked `McpSyncClient` alone as proof of integration PASS**: a mock can throw the expected exception without proving the SDK decodes wire errors or the transport releases resources. Conversely, full integration tests can be slower; pure unit tests remain valuable for checking taxonomies and policies.

### 3.2. Every Failure Scenario Needs Six Fields

~~~text
Scenario:
  phase: tools/call after initialize
  transport: Streamable HTTP
  fault: close TCP connection before complete response
  tool: get_order_status (read-only)
  oracle: no successful result; timeout/connection failure within bound
  cleanup: close client/session/proxy, no active requests remain
~~~

For **write tools**, add `backendStateBefore`/`backendStateAfter` and `idempotencyKey` to observe actual side effects. Never assert only that the client caught an exception.

## 4. Principles for Reproducible Fault Tests

Network tests turn flaky when relying on public DNS, developer laptop quirks, or `Thread.sleep` durations right next to timeout thresholds.

### 4.1. Choose Deterministic Controls

- Use **ephemeral localhost/loopback ports** allocated by the test runtime; never hardcode 8080/3000 in parallel runs.
- Use `CountDownLatch`/barriers/events to inject faults **after the server confirms request receipt**, rather than guessing after 200 ms.
- Use fake clocks/schedulers for **policy timers**, and real sockets/processes for integration transport tests.
- Enforce a **hard upper bound** on every await/join/test, including cleanup.
- Isolate OS/network-level tests in dedicated namespaces/containers—never alter networking on shared production hosts.
- Record seeds, versions, `protocolVersion`, and transport for reproducibility.
- Disable or fix automatic retries when observing a **single attempt**; test retries in dedicated tests.
- Never let tests touch production credentials, documents, or transactions.

### 4.2. Timing Margins and Race Conditions

Suppose a test expects:

~~~text
Client timeout: 100 ms
Fixture delay: 800 ms
Test outer deadline: 3 seconds
~~~

This separation reduces flakiness compared to a 100 ms timeout versus a 105 ms server delay. Even so, CI machines can stall; deadline tests should assert **timeout within a reasonable range**, not millisecond-exact timing.

### 4.3. Two Independent Forms of Evidence

In failure tests, always aim to inspect:

1. **Client-visible outcome:** exception/error/degraded response, latency.
2. **Server-side observed outcome:** request count, whether the handler ran, whether data committed, whether sessions remain active.

Checking only the client side cannot tell "request never sent" apart from "server committed yet response was lost".

## 5. Testing Timeouts: Which Timeout Fired?

| Deadline | Where It Occurs | Observability |
| --- | --- | --- |
| **Process startup** | STDIO launcher starting JAR/script | Process not ready; initialize not sent |
| **Connection timeout** | HTTP/TLS network | TCP/TLS handshake incomplete |
| **Initialize deadline** | MCP handshake | Capabilities never received |
| **List/get deadline** | `tools/list`/`prompts/get`/`resources/read` | Metadata/result not received |
| **Tool call deadline** | `tools/call` | Business logic may still be running |
| **Total user request** | ChatClient model + tools + final response | User may time out even after tool replied |
| **Shutdown deadline** | Closing client, process, stream | Risks leaking processes/threads if unbounded |

**Client-side timeout does not automatically cancel server work.** Once the client stops waiting, the backend may keep running or commit its transaction. For read tools, bounded retry may make sense; for write tools, verify status/idempotency before retrying.

### 5.1. Multi-Layer Time Budgets

~~~mermaid
gantt
    title Example 10-Second Request Budget
    dateFormat X
    axisFormat %s
    section Duration
    Model selects tool    :a, 0, 2
    Wait on bulkhead      :b, 2, 3
    MCP tool call         :c, 3, 7
    Model final response  :d, 7, 9
    Safety margin         :e, 9, 10
~~~

This illustrates budget allocation, not a promise that stages take exact sequential durations. If only 2 seconds remain in the user deadline, do not start a tool call with an 8-second timeout and wait. Permit acquisition and retries must fit inside the remaining deadline.

### 5.2. Testing a Slow Tool

Design a read-only tool fixture:

~~~text
@Tool or MCP tool specification: slow_lookup(recordId)

When invoked:
  - signal "handler entered"
  - wait on a test-controlled latch
  - once latch released, return a known result

Test:
  - client deadline is shorter than release time
  - assert timeout / no successful result
  - release latch in finally
  - assert in-flight count returns to zero after cleanup
~~~

In real Spring AI/MCP Java SDK builds, verify tool annotations and response APIs for your version. **Never ship test latches in production handlers.** Latches let tests synchronize exact fault timing rather than guessing with `sleep`.

### 5.3. Testing Timeout After Backend Commit

For `create_return_request`:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant DB as Test database
    C->>S: tools/call create_return_request(idempotencyKey=req-7)
    S->>DB: Commit return request
    DB-->>S: Commit succeeded
    Note over C,S: Test cuts/delays response
    C--xS: Client timeout
    C->>S: Query status/retry per idempotency policy
    S->>DB: Look up committed outcome
    DB-->>S: Original result, zero second write
    S-->>C: Known logical outcome
~~~

**Mandatory oracle:** the database contains **one** logical return request. The test fails if the client claims "definitely not written" or a retry inserts a second record. Without an idempotency/status API, the app must report **unverified status**, never fabricate definite failure.

## 6. Simulating HTTP Timeouts and Malformed Responses with Java JDK

To test transport/parsers, spin up an in-test **fault endpoint** using JDK `HttpServer` (`jdk.httpserver` module). This is not a full MCP Server; it merely emits mock responses simulating HTTP failures an MCP Client can encounter.

### 6.1. Mode-Switched Fixture

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

final class FaultyMcpHttpEndpoint implements AutoCloseable {
    enum Mode {
        DELAYED,
        MALFORMED_JSON,
        TRUNCATED_JSON,
        CONNECTION_CLOSED,
        HTTP_503,
        JSONRPC_ERROR
    }

    private final HttpServer server;
    private final ExecutorService workers =
            Executors.newFixedThreadPool(2);
    private final AtomicReference<Mode> mode =
            new AtomicReference<>(Mode.HTTP_503);

    FaultyMcpHttpEndpoint() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress(
                        InetAddress.getByName("127.0.0.1"), 0), 0);
        server.createContext("/mcp", this::respond);
        server.setExecutor(workers);
        server.start();
    }

    void mode(Mode next) {
        mode.set(next);
    }

    int port() {
        return server.getAddress().getPort();
    }

    private void respond(HttpExchange exchange) throws IOException {
        try {
            switch (mode.get()) {
                case DELAYED -> {
                    try {
                        Thread.sleep(800);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        return;
                    }
                    write(exchange, 200,
                            "{\"jsonrpc\":\"2.0\",\"id\":17,\"result\":{}}");
                }
                case MALFORMED_JSON ->
                        write(exchange, 200,
                                "{\"jsonrpc\":\"2.0\",\"id\":17,\"result\":");
                case TRUNCATED_JSON ->
                        write(exchange, 200, "{\"messages\":[");
                case CONNECTION_CLOSED -> exchange.close();
                case HTTP_503 ->
                        write(exchange, 503, "unavailable in test");
                case JSONRPC_ERROR ->
                        write(exchange, 200,
                                "{\"jsonrpc\":\"2.0\",\"id\":17," +
                                "\"error\":{\"code\":-32602," +
                                "\"message\":\"Invalid params\"}}");
            }
        } finally {
            exchange.close();
        }
    }

    private static void write(
            HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    @Override
    public void close() {
        server.stop(0);
        workers.shutdownNow();
    }
}
~~~

**Read the fixture's limitations carefully:**

- This is strictly an **HTTP fault injector**, not a server implementing MCP handshakes, capabilities, Streamable HTTP sessions, or SSE. It serves **raw HTTP/parser tests**; its `id=17` responses cannot stand in for a full MCP Server.
- `TRUNCATED_JSON` here sends a **complete HTTP body with incomplete JSON**, useful for testing JSON parsing. To test a **socket severed mid-payload**, use a proxy/raw TCP fixture or close the stream before sending the declared byte count.
- `DELAYED` returns a generic JSON-RPC structure that may not match the schema of whatever operation the MCP Client invoked; it tests **slowness**, not the `tools/call` contract.
- `CONNECTION_CLOSED` lets you observe disconnects, though HTTP libraries may raise different exception types or retry under certain rules. Assert the **failure class and absence of a valid result** rather than hardcoding exception names unless guaranteed by the SDK.
- The fixture uses **loopback and a fixed thread pool** inside isolated tests. `close()` stops the HTTP server and executor; wrap in `try-with-resources`.

### 6.2. JUnit Raw HTTP Tests

These test transport at the JDK `HttpClient` level, **not yet the MCP Java SDK**:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FaultyMcpHttpEndpointTest {

    private final HttpClient http = HttpClient.newHttpClient();
    private final ObjectMapper mapper = new ObjectMapper();

    private static HttpRequest request(int port) {
        return HttpRequest.newBuilder(
                        URI.create("http://127.0.0.1:" + port + "/mcp"))
                .timeout(Duration.ofMillis(100))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"jsonrpc\":\"2.0\",\"id\":17," +
                        "\"method\":\"tools/list\",\"params\":{}}"))
                .build();
    }

    @Test
    void delayedEndpointExceedsHttpDeadline() throws Exception {
        try (var fixture = new FaultyMcpHttpEndpoint()) {
            fixture.mode(FaultyMcpHttpEndpoint.Mode.DELAYED);

            assertThrows(HttpTimeoutException.class,
                    () -> http.send(
                            request(fixture.port()),
                            HttpResponse.BodyHandlers.ofString()));
        }
    }

    @Test
    void malformedJsonIsNotAValidMcpResponse() throws Exception {
        try (var fixture = new FaultyMcpHttpEndpoint()) {
            fixture.mode(FaultyMcpHttpEndpoint.Mode.MALFORMED_JSON);

            HttpResponse<String> response = http.send(
                    request(fixture.port()),
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertThrows(
                    com.fasterxml.jackson.core.JsonProcessingException.class,
                    () -> mapper.readTree(response.body()));
        }
    }

    @Test
    void http503IsNotSuccessfulMcpResult() throws Exception {
        try (var fixture = new FaultyMcpHttpEndpoint()) {
            fixture.mode(FaultyMcpHttpEndpoint.Mode.HTTP_503);
            HttpResponse<String> response = http.send(
                    request(fixture.port()),
                    HttpResponse.BodyHandlers.ofString());
            assertEquals(503, response.statusCode());
        }
    }
}
~~~

**Notes:** Jackson/JUnit dependencies must exist in your test project. `HttpTimeoutException` is expected from JDK `HttpClient` on the delayed fixture; once proxies, connection timeouts, or SDK wrappers are added, the outer exception may be wrapped. Thus the test above checks **JDK transport behavior**, whereas `McpSyncClient`/`McpAsyncClient` integration requires separate tests against your version's exception mapping.

### 6.3. Valid JSON Yet Violating the Contract

Do not test only JSON parsing. A server might return:

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "tools": "not-an-array"
  }
}
~~~

This JSON **parses cleanly**, yet violates the `tools/list` schema. Contract tests must catch the invalid `tools` type rather than treating "parse succeeded" as MCP success.

## 7. Malformed Responses: Taxonomy and Test Oracles

All of the following cases must be kept distinct:

| Failure | Fixture | Expected Outcome |
| --- | --- | --- |
| Unparseable JSON | Missing `}` or quote | Protocol parse error, content unused |
| Wrong JSON-RPC version | `"jsonrpc":"1.0"` | Rejected/contract failure |
| Wrong response ID | Request `id=17`, response `id=18` | Never matched to request 17 |
| Missing `id` in response | Response omits ID | Never treated as valid request response |
| Both `result` and `error` present | Ambiguous JSON-RPC response | Rejected per JSON-RPC |
| Both `result` and `error` absent | Incomplete response shape | Rejected |
| `tools/list` has string `tools` | Invalid MCP schema | Contract failure |
| `tools/call` `content` wrong type | `content` not an array | Contract failure |
| `prompts/get` invalid `messages` | Bad role/content shape | Contract failure |
| `resources/read` invalid content | Bad URI/MIME/blob/text | Contract failure |
| Invalid UTF-8 | Malformed byte sequence | Decoder/transport error |
| Unexpected Content-Type | Endpoint returns HTML instead of MCP | Transport/protocol error |
| Oversized response body | More MB than policy allows | Bounded receive / early rejection |
| Notification carrying `id` | Server sends malformed event | Never matched as RPC response |
| Unknown progress token | Event belongs to no request | Ignored/quarantined and logged safely |
| Truncated HTTP stream | TCP closes before all bytes arrive | Transport error; request outcome uncertain |
| STDIO banner/logs | `Starting server...` on stdout | Protocol parser rejects as non-JSON-RPC |

### 7.1. Mismatched Response IDs During Concurrent Calls

Suppose two requests are in flight:

~~~text
Client sends:
  id=17 -> get_order_status(A)
  id=18 -> get_order_status(B)

Fault fixture:
  Returns A's result with id=18.
~~~

If a client relies on arrival order instead of correlation IDs, it could hand order A's status to caller B—a **critical data leak**. Tests must ensure responses are never swapped or leaked across tenants. While compliant SDKs manage IDs, integration tests on application bridges must still verify they never mis-cache or copy responses across calls.

### 7.2. JSON-RPC Notifications Have No ID

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "work-17",
    "progress": 2,
    "total": 4
  }
}
~~~

This is a valid notification per contract, not a completion response. Clients must not treat progress 4/4 as proof `tools/call` succeeded or a transaction committed.

### 7.3. Avoid Fake "Success" on Parse Errors

Anti-pattern:

~~~java
// DO NOT DO THIS:
// try { return parseToolResponse(body); }
// catch (Exception e) { return new ToolResult("OK"); }
~~~

When a response is corrupted, **the outcome is unverifiable**. Adapters must report a structured error, preserve the correlation ID, never fabricate success, and never pass raw exception stack traces or sensitive response fragments into model context.

## 8. Simulating Network Drops on Streamable HTTP

There is no single kind of "network outage". Cuts at different points produce different consequences:

1. DNS failure / TCP connection refused.
2. TLS handshake failure or invalid certificate.
3. Connection closed before the request finishes sending.
4. Proxy cuts connection after the request reached the server yet **before the server replied**.
5. Streamable HTTP/SSE stream severed mid-delivery of multiple events.
6. Client holds an old MCP session ID after the server restarted and lost sessions.
7. Network recovers while access tokens or capabilities have changed.

### 8.1. Packet Loss / Reset Diagram

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant P as Fault proxy
    participant S as MCP Server
    C->>P: POST /mcp tools/call
    P->>S: Forward request
    S->>S: Execute handler
    Note over P,S: Test triggers TCP reset / cut response
    S-->>P: Result
    P--xC: Connection closed
    Note over C: Outcome unknown, never assume rollback
~~~

**Distinguish** cutting the request before the server receives it from cutting the response after the server processed it. Both look identical from the client's viewpoint, yet their side-effect states are completely different.

### 8.2. Fault-Injection Tools

- **Toxiproxy**: TCP proxy controlling latency, bandwidth, and resets/cuts via API; ideal for integration tests with TCP dependencies.
- **Linux `tc netem`**: packet delay/loss/reordering inside an isolated test network namespace; requires OS privileges, never run on production hosts.
- **Testcontainers + proxy**: spins up MCP Server, database, proxy, and isolated network in CI where supported.
- **Custom Java HTTP server**: great for statuses/malformed JSON/delays, though does not emulate full TCP/network stacks.
- **MockWebServer/WireMock**: great for scripted HTTP responses; watch streaming behavior and real SDK transport compatibility.

Never assume "we used Toxiproxy" implies **MCP protocol compatibility**: a proxy only alters network behavior, while a real MCP Server must still handle handshakes, sessions, and JSON-RPC.

### 8.3. Response-Cut Test Pseudocode

~~~text
start real MCP Streamable HTTP Server on isolated test port
start TCP proxy forwarding to that server
configure MCP Client URL = proxy URL
initialize client; verify tools/list

block server tool on test latch after it receives tools/call
issue get_order_status asynchronously
await "handler entered" event
enable proxy downstream->client connection cut
release handler latch

assert no valid CallToolResult is delivered
assert client finishes/fails within bounded deadline
assert in-flight and proxy connections eventually drain
assert logs contain correlationId, not raw tokens/payloads
~~~

These commands are **test workflow pseudocode**, not guaranteed Toxiproxy Java APIs. Toxic names, close handling, and request arrival timing vary by version. Tests should watch a **server-side handler counter/latch** to verify the exact cut point.

### 8.4. Connection Recovery

After network recovery, never assume an old MCP Client still holds a valid session:

- Follow transport/SDK lifecycle/reconnect semantics.
- If needed, create a new client/session and rerun `initialize`.
- Reload `tools/list`/`prompts/list`/`resources/list` when caches are no longer trustworthy.
- Validate tokens/authorization on new HTTP requests.
- Never reuse old progress tokens or request IDs as proof an operation is still alive.
- For write tools, **check the committed outcome** before retrying.

## 9. Testing STDIO: Processes, Pipes, and Stdout

Over STDIO, an MCP Server is normally launched by the client as a child process. There is no TCP socket between local processes in standard STDIO; the equivalent of a "network drop" is **closed pipes, EOF, child process death, or reader/writer errors**.

### 9.1. Characteristic Failures

| Failure | How to Inject in Test | Oracle |
| --- | --- | --- |
| Missing executable | Intentionally invalid test path | Startup error, never hangs forever |
| Missing execute permission | Run file lacking executable bit | Classified spawn failure |
| Server ignores stdin | Child opens yet never reads | Initialize deadline/timeout |
| Server never writes stdout | Child blocks indefinitely | Timeout; process cleanup |
| Server prints banner to stdout | `System.out.println` before JSON-RPC | Parse/protocol error |
| Server logs to stderr | Bounded writes to stderr | Does not break JSON-RPC stdout |
| Server crashes before initialize | Child exits non-zero at startup | Fails fast, no phantom session |
| Server crashes mid-tool-call | Force exit after handler entry | Pending call fails, no hang |
| Child closes stdout without exiting | Close output stream | EOF/transport termination |
| Parent skips draining stderr | Child writes heavy stderr | Test catches pipe/backpressure deadlock |
| Client shutdown | Close stream / terminate child | Zero orphan processes remain |

### 9.2. A Simple Java STDIO Fault Fixture

To test **startup-phase faults**, use a test child class (not a valid MCP Server):

~~~java
public final class BrokenStdioStartupFixture {

    public static void main(String[] args) {
        String mode = args.length == 0 ? "crash" : args[0];

        switch (mode) {
            case "crash" -> {
                System.err.println("test fixture: startup crash");
                System.exit(23);
            }
            case "banner" -> {
                // Intentionally pollutes the protocol stream in tests.
                System.out.println("Starting example MCP server...");
                System.out.flush();
                System.exit(24);
            }
            case "silent" -> {
                try {
                    Thread.sleep(3_000);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            }
            default -> System.exit(25);
        }
    }
}
~~~

This class is strictly a **negative test fixture**. Never deploy it as an MCP Server. The `crash`, `banner`, and `silent` modes verify the client **catches startup/initialize faults and cleans up the process**, not `tools/call` on an initialized server.

### 9.3. Java Process Control in a Test Harness

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class StdioProcessProbe {

    static int runCrashFixture(Path javaExecutable,
                               String classpath)
            throws IOException, InterruptedException {

        Process process = new ProcessBuilder(
                javaExecutable.toString(),
                "-cp", classpath,
                "BrokenStdioStartupFixture", "crash")
                .start();

        try {
            if (!process.waitFor(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "Crash fixture did not exit within deadline");
            }
            return process.exitValue();
        } finally {
            if (process.isAlive()) {
                process.destroy();
                if (!process.waitFor(1, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                }
            }
        }
    }
}
~~~

This is a **minimal process harness** intended only for fixtures that do minimal I/O. For real servers, **consume stdout/stderr with bounded drains**, manage process descendants, and close pipes to avoid deadlocks. `Process.destroyForcibly()` targets only that process and **does not guarantee killing its child processes**; when a test server spawns descendants, use OS/process-tree cleanup or containers/sandboxes.

### 9.4. Crashing Mid-Tool-Call Needs a Real MCP Server Fixture

After `initialize` and `tools/list` succeed:

~~~text
Given:
  MCP STDIO server fixture exposing tool "read_item"
  Handler signals "started" via a test-controlled channel on entry
  Client has initialized and invoked tools/call

When:
  Test harness receives "started"
  Harness terminates child process or triggers controlled crash

Then:
  Pending call terminates with transport/process failure within deadline
  No fabricated CallToolResult success
  Pipes/process resources are cleaned up
  Client restarts only under a bounded policy, never looping endlessly
~~~

This is **test workflow pseudocode**. Use a separate control channel (test IPC, marker file in temp dir, or test-only HTTP control endpoint) to signal handler entry; **never print that signal onto MCP stdout**, as that would invalidate the test.

## 10. Sudden Server Stops: Four Distinct Timing Windows

| Crash Timing | Risk | Expectation |
| --- | --- | --- |
| Before initialize | Client lacks a valid session | Startup failure, zero tool calls sent |
| After initialize, before request | Old catalog/session no longer usable | Detect EOF/reconnect and refresh |
| Mid-read-only tool | Result never received | Timeout/failure; controlled retry |
| After write commit, before response | Side effect exists yet client is unaware | No blind retry; reconcile/idempotency |

### 10.1. Never Assume a Server Restart Is a Continuation

A fresh STDIO server process does not retain in-memory state from the dead process; a restarted HTTP MCP Server may likewise lose sessions/caches. When the client reconnects:

- Re-run handshake/capabilities per version.
- Reload catalogs if needed.
- Never correlate new responses against old request IDs.
- Stop sending progress for operations whose state is no longer known.
- Long-running jobs must rely on **durable job IDs** if they must survive restarts.

### 10.2. Restart Backoff and Caps

If a STDIO Server crashes immediately at startup while the client restarts nonstop with zero delay:

~~~text
Crash -> restart -> crash -> restart -> ...
~~~

the app can burn CPU, logs, and memory, or trigger downstream rate limits. Enforce:

- A finite retry/restart budget.
- Exponential backoff + jitter.
- Circuit breakers/cooldowns for unhealthy dependencies where appropriate.
- Alerts beyond a failure threshold without hiding root causes.
- Disable auto-restart on permanent configuration errors (missing binary, bad credentials).

Never force a breaker OPEN on business errors; never restart a server to "fix" HTTP 403 or `isError=true` caused by invalid input.

### 10.3. Verifying Crashes Leave No Corrupted Data

An integration test should use a **test database** with real transactions or a fake backend recording commit markers. When killing the process at multiple checkpoints:

~~~text
checkpoint A: before validating request
checkpoint B: after validation, before transaction
checkpoint C: before commit
checkpoint D: after commit, before MCP response
checkpoint E: after full response was sent
~~~

At each checkpoint, inspect backend state. If state at D is "committed", the client cannot assume "failed action" just because the socket/pipe broke. This is the single most critical check in failure testing for side-effecting tools.

## 11. Spring AI MCP Client Integration Testing

A typical Spring AI flow looks like:

~~~text
ChatClient
  -> model requests tool name / arguments
  -> ToolCallback (or ToolCallbackProvider)
  -> selected MCP Client
  -> MCP transport and session
  -> server tool handler
  -> CallToolResult or failure
~~~

In failure tests, you must **know exactly which callback carried the call**. If the app has two connections both exposing `search`, never inject a fault on one server while observing a response from the other and declare PASS.

### 11.1. Illustrative Configuration

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 3s
        streamable-http:
          connections:
            orders:
              url: http://127.0.0.1:18081/mcp
~~~

`127.0.0.1:18081` and `request-timeout` here are **examples** and must not be hardcoded in CI. In real code, use ports assigned by fixtures/proxies, injecting URLs into the application context or dynamic properties before client creation. Verify property names and timeout semantics against your Spring AI starter version.

### 11.2. Testing the SDK Client Without ChatClient

Before testing the model layer:

~~~text
start MCP Server fixture
create McpSyncClient/McpAsyncClient with test transport
client.initialize()
assert tools/list contains expected tool

inject fault before tools/call
invoke tool through SDK client
assert timeout/transport/protocol outcome correctly classified
assert no lingering in-flight call after cleanup

client.close() (or version-specific lifecycle close)
stop fixture and release ports/processes
~~~

This is **pseudocode**, as method overloads and close APIs change across versions. Ensure initialization finishes **before triggering the fault** when testing `tools/call`; otherwise you only test handshake failure.

### 11.3. Testing the ChatClient Bridge with a Stub Model

A live LLM may choose another tool, skip tool calling, or retry calls depending on context, making fault tests unstable. A **stub model** should emit a deterministic tool call:

~~~text
model output:
  function/tool name = get_order_status
  arguments = {"orderId":"TEST-ORDER-1"}

fault:
  orders MCP returns invalid JSON during tools/call

expected application outcome:
  no fabricated order status
  safe user-facing error message / explicit failure
  no backend side effect
  trace says MCP_PROTOCOL_INVALID_RESPONSE
~~~

This proves **integration from model tool-calling to the MCP Client** without calling an external model provider. Use Spring AI test stubs/fixtures appropriate to your version. Never assume `ChatClient` automatically turns every exception into a built-in safe fallback.

### 11.4. Verifying Tool Callbacks Are Not Bypassed

If your application wraps callbacks with a circuit breaker, bulkhead, or guard such as `GuardedMcpToolCallback`, integration tests must prove `ChatClient` actually invokes the **guarded** callback rather than an unwrapped callback registered by auto-configuration. Measure requests hitting the server while the breaker is OPEN: if counts still rise, the guard is miswired.

## 12. Retry Policies and Idempotency During Outages

No single retry strategy fits every MCP method.

| Operation | After Timeout / Network Reset | Reason |
| --- | --- | --- |
| `tools/list` | Bounded retries allowed | Discovery is normally side-effect-free |
| `resources/read` | Retriable if policy permits | Read-only, though check freshness/auth |
| `prompts/get` | Retriable when deterministic | Templates may depend on tenant/data |
| `get_order_status` | Bounded retries allowed | Read-only per domain contract |
| `create_return_request` | Only with idempotency/reconciliation | Has side effects |
| `approve_refund` | Avoid automatic retries | Financial and approval risk |

### 12.1. "At Least Once" Does Not Mean "Exactly Once"

When a client retries, the server may receive **multiple attempts**. An MCP request ID or `progressToken` is not a **business idempotency key**. For write tools, an idempotency key must be bound to:

- Authenticated actor/tenant.
- Operation name and normalized payload.
- Business object/transaction.
- Committed outcome or in-progress state.
- Retention window covering the retry window.

Never treat a key string generated by the model as proof of authorization.

### 12.2. Testing Duplication After Lost Responses

~~~text
given:
  request has idempotencyKey = "test-return-17"
  server applies write and commits
  fault proxy drops only the response

when:
  client records outcome as UNKNOWN
  workflow queries status or retries with same key and payload

then:
  database has one logical return request
  repeated request returns stored/consistent outcome
  no second mutation or double charge
~~~

Even read-only retries must respect concurrency limits, deadlines, and rate limits. Stacking two independent retry layers can trigger a **retry storm** right as the server recovers.

### 12.3. When Must You Never Retry?

- Invalid arguments/schema or unknown method/tool name without version negotiation/fix.
- HTTP 401/403 without restoring valid credentials/scopes; never escalate to a stronger service account to "fix" it.
- Business state denials such as "order ineligible".
- Write operations lacking idempotency and outcome verification.
- Caller-cancelled requests or expired user approvals.

Never fail over to another server sharing the same tool name to bypass a security decision or data boundary.

## 13. Circuit Breakers, Bulkheads, and Fault Injection

Fault integration tests verify that resilience guards are **actually active**, not merely sitting in YAML or annotations.

### 13.1. Example Scenario

~~~text
orders-mcp:
  maxConcurrentCalls = 4
  requestTimeout = 2s
  breaker opens after enough infra failures

catalog-mcp:
  separate bulkhead and breaker

test:
  make orders calls timeout repeatedly
  assert orders breaker opens according to window config
  next orders call is rejected locally (no downstream request)
  catalog calls still succeed within their SLO
~~~

**Thresholds are illustrative.** A circuit breaker must not open on business `isError:true`, invalid JSON Schema, HTTP 401/403, or local `BulkheadFullException` if policy tracks only server health. Wrap the right invocation boundary; never instantiate a fresh breaker per call.

### 13.2. Testing Saturation/Timeout Permit Cleanup

For a semaphore bulkhead capped at 4:

1. Send 4 read-only calls to the server and hold them on a latch.
2. Send a 5th call; with `maxWaitDuration=0`, verify it fails fast.
3. Cut the connection of one of the 4 calls.
4. Release the latch and await cleanup.
5. Verify available permits return to the exact baseline without leaking.

A timed-out SDK future does not guarantee the backend task stopped, yet **client bulkhead permits** must follow the decorator's contract. If permits fail to release when a pipeline terminates, subsequent requests stay blocked forever.

### 13.3. Multiple Replicas

A concurrency cap inside one JVM is not a global system cap. With 5 replicas × 4 permits, downstream can see **20** concurrent requests. Capacity tests must account for replica totals or add server-side admission controls.

## 14. Error Responses to ChatClient and Users

An AI application must never hide the fact that required data could not be verified. For example, when `get_order_status` times out:

> Unable to verify order status right now because the lookup service did not respond. I have no confirmation that the order has been delivered or refunded; please try again later or check through an official channel.

That is **honest degraded mode**. Avoid:

- Guessing "the order was delivered" from stale unverified context.
- Injecting raw stack traces, bearer tokens, internal connection URLs, or SQL into prompts.
- Automatically calling another write tool to "compensate" for a failed read tool.
- Switching to a different MCP Server holding different tenant/authorization scopes.
- Claiming "completed" when the response was severed and business state is unknown.

### 14.1. Application-Side Error Taxonomy

~~~text
MCP_CONNECTION_FAILED
MCP_INITIALIZE_TIMEOUT
MCP_CALL_TIMEOUT
MCP_PROTOCOL_INVALID_RESPONSE
MCP_SESSION_LOST
MCP_SERVER_EXITED
MCP_TOOL_BUSINESS_ERROR
MCP_AUTH_REJECTED
MCP_LOCAL_OVERLOAD
MCP_UNKNOWN_WRITE_OUTCOME
~~~

These are **application error categories**, not standard JSON-RPC codes. Each category should define:

- Log/metric emission and correlation ID.
- Safe message for the user/model.
- Retry policy or "no retry".
- Cleanup/reconnect behavior.
- Indicator of possible side effects.

### 14.2. Classify at the Right Layer

HTTP 503 is not MCP `isError:true`. A socket EOF is not a JSON-RPC error object. A JSON parse failure is not business "order not found". A clean adapter never turns **infrastructure failures** into **negative business facts**.

## 15. Security During Failure Testing

Fault injection can accidentally create dangerous side effects even in test environments:

- A server fixture logging full `Authorization` headers/tokens on exception.
- Core dumps retaining secrets in memory.
- Tests cutting network access on a shared machine and disrupting other services.
- Tests killing by ambiguous PID/name and stopping user processes.
- Retrying write tools against an unreset database.
- Prompt-injection tests using real private data to "check leaks".
- Proxies logging full requests/responses containing PII.

### 15.1. Mandatory Rules

1. Use **isolated test ports, processes, containers, and fake credentials**.
2. When killing processes, track the exact `ProcessHandle` or container ID **created by the test**—never grep by process name and kill indiscriminately.
3. Never modify firewall/routing rules on production hosts; use isolated namespaces/containers for network emulation.
4. For HTTP auth, verify 401/403 remains enforced after reconnects.
5. Never treat `Mcp-Session-Id` as an access token; session identity grants zero authorization.
6. For STDIO, reserve stdout strictly for MCP and redact stderr logs.
7. After tests, verify zero stray ports, child processes, proxy toxics, or test credentials remain.
8. Never log full user prompts, tool results, or raw bearer tokens in reports.

### 15.2. Failover Tests Must Never Bypass Authorization

If one MCP Server fails, never forward the tool call to another server merely because both expose `search`. Target servers must be chosen by **trusted connection/tool mapping**, matching token audience, and actor/tenant permissions. Failure tests must include **blocked failover cases** when permissions forbid it.

## 16. What to Observe During Fault Injection

To make tests useful for root-cause analysis rather than just "red/green", record at least:

| Observation | Why Needed |
| --- | --- |
| Correlation ID / user request ID | Links `ChatClient` turns to MCP operations |
| MCP connection/transport | Identifies server, STDIO vs. HTTP |
| Phase | Launch, initialize, list, call, response, reconnect |
| Failure class | Timeout, EOF, parse error, crash, auth, business |
| Attempt number | Catches retry amplification |
| Request/operation type | Read-only vs. side-effecting |
| Deadline budget | Catches excessive waits |
| Active in-flight calls | Catches leaks or overload |
| Circuit/bulkhead state | Proves guards engaged |
| Server-side receive/commit counters | Proves request arrival and side effects |
| Process exit code / HTTP status | Separates crashes/HTTP from protocol |
| Reconnect and cleanup result | Proves recovery leaked no resources |

### 16.1. Sample Trace Record

~~~json
{
  "correlationId": "test-req-471",
  "connectionId": "orders-fixture",
  "transport": "STREAMABLE_HTTP",
  "phase": "tools/call",
  "operation": "get_order_status",
  "fault": "DROP_RESPONSE_AFTER_HANDLER_ENTERED",
  "outcome": "MCP_CALL_TIMEOUT",
  "attempt": 1,
  "latencyMs": 3004,
  "serverReceived": true,
  "businessCommitted": false
}
~~~

This is **example data**, not a standard MCP log schema. Never place tokens, private request arguments, or full tool results into logs.

### 16.2. Metrics and Alerts

Conceptual metrics:

~~~text
mcp_requests_total{connection,operation,outcome}
mcp_request_duration_seconds{connection,operation}
mcp_inflight_calls{connection}
mcp_reconnect_total{connection,reason}
mcp_process_exit_total{connection,exit_class}
mcp_protocol_invalid_total{connection,reason}
mcp_unknown_write_outcome_total{operation}
~~~

These are **application-definable metric labels**, not default names guaranteed by Spring AI/MCP SDK. Keep tags low-cardinality; never attach `orderId`, emails, or access tokens to avoid data leaks and cardinality explosions.

### 16.3. Did the Server Actually Receive the Request?

An HTTP response timeout alone does not tell you whether the request reached the server. Test backends can maintain separate **handler-entry** and **commit** counters:

~~~text
client sent = 1
server entered handler = 1
database committed = 1
client received successful response = 0
~~~

This case must be recorded as **unknown client outcome, committed server-side**. A test asserting only timeout misses duplicate-write bugs on retry.

## 17. Reproducible Integration and Failure Test Matrix

| ID | Transport / Phase | Scenario | Expectation |
| --- | --- | --- | --- |
| F01 | STDIO startup | Executable does not exist | Fails fast, zero leaked processes |
| F02 | STDIO startup | Process exits non-zero before initialize | Produces startup/process error |
| F03 | STDIO startup | Child ignores initialize | Bounded timeout, cleanup |
| F04 | STDIO startup | Banner printed to stdout | Parse/protocol failure, no silent success |
| F05 | STDIO runtime | Server logs to stderr | JSON-RPC stdout remains valid |
| F06 | STDIO runtime | Stdout closed mid-`tools/call` | Pending call fails with error |
| F07 | STDIO runtime | Process dies after handler entry | EOF/process failure, no hang |
| F08 | STDIO runtime | Process dies after write commit | No blind retry; inspect DB state |
| F09 | STDIO shutdown | Child process refuses to exit | Bounded cleanup, warning emitted |
| F10 | STDIO restart | Crash loop | Backoff and finite budget |
| F11 | HTTP connect | Port has no listener | Connection failure within deadline |
| F12 | HTTP connect | Simulated DNS/TLS failure | Sends no sensitive data; classified |
| F13 | HTTP initialize | Response never arrives | Initialize timeout |
| F14 | HTTP initialize | Wrong capabilities/protocol | Contract/negotiation failure |
| F15 | HTTP `tools/list` | JSON missing closing brace | Rejects malformed JSON |
| F16 | HTTP `tools/list` | Wrong type for `tools` | Rejects schema-invalid result |
| F17 | HTTP `tools/call` | HTTP 503 | Infra failure, bounded retry policy |
| F18 | HTTP `tools/call` | Response delay exceeds timeout | Timeout, cleanup |
| F19 | HTTP `tools/call` | Disconnect before sending request | No success, controlled failure |
| F20 | HTTP `tools/call` | Disconnect after server receives | Uncertain outcome, no guessing |
| F21 | HTTP `tools/call` | Response lost after commit | Idempotency prevents duplicates |
| F22 | HTTP stream | SSE/event stream interrupted | Session/stream recovery per SDK |
| F23 | HTTP session | Server restarts and loses session | Detects stale session, reinitializes |
| F24 | Both JSON-RPC | Wrong response ID | Never mixes up two calls |
| F25 | Both JSON-RPC | Response has both `result` and `error` | Rejected |
| F26 | Both JSON-RPC | Notification has invalid ID | Never treated as tool response |
| F27 | Both JSON-RPC | Valid tool `isError:true` | Classified tool-level, not parse failure |
| F28 | Both JSON-RPC | `prompts/get` invalid content role | Contract failure |
| F29 | Both JSON-RPC | `resources/read` bad blob/MIME | Contract failure |
| F30 | Both | Response exceeds max bytes | Bounded receive/rejection |
| F31 | Both | Two concurrent calls, swapped IDs | Zero cross-data leaks |
| F32 | Both | Client times out while server runs | Never claims server rolled back |
| F33 | Both | Transient read-only retry | Bounded budget/backoff, no storm |
| F34 | Both | Write missing idempotency | No auto retry |
| F35 | Both | Authorization 401/403 | Never bypassed or falsely tripping breaker |
| F36 | Both | Bulkhead full | Fails fast/short wait, permits released |
| F37 | Both | Breaker OPEN | Zero downstream requests sent |
| F38 | Both | One connection fails, other healthy | Fault isolation, separate SLOs |
| F39 | Both | Successful reconnect | Capabilities/catalog refreshed |
| F40 | Both | Client/fixture close | Zero leaked ports/threads/processes |
| F41 | HTTP auth | Token expired on reconnect | New requests still validate token |
| F42 | Both security | Error payload contains secrets | Filtered/redacted before model/logs |
| F43 | Both | Model/tool sends bad schema | Never retries invalid params endlessly |
| F44 | Both | Long-running progress hits 100% then crashes | Only final response/DB state confirms outcome |

### 17.1. Minimum Assertions per Scenario

**Each test should assert at least:**

1. Known target **phase** and **operation** for fault injection.
2. Evidence that the fault actually fired.
3. Properly classified client-visible outcome.
4. Completion within an upper time bound.
5. No false success or untrustworthy data returned.
6. Adherence to retry/reconnect policy.
7. Backend verification of side effects (when applicable).
8. Cleanup of resources, ports, processes, and permits.

Never mark a test PASS just because injecting the fault didn't crash the runner without checking observable outcomes.

## 18. Hands-On Exercise: Breaking the `orders-mcp` Connection Without Breaking Data

**Problem:** build a Spring AI application with an MCP Client connecting to an `orders-mcp` fixture exposing two tools:

~~~text
get_order_status(orderId)
  - read-only
  - can delay / return known fixture value

create_return_request(orderId, idempotencyKey)
  - writes a row in test database
  - has server-side deduplication
  - can wait after COMMIT before sending response
~~~

Test **Streamable HTTP** via a fault proxy and **STDIO** via a child-process fixture, then report outcome states, cleanup, and business effects.

### Step 1. Prepare the Test System

- Compatible and pinned Spring AI MCP Client/Server versions.
- A working test MCP Server with `initialize`, `tools/list`, and `tools/call`.
- A test database seeded with a few mock orders—no production data.
- A stub model or direct MCP SDK calls to control tool names/arguments.
- Correlation IDs, request counters, handler-entry latches, and commit counters.
- Bounded timeouts and `finally` blocks closing processes, HTTP servers, and fault proxies.

### Step 2. Verify the Happy Path

~~~text
initialize -> success
tools/list  -> get_order_status, create_return_request
get_order_status(TEST-1) -> known result
close -> no leaked process or connection
~~~

Record baseline response shapes and latencies before injecting faults.

### Step 3. Inject Timeout

Hold `get_order_status` on a latch after handler entry. Set the client deadline shorter than the release time. Verify:

- Client times out within expected bounds.
- Server-side handler-entry counter = 1.
- Zero successful `CallToolResult`.
- Latch releases and request resources clean up.

### Step 4. Inject Malformed JSON

Use `FaultyMcpHttpEndpoint` for raw HTTP parser tests; use a compatible fault adapter **after initialization** to test MCP SDK tool-call parsing. Test:

~~~text
Case A: Invalid JSON
Case B: Valid JSON, wrong JSON-RPC id
Case C: Valid JSON, wrong tools/call content shape
Case D: Valid tool-level isError=true
~~~

Verify A–C never succeed and D is classified as a **tool error**, not malformed protocol.

### Step 5. Inject Timed Network Cuts

With an HTTP proxy:

1. Let the server receive `tools/call`.
2. Wait for the handler-entry signal.
3. Cut the downstream-to-client response stream.
4. Let the handler return its response.
5. Verify the client receives no result while the server processed the call.
6. Record recovery actions/reconnect policy.

Never use sleep guesses to replace server-side signals.

### Step 6. Test STDIO Server Crashes

Start a real STDIO MCP Server and complete `initialize` and `tools/list`. Send a tool call, await the handler-entry signal over a separate test channel, then terminate the **test-owned** process. Verify bounded EOF/transport failure, proper cleanup, and zero orphan processes. For pre-initialize crashes, use `BrokenStdioStartupFixture` to test the startup branch separately.

### Step 7. Test Write Commit Followed by Lost Response

Call `create_return_request` with a unique idempotency key:

1. Server writes the row and emits a commit signal.
2. Test severs the connection before the response.
3. Client records an unknown outcome without falsely reporting "not created".
4. Query status or safely retry with the **exact same key and payload**.
5. Verify the database holds **exactly one** logical return request.

### Step 8. Test ChatClient Degraded Mode

Use a stub model requesting `get_order_status(TEST-1)`. When the MCP Server is unavailable, the application must give an honest answer ("unable to verify"), never fabricating statuses or performing side effects. Verify system instructions and auth policies cannot be altered by error text from the server.

### Step 9. Test Recovery and Server Isolation

Take `orders-mcp` offline while keeping a `catalog-mcp` fixture healthy. Verify:

- Catalog tools still respond quickly over the right connection.
- The `orders` circuit breaker does not impact `catalog`.
- When `orders` recovers, the client reinitializes and refreshes its catalog per real lifecycle.
- Orders bearer tokens are never sent to `catalog` or vice versa.

### Step 10. Record the Result Report

| Section | Evidence to Save |
| --- | --- |
| Version/BOM/protocol | Exact Spring AI, MCP Java SDK, transport |
| Baseline | Initialize/list/call prior to fault injection |
| Fault point | Handler-entry/commit event or proxy log |
| Timeout | Client duration, deadline upper bound |
| Network cut | Client and server two-sided outcomes |
| Malformed response | Parser/schema error without false success |
| STDIO crash | Exit code, EOF, cleanup |
| Write unknown outcome | Row counts before/after, idempotency |
| Recovery | Reconnect and catalog refresh |
| Resilience | Breaker/bulkhead state, dependency isolation |
| Security | Zero token/PII leaks, auth intact |
| Cleanup | Ports, processes, threads, in-flight counters back to baseline |

**Completion criteria:** faults fire at the exact targeted points, clients neither hang nor return fake successes, servers never create duplicate side effects when responses are lost, apps enforce permissions and recover cleanly, and all test fixtures are cleaned up.

## 19. Runbook When Integration Tests Fail

### 19.1. A Test That Should Time Out Unexpectedly PASSes

- Was the fault enabled **after initialize** and on the exact target request?
- Did the client hit the intended connection URL/STDIO process?
- Did a cache/fallback return a result without calling the server?
- Did retries or transport reconnects allow a later attempt to succeed?
- Did the model stub actually request that tool?
- Was the deadline bound to the **actual SDK operation**, or sitting unbound in YAML?

### 19.2. A Test Hangs Past Its Deadline

- Is a thread waiting forever on a semaphore/bulkhead queue?
- Is the STDIO server blocked because nothing drains stdout/stderr?
- Is an HTTP call timeout wrapped inside an untimed synchronous future?
- Is `close()`/shutdown waiting on a process that refuses to exit?
- Was an async subscription never cancelled/cleaned up?
- Was a test fixture latch forgotten in `finally`?

### 19.3. Flaky Test Failures

- Using `Thread.sleep` close to deadline margins instead of latches/barriers?
- Port conflicts on CI due to hardcoded ports?
- Toxiproxy toxics accidentally left enabled before initialize?
- Parallel test suites sharing a proxy, session, or database?
- Clock/NTP skew, or CI CPU/memory starvation?
- Request IDs, tool names, or actor contexts shared across tests?

### 19.4. Retries Producing Duplicate Transactions

- Does the tool lack server-side idempotency?
- Is the idempotency key bound properly to actor/operation/payload?
- Does check-and-insert use transactions/unique constraints against races?
- Was the response dropped after COMMIT?
- Is another layer (HTTP client, MCP adapter, ChatClient loop) retrying on its own?
- Is a reconciliation flow missing to verify outcomes before resending?

### 19.5. Crash Tests Accidentally Damaging the Environment

- Did the test kill only its own `ProcessHandle` or container?
- Did it touch routing/firewalls on a shared host?
- Are fixtures using disposable/resettable data volumes?
- Are fake test-only credentials used instead of production secrets?
- Do any servers, proxies, or child processes remain alive after cleanup?

**Never fix failing tests by loosening permissions, disabling auth, or removing timeouts** without diagnosing the failure at the right layer.

## 20. Key Takeaways

- **Fault injection must specify the exact MCP phase:** startup, initialize, discover, call, response, reconnect, or shutdown.
- **Timeouts do not prove the server did nothing**; for write tools, state may have committed while the client remains unaware.
- **Network drops differ from process crashes:** Streamable HTTP hits TCP/TLS/SSE/session faults, while STDIO hits EOF/pipe/process exits.
- **Unparseable JSON differs from valid JSON-RPC errors**; parseable JSON that violates schemas is still a contract failure.
- **`CallToolResult.isError=true`** is a tool-level failure inside a valid response, not automatically a transport failure.
- **Never trust HTTP 200 or 100% progress as proof of business success** without checking final results and backend state.
- **Reproducible tests** require deterministic fault points via latches/events, generous deadline separation, and cleanup inside `finally`.
- **Mock clients do not replace integration tests**; testing real transports/SDKs requires at least one server fixture with a valid handshake.
- **Dropping responses after COMMIT** is mandatory to test for side-effecting tools; idempotency/reconciliation must prevent duplicates.
- **Read-only retries, breakers/bulkheads, and fallbacks** must honor deadlines, authorization, tenants, and concurrency budgets; never use another server to bypass permissions.
- **`ChatClient` must deliver honest degraded messages** when data cannot be verified, never fabricating answers or leaking secrets to the model.
- **Two-sided evidence**—client-visible outcomes plus server-side handler/commit state—separates real fault tests from superficial exception assertions.
- **Cleanup is part of PASS/FAIL**: never leak child processes, ports, pipes, pending calls, metric tags, or test credentials after tests complete.

**Version reference documentation:** MCP Specification (Lifecycle, Tools, Transports, Errors) — https://modelcontextprotocol.io/specification; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Spring AI MCP Client starter — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html; Java `HttpServer` — https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html; Java `HttpClient` — https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html; Testcontainers — https://java.testcontainers.org/; Toxiproxy — https://github.com/Shopify/toxiproxy; JUnit 5 — https://junit.org/junit5/docs/current/user-guide/. Before applying MCP-specific snippets or fault proxies, verify your project's actual version and transport, and never test faults against production.
