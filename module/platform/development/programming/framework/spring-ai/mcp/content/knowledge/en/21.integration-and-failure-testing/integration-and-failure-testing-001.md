# Running a Real MCP Server in Spring Boot Integration Tests

In a unit test, we can directly call the Java method `lookupOrderStatus("A-1001")` and get the right result. However, when a Spring AI application uses MCP, the execution path also includes **Spring Boot auto-configuration, MCP Server, transport, initialization session, JSON-RPC, tool catalog, callback adapter, authentication, and error handling**. A unit test does not prove that the Server has actually exposed the tool or that an external MCP Client can call it.

This lesson belongs to the **Integration Testing and Failure Scenarios** chapter of the **SPRING_AI_MCP** module. In this module, Spring AI implements the Model Context Protocol so AI applications can access **tools, resources, and prompts** through a unified contract; learners practice MCP Server/Client setup, `ChatClient` integration, transport selection, access control, and tool invocation error testing. Here, the direct goal is to **launch a real MCP Server inside Spring Boot integration tests**, connect with a real MCP Client, perform `initialize`, `tools/list`, `tools/call`, and verify results over the protocol wire rather than merely calling a Java service.

The lesson uses a mock order and ticket management MCP Server. Examples focus on **Streamable HTTP with `@SpringBootTest(webEnvironment = RANDOM_PORT)`** and extend the approach to **STDIO subprocesses**. Exact dependencies on Spring AI/MCP Java SDK artifact names, properties, or constructors are marked for version-specific verification; do not assume all releases share the same packages, protocol switches, or transport APIs.

> **Principle:** "Real MCP Server" means the process/`ApplicationContext` has initialized a **real MCP server implementation and transport**, and the SDK Client exchanges **real MCP messages**, rather than using Mockito to fake a Server or a `ToolCallbackProvider` and calling that end-to-end. **Underlying business data** may use a deterministic fake repository for stable testing.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish between unit tests, Spring context tests, MCP protocol integration tests, and `ChatClient` end-to-end tests.
2. Launch a **Spring Boot HTTP MCP Server** using `@SpringBootTest` with a random port, without mocking the Server.
3. Register a real tool from `@Tool`/`ToolCallbackProvider` according to the Spring AI release in use.
4. Create an MCP Client using a compatible SDK, perform initialization, and track the negotiated protocol version.
5. Verify `tools/list`/`tools/call` with the proper input schema, content, and `isError`.
6. Use test fixtures that ensure tenant data, tool call counts, and side effects can be asserted.
7. Distinguish HTTP/transport errors, JSON-RPC errors, and business tool errors in integration tests.
8. Inject controlled failures: startup fail, wrong port/path, 401, timeout, Server restart, dropped connection, expired token.
9. Clean up the MCP Client, HTTP connections, subprocesses, and resources after each test.
10. Run practical tests in CI and output sufficient evidence to investigate failures.

**Definition of Done:** a test launches a real MCP Server in Spring Boot, uses an SDK MCP Client to connect to the real endpoint, receives a valid `initialize` response, finds the tool in `tools/list`, calls the tool via `tools/call`, and checks both the result **and evidence that the handler executed**. At least one negative test verifies errors at the right layer without leaking data or creating invalid side effects.

## 2. Why Calling the Java Method Directly Is Not Enough

Suppose:

```java
String status = orderService.statusOf("A-1001");
assertEquals("IN_TRANSIT", status);
```

This test is useful, but it **does not prove**:

- The Starter registered the `ToolCallbackProvider` for the MCP Server.
- The actual published tool name is `lookup_order_status`.
- The input JSON Schema requires `orderId` with the right type.
- Spring Boot is listening on the `/mcp` endpoint with the right transport.
- The Client and Server can negotiate a protocol version.
- `tools/call` reaches the handler via JSON-RPC.
- HTTP `Authorization` or session headers are forwarded properly through the gateway.
- The returned result is encoded as a valid `CallToolResult`.
- Exceptions in the handler do not leak stack traces or corrupt the stream.
- The Client can close the session cleanly without leaking sockets or threads.

### Test Level Hierarchy

| Layer | Real Subject | Can Be Faked | What It Proves |
| --- | --- | --- | --- |
| **Unit** | Domain service/policy/mapper | Repository, clock | Java logic, no MCP |
| **Spring Boot context** | Auto-config, bean wiring | Backend | Spring context initializes |
| **MCP Server integration** | Spring context, Server, transport, SDK Client | External DB/service if contract is fixed | MCP initialization, catalog, and tool calls over protocol |
| **Security integration** | HTTP Resource Server, filter chain, MCP handler | OAuth test AS/JWKS/introspection | Proper authn/authz on the real path |
| **ChatClient integration** | Spring AI adapter/provider and MCP Server | Deterministic tool-calling ChatModel | Callback reaches the right MCP Server |
| **E2E with real model** | Model, Host, MCP Client/Server | Lab data | Model compatibility and application behavior |

You do not need to call a paid model for every contract test. Ideally, a **direct MCP Client** proves the Server contract first; then `ChatClient` is tested as an additional integration layer.

## 3. Test Fixture Architecture

```mermaid
flowchart LR
    J["JUnit 5<br/>SpringBootTest"] --> B["Spring Boot ApplicationContext<br/>RANDOM_PORT"]
    B --> S["Spring AI MCP Server Starter<br/>real Streamable HTTP"]
    S --> H["ToolCallbackProvider<br/>@Tool methods"]
    H --> F["Fake Order Repository<br/>count + deterministic data"]
    J --> C["MCP Java SDK Client<br/>real HTTP transport"]
    C <-->|"initialize / tools/list / tools/call"| S
    J --> A["Assertions:<br/>wire result + side effect"]
    F --> A
    C --> A
```

An HTTP test has **two logical ports/endpoints**:

1. **Test thread** uses `@LocalServerPort` to obtain the port assigned by the OS.
2. **MCP Client transport** connects to `http://127.0.0.1:{port}/mcp` over real HTTP.

The test must not call `ToolCallback.call(...)` directly in place of the MCP Client. The test must go through the **network transport** (even though everything runs on the same machine).

### Which Boundaries Are Mocked?

| Component | In the Lab | Why |
| --- | --- | --- |
| Spring Boot app | **Real** | Tests auto-config/lifecycle |
| MCP Server + router | **Real** | Tests SDK registration, JSON-RPC |
| HTTP transport | **Real** | Tests endpoint/status/content negotiation |
| MCP Client | **Real** | Tests connectivity like a real consumer |
| `@Tool` handler | **Real** | Provides a real dispatch path |
| Order repository | Fake/in-memory allowed | Deterministic data, independent of production |
| Chat model | Not needed in Server tests | Avoids non-determinism when only testing MCP |
| OAuth AS | Test issuer/stub when testing security | Never uses production users/tokens |
| Gateway/proxy | Tested separately for real deployment | Detects path/TLS/SSE behavior |

**Only mock what sits behind the boundary you are trying to test.** If you mock `McpServer` or `McpSyncClient` directly, the test only verifies how Mockito was configured, not the MCP transport.

## 4. Lock Versions and Choose an HTTP MCP Implementation

Before writing code, lock down dependencies:

```text
Spring Boot version:
Spring AI BOM / Starter version:
MCP Java SDK resolved version:
MCP protocolVersion negotiated:
HTTP programming model: Servlet/WebMVC OR WebFlux
MCP transport: Streamable HTTP (not legacy HTTP+SSE)
MCP endpoint path:
MCP Server SYNC/ASYNC execution mode:
MCP Client SYNC/ASYNC API:
Security configuration:
JDK/JUnit version:
```

Spring AI provides different starters depending on **Server/Client, WebMVC/WebFlux, and version**. Some older guides use the legacy HTTP SSE transport; newer releases support Streamable HTTP. Do not mix randomly:

- A new Server starter with an old Client transport.
- Legacy `/sse` and `/messages` with Streamable HTTP `/mcp`.
- Mismatched sync and reactive server handler APIs.
- An overridden MCP Java SDK version conflicting with the Spring AI BOM.
- A `protocol` property from one release with an artifact that does not support that property.

### Illustrative Maven Dependency Example

```xml
<!-- Illustrative ONLY, NOT a standalone buildable pom.xml. -->
<dependencies>
  <!-- Choose the exact Spring AI MCP Server WebMVC artifact
       supported by your current BOM/release. -->
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>

  <!-- MCP Java SDK Client dependency, if not already pulled in
       by the Starter, must match the exact version. -->
</dependencies>
```

`spring-ai-starter-mcp-server-webmvc` is an artifact name commonly found in some Spring AI releases, but you must **verify the actual artifact/BOM** and test layout of your project. Do not copy the entire example to WebFlux by changing only one dependency.

### Sample MCP Server Configuration

```yaml
# Illustrates configuration intent; exact property names/values
# must be checked in the Spring AI MCP Server release you use.
spring:
  ai:
    mcp:
      server:
        name: orders-mcp-it
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE

server:
  port: 0
```

Properties such as `type`, `protocol`, and specific endpoints **must not be treated as immutable APIs across releases**. In `@SpringBootTest(webEnvironment = RANDOM_PORT)`, Spring Test manages the random port; there is no need to hardcode `8080`.

## 5. Designing Lab Data and Tool Contracts

A minimal test MCP Server can expose:

| Tool | Input | Expected Output | Effect |
| --- | --- | --- | --- |
| `lookup_order_status` | `orderId: string` | `IN_TRANSIT` for `A-1001` | Read-only |
| `create_support_ticket` | `orderId`, `summary` | New ticket ID | Creates one record |
| `fail_known` if needed | `kind` | Safe `CallToolResult.isError=true` per contract | None |
| `delay_report` if needed | `delaySteps` | Result/progress per capability | Read-only |

Data fixture:

```text
tenant alpha
  A-1001: IN_TRANSIT
  A-1002: DELIVERED

tenant beta
  B-1001: PENDING

principal alpha-reader
  scope: orders:read
  tenant: alpha

principal alpha-operator
  scopes: orders:read, tickets:write
  tenant: alpha

principal beta-reader
  scope: orders:read
  tenant: beta
```

Never use real customer data. For the smallest lab version, you can start **without authentication** to verify the MCP transport, then add a separate security fixture. An "authz PASS" test must not be inferred from a Server that has not actually enabled auth.

### Tool JSON Schema

MCP `tools/list` requires metadata with a name and input schema; for example, one tool:

```json
{
  "name": "lookup_order_status",
  "description": "Look up order status according to caller permissions.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1
      }
    },
    "required": ["orderId"]
  }
}
```

This is an **expected tool metadata contract**, not a guarantee that `@ToolParam` in every Spring AI version will automatically generate `minLength`. Inspect `tools/list` on the wire and, if needed, construct the schema explicitly using an SDK-supported API.

## 6. Creating a Real Spring Boot Application for the Test

A minimal structure might look like:

```text
src/main/java/.../McpTestApplication.java
src/main/java/.../OrderTools.java
src/main/java/.../OrderState.java
src/main/java/.../McpToolConfiguration.java
src/test/java/.../RealMcpHttpServerIT.java
src/test/resources/application-mcp-it.yml
```

These filenames are **suggested learning structure**, not a requirement to create extra files in the current Knowledge writing workflow. When practicing, place each public class in a Java file matching its name.

### 6.1. Spring Boot Entry Point

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class McpTestApplication {

    public static void main(String[] args) {
        SpringApplication.run(McpTestApplication.class, args);
    }
}
```

`@SpringBootApplication` enables component scanning and auto-configuration. Having matching Maven/Gradle dependencies is not enough; you must confirm that the Spring AI MCP Server Starter **actually creates the Server/transport** and exports tools from the provider.

### 6.2. Deterministic Domain State

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class OrderState {

    private final Map<String, String> states = Map.of(
            "A-1001", "IN_TRANSIT",
            "A-1002", "DELIVERED",
            "B-1001", "PENDING");

    private final AtomicInteger lookupCalls = new AtomicInteger();
    private final AtomicInteger ticketsCreated = new AtomicInteger();

    public String statusOf(String orderId) {
        lookupCalls.incrementAndGet();
        return states.getOrDefault(orderId, "NOT_AVAILABLE");
    }

    public String createTicket(String orderId, String summary) {
        if (summary == null || summary.isBlank()) {
            throw new IllegalArgumentException("Summary required");
        }
        int sequence = ticketsCreated.incrementAndGet();
        return "T-" + sequence;
    }

    public int lookupCalls() {
        return lookupCalls.get();
    }

    public int ticketsCreated() {
        return ticketsCreated.get();
    }

    public void resetCounters() {
        lookupCalls.set(0);
        ticketsCreated.set(0);
    }
}
```

`OrderState` is only a fake backend with stable outputs, no real database, and **no tenant authorization enforcement**. Do not use it to claim you have tested cross-tenant access. Advanced security testing requires a principal-scoped repository/mapping or a fake with real enforcement.

### 6.3. MCP Tool Handler

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    private final OrderState state;

    public OrderTools(OrderState state) {
        this.state = state;
    }

    @Tool(
        name = "lookup_order_status",
        description = "Look up order status for authorized callers")
    public String lookupOrderStatus(
            @ToolParam(description = "Order ID")
            String orderId) {
        return state.statusOf(orderId);
    }

    @Tool(
        name = "create_support_ticket",
        description = "Create a support ticket once authorized")
    public String createSupportTicket(
            @ToolParam(description = "Order ID")
            String orderId,
            @ToolParam(description = "Request summary")
            String summary) {
        return state.createTicket(orderId, summary);
    }
}
```

**Security warning:** this demo focuses on registration and RPC, and **has no real authorization or approval yet** even though the descriptions mention "authorized". Never expose the demo's write tool to the Internet. Before security testing or production use, you must add scope/tenant and approval checks at the execution point inside the MCP Server, not just in tool descriptions or system prompts.

### 6.4. Provider for the Starter to Expose Tools

A common approach in Spring AI releases supporting `MethodToolCallbackProvider`:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolConfiguration {

    @Bean
    OrderState testOrderState() {
        return new OrderState();
    }

    @Bean
    OrderTools orderTools(OrderState state) {
        return new OrderTools(state);
    }

    @Bean
    ToolCallbackProvider toolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`ToolCallbackProvider` allows the integration to register tool objects. However, **your Starter and version must actually support picking up this bean automatically to build MCP tools**. If `tools/list` is empty, do not "fix" the test by mocking the list. Check your dependencies, provider wiring, sync/async mode, and release adapter API.

## 7. Using @SpringBootTest with RANDOM_PORT

Key setup:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    classes = McpTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RealMcpHttpServerIT {

    @LocalServerPort
    int port;

    @Autowired
    OrderState state;

    @Test
    void bootsOnRealEphemeralPort() {
        assertTrue(port > 0);
        assertNotNull(state);
    }
}
```

**This test only proves that the Spring context listens on a real port**; it does not prove that the MCP Server has tools or speaks the protocol. Subsequent tests must create an MCP SDK Client and call the Server.

### Why Not Use MOCK?

`@SpringBootTest(webEnvironment = MOCK)` can test MVC components with `MockMvc` without a real HTTP socket. It is useful for testing the Spring Security filter chain, but it **does not replace** testing MCP transport via the Client SDK. `RANDOM_PORT` makes the Server listen for real on a runtime-assigned port, avoiding CI conflicts and testing the actual communication path.

### Specifying the Right Host/Port

The test target address:

```text
http://127.0.0.1:<dynamic-port>/mcp
```

`<dynamic-port>` is obtained from `@LocalServerPort` after the context initializes. **Do not compute the URL in a static `@DynamicPropertySource` before the port exists** if that property is evaluated before the web server lifecycle: it easily produces port `0` or an uninitialized value. Initialize the MCP Client in `@BeforeEach`/`@BeforeAll` after the Spring context is ready.

## 8. Real MCP Client: Initialize Before Calling Tools

An MCP SDK Client typically executes:

```mermaid
sequenceDiagram
    participant J as JUnit test
    participant C as MCP SDK Client
    participant H as Spring Boot HTTP transport
    participant S as MCP Server/Tool handler

    J->>C: Create transport to random port
    C->>H: initialize (JSON-RPC)
    H->>S: MCP lifecycle
    S-->>C: protocolVersion + capabilities
    C->>H: notifications/initialized when required by version
    J->>C: listTools
    C->>H: tools/list
    H-->>C: Tool metadata + JSON Schema
    J->>C: callTool(lookup_order_status, A-1001)
    C->>H: tools/call
    H->>S: Dispatch @Tool
    S-->>C: CallToolResult
    C-->>J: Tool result
    J->>J: Assert content + handler call count
```

### Reference `initialize` Request Shape

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "mcp-integration-test",
      "version": "1.0.0"
    }
  }
}
```

This is **illustrative JSON-RPC**; the `protocolVersion` value must be one supported by both sides. Do not hardcode the example version into production tests if the SDK provides version negotiation.

### Reference `tools/call` Shape

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "A-1001"
    }
  }
}
```

A valid Server may return:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "IN_TRANSIT"
      }
    ],
    "isError": false
  }
}
```

The `isError` field may be omitted when false depending on serialization/profile; **assert via the SDK's typed result API** and understand your version's contract rather than relying purely on exact JSON string comparisons.

## 9. JUnit Test Skeleton with a Real SDK MCP Client

Once you have chosen compatible Spring AI and MCP Java SDK versions, use a **real SDK Client**. The imports/builders below show common API patterns; because packages and transport names can vary across releases, this snippet should be treated as a **near-real-code skeleton whose types/methods must be matched against your locked dependency**, not a verbatim compile guarantee for every version.

```java
// IMPORTS MAY DIFFER DEPENDING ON MCP JAVA SDK VERSION.
// Example only illustrates the real sequence of operations with an SDK Client.
// Do NOT mock the MCP Client with Mockito.

import java.time.Duration;
import java.util.Map;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    classes = McpTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class McpProtocolIntegrationIT {

    @LocalServerPort
    int port;

    @Autowired
    OrderState state;

    // MCP Java SDK:
    // private McpSyncClient client;

    @BeforeEach
    void connect() {
        state.resetCounters();

        // 1. Create a real Streamable HTTP transport pointing to
        //    http://127.0.0.1:<port>/mcp
        //
        // 2. Use McpClient.sync(transport)
        //    .requestTimeout(Duration.ofSeconds(10)).build()
        //    or the corresponding API for your version.
        //
        // 3. client.initialize()
        // 4. Assert protocolVersion/capabilities.
    }

    @Test
    void discoversAndCallsTool() {
        // var tools = client.listTools();
        // assertTrue(tools.tools().stream()
        //     .anyMatch(t -> t.name().equals("lookup_order_status")));

        // var result = client.callTool(
        //     new McpSchema.CallToolRequest(
        //         "lookup_order_status",
        //         Map.of("orderId", "A-1001")));

        // assertFalse(Boolean.TRUE.equals(result.isError()));
        // assertTextContentContains(result, "IN_TRANSIT");

        // IMPORTANT: the following assertion is meaningful only
        // when the SDK calls above have actually executed.
        // assertEquals(1, state.lookupCalls());
    }

    @AfterEach
    void close() {
        // client.close() and close transport if the SDK
        // does not own the transport lifecycle.
    }
}
```

**This is a skeleton that must be filled with actual SDK APIs before running. Do not mark the test above as PASS**, because the SDK calls are commented out to highlight the boundary. To make a complete integration test, fill in the builder, invoke `initialize/listTools/callTool`, decode `CallToolResult`, and **actually** assert the count. A version-dependent example must be turned into runnable code in your locked project before acceptance.

### Helper Adapter to Keep Tests Stable Across SDK Upgrades

A good option is to create a **project-defined** interface:

```java
import java.util.List;
import java.util.Map;

public interface McpIntegrationProbe extends AutoCloseable {

    void initialize();

    List<String> toolNames();

    ToolCallObservation call(
            String toolName,
            Map<String, Object> arguments);

    record ToolCallObservation(
            boolean isError,
            List<String> texts) {}

    @Override
    void close();
}
```

The implementation of `McpIntegrationProbe` uses the **real MCP Java SDK transport/client**, not a fake Server. Tests use this interface only to avoid tying every test to constructors that may change. If the probe implementation merely returns canned data without sending requests over the transport, it becomes a unit test again, not integration.

### Test Wiring the Probe to a Real Server

```java
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class ProbeScenario {

    static void verifyRealToolExecution(
            McpIntegrationProbe client,
            OrderState state) {

        client.initialize();

        assertTrue(
                client.toolNames().contains("lookup_order_status"));

        int before = state.lookupCalls();

        var result = client.call(
                "lookup_order_status",
                Map.of("orderId", "A-1001"));

        assertFalse(result.isError());
        assertTrue(result.texts().stream()
                .anyMatch(s -> s.contains("IN_TRANSIT")));
        assertEquals(before + 1, state.lookupCalls());
    }
}
```

This test code truly proves MCP only when `client` is created with a **real SDK implementation connected to the Spring Boot random port**, not a mock. Separating the interface and implementation makes tests readable, but **does not relax the requirement to use a real transport**.

## 10. What to Assert in tools/list?

Once the MCP Server has initialized, call `tools/list` via the Client SDK. An integration test should verify:

| Property | Oracle |
| --- | --- |
| Tool name | Contains exact `lookup_order_status` and other tools expected by the lab |
| Input JSON Schema | `type=object`, contains `orderId` property, proper required fields |
| Description | Non-empty, contains no credentials or dangerous prompts |
| Uniqueness | No duplicate tool names in a single catalog |
| Registration | Provider is actually consumed by the Starter |
| Pagination | Reads all results if the version/Server supports cursors |
| Catalog update | If `tools.listChanged` is advertised, refresh works |
| No out-of-policy tools | For permission-filtered integration, forbidden tools are not exposed to the model |

Do not assume `@ToolParam(description=...)` automatically generates every JSON Schema constraint like `pattern`, `minimum`, or `minLength`. To test constraints, first inspect the schema the **Server actually publishes** in `tools/list`.

### Why Count Is Not Enough

`assertEquals(2, tools.size())` can PASS even if both tools are registered under the wrong names. Always assert **names and schemas**, not just element counts. If two MCP Servers share the same tool name, check identity by **Server connection + original tool name**, not merely the display name shown to the model.

## 11. Asserting tools/call and Business Effects

### Read-Only Tool

Before the call:

```text
OrderState.lookupCalls = 0
OrderState.ticketsCreated = 0
```

After `tools/call(lookup_order_status, A-1001)`:

```text
MCP CallToolResult.isError = false
Text content contains IN_TRANSIT
OrderState.lookupCalls = 1
OrderState.ticketsCreated = 0
```

Handler count evidence helps catch tests that never actually invoked the MCP tool. However, keeping counters in the same JVM only works for in-process Servers; for subprocess Servers, use backend state, audit records, or an authorized test endpoint instead of reading beans directly.

### Side-Effecting Tool

After a valid `create_support_ticket`:

- `CallToolResult` has the right outcome.
- The ticket is created **exactly once**.
- The record carries the valid tenant/owner.
- An audit decision `ALLOW` and record reference exist when required by policy.
- Repeating the call with the same idempotency key (if supported by the business logic) does not create two records.

If the response is lost right after commit, the Client may receive a timeout. Tests must verify backend state **independently** of the client response; do not assume rollback occurred.

### Do Not Use the Model as the Source of Truth

A final `ChatClient` answer such as "Order is in transit" could be guessed by the model. MCP Server tests must prove **the handler received `tools/call`** and returned a valid result before checking the model's answer in a separate test.

## 12. Real HTTP Testing Framework Without Mixing Framing

Using the MCP Java SDK Client handles protocol version, session, SSE framing, and JSON-RPC correlation more accurately than hand-crafting HTTP bodies. However, sometimes you need to capture raw HTTP for diagnostics.

### Reference Request

```http
POST /mcp HTTP/1.1
Host: 127.0.0.1:<dynamic-port>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"it-client","version":"1.0"}}}
```

The response may be:

- An HTTP JSON body if the transport chooses a JSON response.
- An SSE stream with events containing JSON-RPC messages.
- An early HTTP error such as `401` if the endpoint requires a Bearer token.
- A response with `Mcp-Session-Id` when the Server uses a stateful transport.

**Do not always parse the body with `ObjectMapper.readTree(responseBody)`**: with `Content-Type: text/event-stream`, it is an SSE stream rather than a single JSON object. The MCP SDK Client is already built to parse transport framing and correlate requests/results.

### When Raw HTTP Tests Are Needed

Use raw HTTP for tests **at the HTTP layer**: 401 challenge, 404 wrong endpoint, 405 unsupported GET, wrong Content-Type/Accept, TLS/Origin. Use the SDK MCP Client for **success contracts**: initialize, tools/list, resources/prompts, tool calls, and notification lifecycle.

## 13. Real MCP Server and Authentication/Authorization Testing

When the HTTP server uses Spring Security OAuth2 Resource Server:

1. Requests without a token to a protected endpoint must receive **HTTP 401**.
2. JWTs with wrong issuer/signature/audience/expiry must be rejected.
3. Valid tokens missing required scopes must be denied at the **right enforcement layer**.
4. Valid scopes still must not allow accessing another tenant's records.
5. Tools hidden from the catalog must still enforce authorization when called directly.
6. Write tools require approval/idempotency when mandated by policy.
7. Never return raw tokens or another tenant's data inside error messages.
8. MCP session IDs do not replace access tokens.

### Principal Fixtures

| Profile | Identity | Permissions | Test |
| --- | --- | --- | --- |
| `P0` | Anonymous | None | 401 on HTTP |
| `P1` | `alice` tenant alpha | `orders:read` | Can read A-1001 |
| `P2` | `bob` tenant beta | `orders:read` | Cannot read A-1001 |
| `P3` | `operator-alpha` | `tickets:write` + approval | Allowed to create valid ticket |
| `P4` | `viewer-alpha` | Missing `orders:read` | Deny |
| `P5` | Service token | Service-only scope | Does not automatically carry user permissions |
| `P6` | Wrong-audience/expired token | Invalid | 401 before MCP handler |

**MockMvc `jwt()` is not enough to prove the real JWT validator**, because it typically injects an already-authenticated principal. You need integration through the Spring Security HTTP filter testing valid/invalid issuer/audience/signature using an AS/JWKS fixture or introspection test.

### Scopes and Tenant Checks

A test with an `orders:read` token querying `A-1001` should PASS **only if** the Server verifies the valid tenant. A token with the right scope but tenant beta reading A-1001 must DENY. **Never take a `tenantId` supplied by the model in tool arguments** to grant access.

### The Danger of the `OrderState` Test in Section 6

The basic `OrderState` only maps `orderId` and does not check principal/tenant. If used in the security suite, cross-tenant tests will fail to enforce isolation. You must add an `OrderAuthorizationService` layer enforced on the Server with a trusted principal and tenant-scoped repository queries, or a fake repository with real tenant checks. **Never label a demo without authorization as security PASS.**

## 14. Structuring Security Integration Tests at the Right Layer

One organizational layout:

```text
McpTransportIT
  - Server boots with RANDOM_PORT
  - SDK Client initialize/listTools/callTool

McpHttpAuthenticationIT
  - Missing bearer -> 401
  - Expired/wrong audience -> 401
  - Valid token -> initialize

McpToolAuthorizationIT
  - Allowed scope + same tenant -> result
  - Missing scope -> denied
  - Wrong tenant -> denied without data
  - Mutating tool denied -> no side effect

McpChatClientIT
  - Provider catalog and tool metadata
  - Model tool_call -> MCP Server
  - Tool error -> safe model response
```

Splitting suites helps pinpoint where failures occur. Do not let a "red" Spring Security test make every MCP contract test fail ambiguously. For authenticated endpoints, the MCP SDK Client fixture must provide the Bearer token via the release's transport API.

### Never Take Secrets from Prompts

Wrong:

```json
{
  "name": "lookup_order_status",
  "arguments": {
    "orderId": "A-1001",
    "accessToken": "test-secret"
  }
}
```

Access tokens belong in the **HTTP Authorization header**, not tool arguments. When the Server runs over STDIO, use process/OS identity or an app-specific mechanism; do not assume HTTP OAuth automatically appears on stdin.

## 15. Handling Errors at the Right Layer in Integration Tests

| Error Layer | Example | Oracle |
| --- | --- | --- |
| **HTTP/transport** | 401, 404 path, TLS error, EOF/timeout | Client observes transport/auth failure; no fake tool result |
| **JSON-RPC** | `-32601 Method not found`, invalid params | JSON-RPC `error` matching contract |
| **Tool execution** | Out-of-scope/unavailable order, business conflict | `CallToolResult.isError=true` if handler dispatched per contract |
| **Application Host** | `ToolCallbackProvider` missing callbacks | Diagnose wiring; do not blame MCP Server |
| **Model** | Model fails to call tool | Do not infer handler failure |
| **Business uncertainty** | DB committed then response lost | `UNKNOWN` until reconciliation |

### Non-Existent JSON-RPC Method Request

```json
{
  "jsonrpc": "2.0",
  "id": 70,
  "method": "not-a-real-mcp-method",
  "params": {}
}
```

Common JSON-RPC expectation:

```json
{
  "jsonrpc": "2.0",
  "id": 70,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

Check your implementation/version to determine status/framing and `error.data` structure. Do not force a tool handler error into JSON-RPC `-32601` just because it shares the HTTP path.

### Business Tool Error

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Unable to access the requested order."
      }
    ],
    "isError": true
  }
}
```

Do not assume `isError=true` comes automatically from throwing a Java exception unless the Starter/SDK is proven to wrap exceptions safely. A simple `@Tool` handler might return error text while still setting `isError=false`. To test the MCP tool-error contract, use the **version-appropriate server-side API that builds `CallToolResult`** or a supported error-handling adapter.

### Errors Must Not Leak Internals

Inject a mock exception containing:

```text
jdbc:postgresql://db-internal:5432/orders
Authorization: Bearer secret-token
SELECT * FROM customer WHERE email='private@example.test'
```

Public expectation: safe error code/message with no tokens, URLs, SQL queries, stack traces, or emails. Tests should check not only `isError` on the response, but also the content and unprotected log sinks.

## 16. Priority Failure Injection Scenarios

A real MCP Server must tolerate faults at transport boundaries and dependencies.

| Fault | Injection Point | What to Verify |
| --- | --- | --- |
| **Process fails to start** | Wrong STDIO executable/command | Client receives startup error, does not hang |
| **Wrong HTTP path** | `/mcp-wrong` | 404/routing error; does not call wrong tool |
| **Client/Server protocol version mismatch** | Initialize | Negotiates/rejects per spec; does not fake compatibility |
| **Expired MCP session** | Server restart/invalid session | Does not reuse old session for another caller |
| **Proxy buffers SSE** | Gateway/ingress | Client sees delayed notifications; measure latency |
| **HTTP 401** | Missing/expired token | Exercises valid token issuance flow; no auth bypass |
| **HTTP 403 / tool deny** | Missing scope/tenant | No side effects |
| **Backend read timeout** | Repository/service | Safe error, bounded by deadline |
| **Backend write timeout before commit** | Ticket repository | Does not claim committed |
| **Backend write response lost after commit** | Gateway after DB transaction | Outcome UNKNOWN then reconcile |
| **Connection closed mid-tool-call** | HTTP/STDIO transport | Cleanup, cancellation policy, no leaks |
| **Tool schema changed** | Tool registration/restart | Catalog diff from snapshot is detected |
| **Duplicate tool name across Servers** | Multi-server client | Does not route to wrong connection |
| **Audit sink failure** | Logging/outbox | Behavior follows approved fail-closed/fail-open policy |
| **Concurrent calls** | Server execution model | No mixing of JSON-RPC IDs, principals, or tenants |
| **Oversized request** | HTTP parser / MCP schema | Enforces size limit, no OOM |

### Fault Injection Must Be Deterministic and Cleaned Up

Avoid `Thread.sleep(30000)` which creates flaky timeouts. Instead, use:

- A `CountDownLatch` or barrier in the fake backend.
- The application's fake clock/deadline abstraction.
- An HTTP stub server whose responses are blocked on a test signal.
- Testcontainers with a real DB service when testing real transactions/connections.
- A test reverse proxy or network fault proxy when testing SSE/TLS.
- Process fixtures for STDIO with deterministic exit codes/EOF.

Fault injection tools must run only in **isolated test environments**, never against production MCP Servers. Every test with timeouts must have a **hard limit** so CI never hangs indefinitely.

## 17. Lifecycle: Avoiding Client, Server, and Session Leaks

With `@SpringBootTest(RANDOM_PORT)`, Spring Test usually manages the `ApplicationContext` via context caching; however, **MCP SDK Clients created by the test** must be closed explicitly.

### Recommended Sequence

```text
@BeforeEach:
  reset fake backend state (only when not shared by concurrent tests)
  create MCP HTTP transport pointing to random port
  create MCP SDK Client
  initialize + confirm session ready

@Test:
  listTools / callTool / assert contract + side effects

@AfterEach:
  close MCP SDK Client
  close transport if API requires separate closing
  wait/check no in-flight operations remain
  restore fixture
```

### Parallel Test Execution

Spring context caching can cause multiple test classes to share the same `OrderState` singleton bean. If test A resets counters while test B is calling a tool, assertions become flaky. Options include:

- Disable parallel execution for tests sharing mutable state.
- Use per-test fixture namespaces/tenants/record IDs.
- Use isolated database transactions/test data.
- Use `@DirtiesContext` when resetting the entire Server is required, understanding its high startup cost and avoiding overuse.
- Create a fresh Client per test to avoid reusing broken sessions.

**Never delete another test's data.** With multiple Server instances, ports and sessions must be clearly partitioned.

### Delayed Responses After Test Completion

If the backend keeps running after a test timeout, Client cleanup may not stop the worker. You need a cancellation/deadline policy and side-effect checks. Do not assume "test finished" means all Server tasks have stopped.

## 18. Testing a Real STDIO Server via Subprocess

Although this lesson focuses on Spring Boot HTTP, projects may also support a STDIO MCP Server. For real STDIO integration testing, you must **spawn a child process** rather than calling the main class in a unit test.

```mermaid
flowchart LR
    J["JUnit integration test"] --> P["ProcessBuilder<br/>java -jar server-test.jar"]
    J --> C["MCP SDK Client<br/>STDIO transport"]
    C <-->|"stdin / stdout JSON-RPC"| P
    P --> B["MCP Server handlers<br/>fake backend"]
    J --> E["Assert output + exit + cleanup"]
    B --> E
```

Checkpoints:

1. Executable/working directory is configured with a **trusted path**.
2. The MCP SDK Client is attached to the real STDIO process.
3. The Server reserves **stdout exclusively for JSON-RPC**; logs/stack traces must go to stderr per policy.
4. `initialize`, `tools/list`, `tools/call` succeed before the process exits.
5. Early process exit → Client receives a clear EOF/transport failure.
6. Closing the Client terminates the process and resources; no orphan processes remain.
7. Concurrent requests correlate by JSON-RPC `id` without mixing responses.
8. Do not pass tokens or secrets via command-line arguments unnecessarily; process lists can expose them.

### STDIO Client Pseudocode

```text
# PSEUDOCODE — classes/methods depend on MCP Java SDK version

command = trustedJavaExecutable + [
    "-jar", absolutePathToBuiltMcpStdioServer
]

transport = sdkStdioTransport(command, sanitizedEnvironment)
client = sdkSyncClient(transport, requestTimeout)
client.initialize()
assertToolsListAndCallTool(client)
client.close()
assertProcessExitedWithoutLeakingResources()
```

Do not run `SpringBootTest(RANDOM_PORT)` and treat it as a STDIO test: they are **two different transports**. If the STDIO Server needs Spring Boot configuration to disable the web server, use the release's valid application configuration and apply it only for test mode.

## 19. Connecting with ChatClient: Testing the Host Layer Separately

Passing MCP Server integration tests does not guarantee `ChatClient` sends the right tool definitions to the model. Some Spring AI versions provide an API like `ChatClient.Builder.defaultToolCallbacks(ToolCallbackProvider...)`; providers may aggregate multiple MCP Clients.

### Layered Test Separation

```text
Layer A — MCP SDK Client:
  initialize -> tools/list -> tools/call
  assert MCP contract and Server business effect

Layer B — Spring AI MCP adapter:
  MCP tools -> ToolCallbackProvider
  assert names, schemas, routing, no duplicate tool identity

Layer C — ChatClient:
  tool definitions -> model request
  model tool call -> ToolCallback -> MCP Server
  result/error -> model response
```

A solid Layer C test can use a mock model with **deterministic tool-call responses** (not a mock MCP Server) to avoid remote model randomness. Afterwards, run a real-model E2E test based on provider compatibility requirements.

### Invalid Inferences to Avoid

- `ChatClient` answering correctly **does not prove** it called the tool.
- Having a provider bean **does not prove** the Starter picked it up and registered callbacks.
- A tool filtered from the model-visible list **does not prove** the Server blocks direct `tools/call`.
- An `isError=true` result **is not necessarily** translated identically into a UI error across adapter versions.
- Closing the user's HTTP response **does not guarantee** the MCP Client sent `notifications/cancelled`.

### End-to-End Assertions

An E2E test needs to observe:

```text
model tool_call name + arguments
  -> ToolCallback executed
  -> MCP Client tools/call
  -> MCP Server handler invocation
  -> business result / effect
  -> CallToolResult
  -> ChatClient response
```

You can correlate these with application-generated trace IDs and invocation IDs, but **do not use them as credentials** or trust values claimed by the model.

## 20. Testing Resources and Prompts on a Real Server

An MCP Server does not only provide tools. If the Server advertises `resources` or `prompts` during `initialize`, extend your fixture:

| MCP Operation | What to Verify |
| --- | --- |
| `resources/list` | URI, name, MIME, cursor if supported |
| `resources/read` | Correct text/blob content and tenant isolation |
| `resources/subscribe` when advertised | Update notifications per contract |
| `prompts/list` | Prompt name, description, required arguments |
| `prompts/get` | `GetPromptResult.messages` with proper roles/order |
| `prompts.listChanged` when advertised | Catalog refreshes when list changes |

Do not call `resources/read` blindly when the Server did not advertise that capability and conclude the Server is broken; classify it as unsupported/N/A according to product requirements. Conversely, if the application **commits to providing prompts/resources**, failing to advertise the capability is a **FAIL**, not N/A.

### Spring AI Mapping Notes

MCP prompt messages can contain `user`/`assistant` roles and non-text content. When using Spring AI `ChatClient`, map them to Spring AI Messages according to model capabilities while preserving trust boundaries; never promote tool/resource content into system instructions.

For sensitive resources, tenant read tests must enforce isolation **at the MCP Server**; the UI/model must never receive cross-tenant content even if the Client can guess the URI.

## 21. Testing Concurrency and Stateful Sessions

An HTTP MCP Server may serve multiple MCP Clients concurrently. When using stateful Streamable HTTP:

- `Mcp-Session-Id` may appear after initialization.
- JSON-RPC request IDs typically correlate **within a session/connection scope**, not as global IDs.
- Client A's ToolCall must never return results/notifications to Client B.
- Tokens/tenants from principal A must never apply to session B.
- Shutdown/reconnect must not preserve an expired session ID as a permanent credential.

### Two-Client Scenario

```text
Client A:
  principal = alice / tenant alpha
  jsonRpcId = 10
  tools/call lookup_order_status(A-1001)

Client B:
  principal = bob / tenant beta
  jsonRpcId = 10
  tools/call lookup_order_status(B-1001)
```

Both may use `id=10` without mixing responses. A negative test should have Client B call `A-1001` and verify **DENY + no alpha data leaked**.

### If the Server Runs Stateless

Do not assume `Mcp-Session-Id` is present when the transport/Server is stateless. Tests must follow **the contract of the configured mode**, not force every Server to emit session headers. To cover both, run two suites or profiles for the modes supported by your version.

## 22. Testing Timeouts and Ambiguous Side Effects

A valuable test case for `create_support_ticket`:

```text
T0: Client sends tools/call(create_support_ticket).
T1: Server authenticates/authorizes ALLOW.
T2: Repository commits ticket T-504.
T3: Network fault drops the response.
T4: Client times out.
T5: Host does not know whether the ticket was created.
T6: Test queries repository by idempotency key.
```

**Wrong:** assert "Client timeout → no new ticket".

**Right:** verify the effect. If ticket T-504 exists, audit records `COMMITTED` or a reconciliation event exists; Host may mark `OUTCOME_UNKNOWN` until verified. Retry only if idempotency is supported and total attempts are bounded.

### Controlled Test Sequence

```text
1. Fake backend blocks right before commit using a latch.
2. Test thread confirms server entered the handler.
3. Release backend to commit.
4. Proxy/harness drops response after commit.
5. MCP Client observes timeout/EOF.
6. Check ticket count from an independent source.
7. If idempotency is supported, send retry with same key.
8. Assert exactly one ticket was created.
9. Clean up proxy/client/server and latch in finally.
```

If you only catch `TimeoutException` and declare PASS, you have missed the most critical check: **the real side effect**.

## 23. Recording Reliable Evidence

An integration test can turn green yet still be hard to diagnose when production breaks if it fails to capture minimum diagnostics.

### Fields to Record

```text
testRunId
testCaseId
testTimestamp
serverBuildId
springBootVersion
springAiBomVersion
mcpJavaSdkResolvedVersion
transport
endpointPath
actualHttpPort (test local only)
requestedProtocolVersion
negotiatedProtocolVersion
serverCapabilities
clientCapabilities
authenticatedPrincipalType
tenantTestPartition
mcpMethod
originalToolName
responseLayer: HTTP / JSON_RPC / TOOL_RESULT
httpStatus
jsonRpcErrorCode
toolIsError
businessEffect
correlationId
durationMillis
```

This is a **project-defined evidence schema**, not a standard MCP protocol event.

### Never Record

- Raw Authorization/Bearer headers, client secrets, refresh tokens, raw JWTs.
- Customer names, addresses, emails, real order data.
- Full private tool arguments or resource content when unnecessary.
- Full `Mcp-Session-Id` when unnecessary.
- Stack traces containing tokens/SQL queries in public CI artifacts.

**Keep only redacted traces with restricted access.** A test failing due to a wrong-audience token needs a reason code logged, not the raw token printed.

### Avoid Test Oracles Relying on the Same Source

If both the response and the audit record are fabricated as `SUCCESS` by the same fake service, a test can pass even if the DB has no ticket. Write tools must be checked via an independent source: repository state, outbox row, or appropriate transaction record.

## 24. Real MCP Server Integration Test Matrix

The test set below can be split into multiple classes/suites. For negative cases, **PASS means rejecting at the right layer, leaking no data, and creating no invalid side effects**.

### Lifecycle and Initialization

| ID | Scenario | Oracle |
| --- | --- | --- |
| `BOOT-01` | Spring Boot runs with RANDOM_PORT | Port > 0, real HTTP listener |
| `BOOT-02` | Spring AI MCP Server Starter enabled | SDK Client initializes successfully |
| `BOOT-03` | MCP Server name/version configured | Matching `serverInfo` |
| `BOOT-04` | Compatible client/server versions | Clear negotiated protocol version |
| `BOOT-05` | Incompatible versions | Rejected/negotiated per spec, no faked compatibility |
| `BOOT-06` | Server restart or context refresh | Old client handles session/lifecycle properly |
| `BOOT-07` | Test closes Client | No leaked sockets/listeners |
| `BOOT-08` | Two Clients initialize concurrently | Sessions/IDs do not collide |

### Tool Contract and Data

| ID | Scenario | Oracle |
| --- | --- | --- |
| `TOOL-01` | `tools/list` | Contains `lookup_order_status` |
| `TOOL-02` | Input schema | Contains `orderId` with proper type/required |
| `TOOL-03` | `tools/call(A-1001)` | `IN_TRANSIT` and handler count +1 |
| `TOOL-04` | `tools/call(A-1002)` | `DELIVERED` |
| `TOOL-05` | Non-existent tool | MCP/SDK error matching contract |
| `TOOL-06` | Missing `orderId` | Validation error, wrong handler not called |
| `TOOL-07` | Wrong type for `orderId` | Safe error, no leaked exception |
| `TOOL-08` | Handler reports known error | `isError` matches contract |
| `TOOL-09` | Handler throws unexpected exception | No stack/SQL/token leaked |
| `TOOL-10` | Authorized write tool | Creates exactly one ticket |
| `TOOL-11` | Denied write tool | No ticket created |
| `TOOL-12` | Tool catalog changes with `listChanged` | Client refreshes inventory properly |
| `TOOL-13` | Duplicate tool name across Servers | Does not misroute |

### HTTP Transport

| ID | Scenario | Oracle |
| --- | --- | --- |
| `HTTP-01` | POST to real endpoint | Valid JSON-RPC response/SSE |
| `HTTP-02` | POST to wrong endpoint | HTTP 404/routing failure |
| `HTTP-03` | Wrong Accept/Content-Type headers | Proper content negotiation error |
| `HTTP-04` | SSE response | Client parses events and result correctly |
| `HTTP-05` | GET SSE when supported | Stream protected and receives notifications |
| `HTTP-06` | Unsupported GET | Rejected per contract |
| `HTTP-07` | Session header when Server is stateful | Valid session accepted; invalid session rejected |
| `HTTP-08` | Stateless Server | Does not enforce mandatory session ID |
| `HTTP-09` | Gateway buffering/timeout | Transport/latency issue detected |
| `HTTP-10` | Proxy path rewrite | Client still reaches exact endpoint |
| `HTTP-11` | Invalid TLS hostname/certificate | Client refuses connection |
| `HTTP-12` | Oversized request/response | Enforces limit, no resource exhaustion |

### Authentication and Authorization

| ID | Scenario | Oracle |
| --- | --- | --- |
| `AUTH-01` | HTTP missing Bearer | 401, handler does not run |
| `AUTH-02` | JWT wrong issuer/audience/signature | Rejected |
| `AUTH-03` | Expired JWT | Rejected |
| `AUTH-04` | Has `orders:read` for same tenant | Returns exact status |
| `AUTH-05` | Missing `orders:read` | DENY, no status leaked |
| `AUTH-06` | Has scope but wrong tenant | DENY, no data leaked |
| `AUTH-07` | Model sends fake `tenantId` | No privilege escalation |
| `AUTH-08` | Hidden tool called directly | Server still enforces permissions |
| `AUTH-09` | Service principal without user identity | Does not inherit user permissions |
| `AUTH-10` | Write tool missing approval | No ticket created |
| `AUTH-11` | Switching principal between connections | No auth/session leak |
| `AUTH-12` | Resource/prompt embeds cross-tenant data | Not exposed when feature is enabled |

### Errors, Resilience, and Cleanup

| ID | Scenario | Oracle |
| --- | --- | --- |
| `ERR-01` | Unknown JSON-RPC method | JSON-RPC error, no fake tool result |
| `ERR-02` | HTTP 401/403 | Distinguishes auth error from tool error |
| `ERR-03` | Tool `isError=true` | Client reads outcome accurately |
| `ERR-04` | Backend read timeout | Safe error, bounded by deadline |
| `ERR-05` | Backend write timeout before commit | Does not claim committed |
| `ERR-06` | Backend commits then response lost | Client UNKNOWN, reconciles cleanly |
| `ERR-07` | Retry with same idempotency key | Only one side effect |
| `ERR-08` | Client disconnects mid-tool-call | Clear cleanup and cancellation policy |
| `ERR-09` | Server shuts down mid-request | Client receives transport failure |
| `ERR-10` | Delayed progress notification | Does not alter terminal state |
| `ERR-11` | Cancellation arrives after commit | Does not claim rollback |
| `ERR-12` | Concurrent tool calls | Request IDs/results do not mix |
| `ERR-13` | Audit sink temporarily unavailable | Follows policy, does not hide commit |
| `ERR-14` | Test fixture not reset | Suite detects data pollution |
| `ERR-15` | Client close called multiple times | Idempotent cleanup or per contract |
| `ERR-16` | SDK version change | Contract tests catch regressions |

### Spring AI and Extended Features

| ID | Scenario | Oracle |
| --- | --- | --- |
| `AI-01` | MCP tools as `ToolCallbackProvider` | Correct names/schemas |
| `AI-02` | Provider wired into `ChatClient` | Model request sees right callbacks |
| `AI-03` | Model tool call via real Client | MCP Server handler executes |
| `AI-04` | Tool error via ChatClient | Does not fabricate business results |
| `AI-05` | Supported resources/prompts | List/read/get via MCP Client succeed |
| `AI-06` | Prompt role mapping | Messages have proper role/order |
| `AI-07` | Multiple MCP Servers | Tool identities/credentials do not mix |
| `AI-08` | Optional progress/cancel if required | Real E2E capability or marked UNSUPPORTED |

**Never mark unrun tests as PASS.** For optional features not required by the product and not advertised by the Server, record N/A/UNSUPPORTED with a reason; if the product requires it but the SDK lacks the API, document the blocker/gap clearly.

## 25. Running Suites in CI and Preventing Flakiness

### Grouping by Speed

| Group | When to Run | Priority |
| --- | --- | --- |
| Unit/domain policy | Every commit | Very high |
| MCP Server HTTP smoke | Every PR | High |
| MCP contract matrix | Every PR or main build | High |
| Security integration | Every PR with auth fixtures | Very high |
| STDIO subprocess | Every PR if supported by product | High |
| Proxy/TLS/SSE fault injection | Integration/nightly pipeline if resource-heavy | High for production HTTP |
| Model-provider E2E | Per release or model/provider change | Risk-dependent |

### Common Causes of Flakiness

- Hardcoding port `8080` causing CI conflicts.
- Using `Thread.sleep` instead of readiness checks/deadlines.
- Test cases sharing a mutable singleton while running in parallel.
- Creating the SDK Client before the Spring context opens its port.
- Tests expecting JSON bodies even when the Server picks SSE.
- Tests depending on tool name ordering or JSON key order.
- Stateful Server where tests omit session headers or initialized lifecycle.
- Tokens expiring due to system clock instead of a fake clock.
- Remote models changing tool selection or latency.
- Tests forgetting to close transports/processes, leaving stale connections for the next test.
- Tests asserting only the model's answer without observing the tool call.

### Timeout Policy

Configure timeouts **deliberately across multiple layers**:

```text
JUnit test deadline:
MCP SDK Client request timeout:
HTTP client connect/read timeout:
Spring server business operation deadline:
Downstream DB/HTTP timeout:
Grace period for cancellation/cleanup:
```

Avoid conflicting timeouts that create false failures. For example, a JUnit timeout shorter than container startup causes tests to fail before the Server can even be diagnosed.

### Retrying Test Failures?

Do not automatically rerun all failed tests until green without preserving the cause. For transport-related flakiness, retries may help diagnosis, provided you record **attempt count and failure trace**, and especially **never retry write tools outside an idempotency policy**.

## 26. Ordered Hands-On Walkthrough

### Step 1 — Create the Spring Boot MCP Server Application

Pick the release-appropriate Starter, enable Streamable HTTP, and configure the real endpoint. Register `OrderTools` via `ToolCallbackProvider`. Test context startup on `RANDOM_PORT`.

### Step 2 — Create a Deterministic Fake Backend

Use `OrderState` with `A-1001=IN_TRANSIT`, `A-1002=DELIVERED`, invocation counters, and ticket counts. Never use production data; when adding security, use a backend with tenant enforcement.

### Step 3 — Create an MCP SDK Client on the Random Port

In `@BeforeEach`, use the version-specific Streamable HTTP transport builder pointing to `127.0.0.1` and the actual port. Set a request timeout. Create a real MCP Client and call `initialize` per SDK.

### Step 4 — Assert the Tool Catalog

Call `tools/list`, verify tool names and input schemas. Confirm `lookup_order_status` actually exists rather than relying on the count of `ToolCallbackProvider` beans.

### Step 5 — Assert Tool Execution

Call `tools/call(lookup_order_status, {orderId:"A-1001"})`. Verify `isError`, text content, counter incremented by exactly one, and no ticket side effects.

### Step 6 — Assert Negative Cases

Call a non-existent tool name, omit a required input, and trigger a domain error from the handler. Verify the response is at the right JSON-RPC/tool layer with no leaked exceptions. For HTTP route tests, send requests without a Bearer token if auth is enabled.

### Step 7 — Add Security

Use a test issuer/JWKS or mock introspection, testing an authorized principal, missing scope, wrong tenant, and wrong-audience token. Test **real** Server authorization, not just ChatClient-side tool filtering.

### Step 8 — Add Fault Injection

Use backend barriers to simulate timeouts, failures before/after commit, Server restarts, HTTP SSE disconnects, or STDIO EOF depending on your product. Evaluate business effect state and cleanup.

### Step 9 — Add ChatClient Integration

Once the MCP contract passes, register MCP callbacks with `ChatClient` per your release. Use a deterministic test model to trigger a tool call; verify the callback hit the real MCP Server and handled results/exceptions properly.

### Step 10 — Acceptance and Evidence Archival

Aggregate groups `BOOT`, `TOOL`, `HTTP`, `AUTH`, `ERR`, `AI`. Store a report containing versions, transport, endpoint, status per case, redacted requests/responses, side effects, and remaining gaps.

## 27. Acceptance Report Template

```markdown
# Spring Boot Real MCP Server Integration Test — Acceptance

Environment:
- Spring Boot version:
- Spring AI BOM / MCP Server Starter:
- MCP Java SDK resolved version:
- Negotiated protocolVersion:
- Server application build:
- HTTP programming model (MVC/WebFlux):
- Transport and path:
- Random port verified:
- Auth mode and test issuer:
- ChatClient/ToolCallback version:

Real components:
- SpringBootTest(webEnvironment=RANDOM_PORT):
- Spring AI MCP Server auto-configuration:
- Real MCP SDK Client:
- Successful initialize:
- tools/list:
- tools/call:
- Tool handler invocation evidence:
- Client/transport close:

| Test group | IDs | PASS/FAIL/BLOCKED/N/A | Evidence |
| --- | --- | --- | --- |
| Boot/lifecycle | BOOT-01..BOOT-08 | | |
| Tool contract | TOOL-01..TOOL-13 | | |
| HTTP transport | HTTP-01..HTTP-12 | | |
| Authentication/authorization | AUTH-01..AUTH-12 | | |
| Error/resilience | ERR-01..ERR-16 | | |
| Spring AI integration | AI-01..AI-08 | | |

Security assertions:
- Missing/wrong-audience bearer rejected:
- Tool-level scope + tenant checks:
- Unauthorized side effects absent:
- No token/stack/PII in public error:

Failure scenarios:
- Server startup/shutdown:
- Wrong endpoint:
- Schema validation:
- Transport timeout:
- Commit-before-response-loss:
- Reconnect/session change:
- Concurrency and cleanup:

Evidence:
- initialize request/response (redacted):
- negotiated version + capability snapshot:
- tools/list schema:
- tools/call success and error results:
- handler counter/database effect:
- HTTP status/SSE traces:
- ChatClient -> MCP tool trace:
- Open issues/compatibility gaps:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** there is **evidence of running a real MCP Server/transport** in Spring Boot, a real client initialized and called a tool, catalog/schema and results are accurate; negative errors are safe, permissions are enforced on the Server when security is required, cleanup leaves no leaks, and no uncertain side effects are hidden. Skeleton code not yet wired to the real SDK cannot count as executed tests.

## 28. Common Pitfalls and How to Fix Them

| Pitfall | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Mocking `McpServer` and claiming integration passes | Does not test protocol/transport | Use a real MCP SDK Client and Server |
| Only calling `OrderTools.lookupOrderStatus()` | Skips registration/JSON-RPC | Test `tools/list` and `tools/call` |
| Using `@SpringBootTest(MOCK)` while claiming real HTTP | No HTTP socket server | Use `RANDOM_PORT` |
| Hardcoding `localhost:8080` | Port conflicts/wrong process | Inject `@LocalServerPort` |
| Calling Client before context readiness | Intermittent connection refused | Initialize after the port is ready |
| Mixing Streamable HTTP and legacy SSE | Wrong endpoint/handshake | Lock transport and version |
| Skipping `initialize` even if `tools/call` works "by chance" | Violates lifecycle | Complete the MCP handshake |
| Asserting only HTTP `200` | `isError=true` could still be set | Assert MCP typed result |
| Parsing SSE as JSON | Parser failure | Use the MCP SDK transport |
| Treating error text as a successful result | Fails to check `isError` | Test error contract on the wire |
| Testing only tool count | Wrong names/schemas still pass | Assert names and schemas |
| Tool description says "authorized" without handler checks | Data leak/side effects | Server-side authz |
| Treating MockMvc `jwt()` as real JWT validation | Skips signature/audience validators | Token/decoder integration tests |
| Taking tenant from arguments | Model can spoof permissions | Authenticated principal + tenant ACL |
| Write test asserts only the response | Wrong/duplicate commits go unnoticed | Assert DB/outbox effect |
| Treating timeout as rollback | Backend may already have committed | Unknown/reconcile |
| Using `Thread.sleep` to reproduce races | Flaky tests | Latches/fake clock/fault injection |
| Sharing singleton counters across parallel tests | Counts mutate across tests | Isolation/controlled reset |
| Failing to close Client/transport | Socket/connection leaks | `@AfterEach` cleanup |
| Logging tokens/PII in CI logs | Credential exposure | Redaction/test credentials |
| Treating a right `ChatClient` answer as tool execution | Model might guess | Trace callback + Server |
| Running only HTTP and declaring STDIO passes | Does not check process framing | Separate subprocess suite |
| Copying builders from a different MCP SDK release | Compile/runtime failure | Lock version, adapt API, and test |
| Asserting bean non-null without SDK calls | Does not prove integration | Require real initialize/list/call |

## 29. Self-Check Questions

1. Why does a unit test calling `OrderTools` directly not prove the MCP Server works?
2. What is the key difference between `@SpringBootTest(RANDOM_PORT)` and `@SpringBootTest(MOCK)`?
3. When is it valid to use a fake repository and still call it an MCP Server integration test?
4. Why should tests use a **real MCP Java SDK Client** instead of a mock client?
5. What must tests verify during `initialize` and negotiated protocol version?
6. Why is asserting `tools/list` contains two tools not enough?
7. On a successful `tools/call`, what should be asserted besides text output?
8. If an HTTP `200` response has `CallToolResult.isError=true`, how should the test classify it?
9. Why can SSE framing not always be parsed as a single JSON body?
10. When the Starter does not automatically register the `ToolCallbackProvider` bean, what factors must be checked?
11. Why does Spring Security Test's mock `jwt()` not prove valid token signature/audience checks?
12. Can an HTTP Server using an issued `Mcp-Session-Id` skip Bearer auth on subsequent requests?
13. When Client A and Client B use the same JSON-RPC `id`, how must the Server keep them distinct?
14. If a Client loses the response after the Server commits a ticket, can the operation be assumed completely failed?
15. How can real side effects be verified without relying solely on the response or audit events?
16. In STDIO mode, why must stdout be reserved exclusively for JSON-RPC?
17. Why does `Thread.sleep` commonly make integration tests flaky?
18. Why should a shared singleton counter not be used across parallel tests?
19. If `ChatClient` produces a reasonable answer, how do you prove an MCP tool was actually called?
20. When a Server supports only tools and not resources/prompts, how should those test results be classified?
21. Which resources must be cleaned up when a test finishes?
22. What evidence should each test record to distinguish protocol, transport, and business errors?
23. Why must real tokens never be published in CI artifacts?
24. Why can a test skeleton without an actual `client.initialize()` call never be marked PASS?
25. When upgrading Spring AI or the MCP Java SDK version, which regression groups should be rerun?

**Remember:** integration testing a **real MCP Server** in Spring Boot requires **`@SpringBootTest(RANDOM_PORT)` + real Spring AI MCP Server/transport + real MCP SDK Client + real MCP initialization/tool call**. Only then can you assert catalog/schema, business results, errors, permissions, and cleanup. A fake backend keeps the suite stable, whereas mocking the MCP Server/Client bypasses wire-level JSON-RPC verification. Lock versions, test layer by layer, and cross-check side effects; with `ChatClient`, trace the model tool call all the way to the real handler instead of trusting the model's answer as evidence.
