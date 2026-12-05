# Hands-On Migration from STDIO to Streamable HTTP

## Practice Objectives

In the **Business Assistant Capstone Using MCP** chapter of the **SPRING_AI_MCP** module, we migrate a Spring AI system currently running an **MCP Server over STDIO** to a **standalone MCP Server over Streamable HTTP**, and then prove that `ChatClient` still uses the right tools, resources, prompts, access controls, and error handling.

This capstone combines the module's core skills: building MCP Servers and Clients, selecting transports, wiring tool callbacks into `ChatClient`, defining JSON Schema contracts, enforcing permissions, and testing timeout/disconnect cases. The goal is not merely getting `/mcp` to return HTTP 200. A successful migration must **preserve business contracts, secure the new network endpoint, protect write-action intent, and provide a rollback plan**.

After this lesson, you will be able to:

1. Clearly distinguish STDIO transport and Streamable HTTP without confusing them with legacy HTTP+SSE, stateless mode, or other protocol variants.
2. Establish a **STDIO baseline**: host launches child server, `initialize`, catalog discovery, and read/write tool calls with mock data.
3. Extract the MCP Server into a standalone HTTP service with its own lifecycle, pick the right **WebMVC or WebFlux starter**, and enable `spring.ai.mcp.server.protocol=STREAMABLE`.
4. Migrate Spring AI's MCP Client from `stdio.connections` to `streamable-http.connections` without registering duplicate tool connections.
5. Verify `tools/list`, `tools/call`, `resources/list`, `resources/read`, `prompts/list`, and `prompts/get` before and after migration.
6. Understand `initialize`, JSON-RPC requests/responses, JSON/SSE responses, `Mcp-Session-Id`, version negotiation, and required HTTP headers.
7. Secure the new endpoint with TLS, authentication/authorization, `Origin` validation, tool/object/tenant-scoped permissions, and per-workload secrets.
8. Catch a critical pitfall: **an auto-configured MCP Client may share one session across requests**, so a session is never a user or tenant boundary.
9. Test disconnects, client reconnects, server restarts, timeouts, proxy buffering, and write-tool **idempotency**.
10. Execute canary/rollback workflows, compare latency, inspect logs/traces/metrics, and produce an evidence-backed acceptance report.

> **Scope & Compatibility:** Configurations in this article reflect how Spring AI MCP starters are documented in the referenced releases. **Always check your exact Spring AI BOM, Spring Boot/JDK compatibility, MCP Java SDK, and versioned project docs before applying.** Project names, paths, hostnames, tokens, order data, and ports are lab examples. No build or live deployment was executed on your environment.

## 1. Capstone Scenario: Order Tracking and Cancellation Assistant

The mock system consists of:

- **`support-host`:** Spring Boot application using Spring AI `ChatClient` and MCP Client. Users ask order status or request cancellations.
- **`orders-mcp`:** MCP Server exposing read tool `get_order_status` and write tool `cancel_order`.
- **`knowledge-mcp`:** Auxiliary MCP Server exposing resource `kb://shipping/policy/vi` and prompt `explain_delivery_status`; in this lab, it can stay on STDIO if migrating only one server.
- **`orders-backend`:** Test API or database managing order statuses, audits, and idempotency receipts.
- **Model provider:** configured by host; the model only proposes tool calls and **never grants cancellation authority**.

### Invariant Business Contracts Across Transport Migration

| Capability | Input or URI | Expected Result | Constraints |
| --- | --- | --- | --- |
| `get_order_status` | `orderId: string` | `orderId`, `deliveryStatus`, `updatedAt`. | Read-only; enforce tenant/ownership. |
| `cancel_order` | `orderId`, `reason`, `idempotencyKey` per server contract | Cancellation status or rejection code. | Caller authorized, user confirmed; no duplicate cancellations. |
| `resources/read` | `kb://shipping/policy/vi` | Test version policy text. | Never leak out-of-scope documents. |
| `prompts/get` | `explain_delivery_status` with `orderId` | Appropriate message template. | Never treat returned prompt as authority/system instruction. |

**Changing transport must never silently alter input schemas, tool names, permissions, or result formats.** If contracts must change simultaneously, treat that as a separate API migration and test old clients.

### Test Data States

```text
ORD-1001 — tenant-a, status=CONFIRMED, cancellable
ORD-1002 — tenant-a, status=SHIPPED, not cancellable
ORD-2001 — tenant-b, inaccessible to tenant-a users
ORD-9999 — does not exist

All IDs and statuses in examples are mock data.
```

Start on **sandbox/local** with a mock backend—never run cancellation tools on production data.

## 2. From STDIO Subprocess to Standalone HTTP Service

### Architecture Before Migration

```mermaid
flowchart LR
    U["User"] --> H["support-host / ChatClient"]
    H --> M["Model"]
    H -->|"launch + stdin/stdout"| P["orders-mcp JAR<br/>STDIO child process"]
    P --> B["orders-backend"]
    H -->|"Another STDIO"| K["knowledge-mcp"]
```

The Host **launches** the local MCP Server. Both sides exchange JSON-RPC messages over process stdin/stdout. There is no `/mcp` HTTP socket for a plain STDIO server. The child process can inherit the host's environment and OS privileges unless sandboxed separately.

### Architecture After Migration

```mermaid
flowchart LR
    U["User"] --> H["support-host / ChatClient"]
    H --> M["Model"]
    H --> C["MCP Client<br/>Streamable HTTP"]
    C -->|"HTTPS POST/GET /mcp"| G["Gateway / TLS / Auth"]
    G --> S["orders-mcp HTTP service"]
    S --> B["orders-backend"]
    H -->|"STDIO (if kept)"| K["knowledge-mcp"]
```

`orders-mcp` runs independently with its own host, port, health checks, and identity. The Host **no longer spawns** the orders process; it connects to a configured URL. Protections previously provided by OS/process boundaries must be replaced with **network boundaries, TLS, token validation, authorization, and server deployment controls**.

### Comparison Table

| Property | STDIO | Streamable HTTP |
| --- | --- | --- |
| Startup | Typically client spawns child process. | Standalone service or HTTP process with its own lifecycle. |
| Channel | stdin/stdout | Version-appropriate HTTP POST and GET; JSON or SSE responses. |
| Identity | Process/OS boundary; app handles principal if needed. | HTTP auth/TLS; session/transport never replaces principal. |
| Shareability | Usually one local process bound to client. | Multiple clients/requests hitting shared endpoint. |
| Deployment | Runtime and JAR live on host machine. | Can sit behind gateway and load balancer. |
| Observability | Process exits, stderr, pipe errors. | HTTP statuses, TLS, sessions, proxies, SSE, server metrics. |
| Common failures | stdout polluted by logs, missing env/working dir. | 401/403, routes, headers, proxies, session affinity. |
| New risks | Secrets leaked via child env. | Exposed network endpoint, cross-origin/DNS rebinding, token/session isolation. |

**Key takeaway:** The JSON-RPC tool contract does not change just because transport changes; however, connection semantics, principals, sessions, retries, and deployment change substantially.

## 3. Do Not Confuse Four HTTP/MCP Options

In Spring AI environments, you may encounter:

1. **STDIO:** local subprocess communication.
2. **Legacy HTTP+SSE (`SSE`):** server SSE stream plus a separate message POST endpoint per the older transport.
3. **Streamable HTTP (`STREAMABLE`):** a single HTTP MCP endpoint under the Streamable HTTP protocol supporting POST requests and appropriate JSON/SSE responses.
4. **Stateless Streamable HTTP (`STATELESS`)** or another protocol revision such as `MODERN` in supporting releases: **distinct session/lifecycle models**, not just another name for `STREAMABLE`.

In this lesson, the explicit target is **`STREAMABLE`**. Do not silently pick `SSE`, `STATELESS`, or `MODERN`, as they have different protocol/lifecycle semantics even though some Spring AI releases support multiple modes. In documented Spring AI lines, the typical server property is `spring.ai.mcp.server.protocol=STREAMABLE`; with WebMVC/WebFlux servers, omitting the property can default to legacy SSE in some versions. Verify with a live connection rather than guessing from starter names.

### Does Streamable HTTP Mean Every Request Is Stateless?

**No.** Streamable HTTP can manage **MCP sessions**, even across multi-instance deployments; one session can span multiple HTTP requests. `STATELESS` is a separate option when supported by your release. Never conclude a server holds no session state simply because you send multiple HTTP requests.

### Must Streamable HTTP Return SSE on Every Call?

**No.** A request may return a JSON response or open an SSE stream depending on request type and transport version; the client must handle whichever response mode is negotiated. Sending `text/event-stream` in `Accept` does not guarantee every response is a long-lived stream.

### Do Legacy SSE and Streamable HTTP Share the Same Path?

Not by default. Legacy SSE servers typically use separate GET and POST message paths; Streamable HTTP uses a unified **MCP endpoint** such as `/mcp`. If a client still targets `/sse` or `/message`, the failure may be a transport mismatch rather than a handler bug.

## 4. Lab Profile and Pre-Migration Success Criteria

| Component | Baseline | Target |
| --- | --- | --- |
| `orders-mcp` server starter | STDIO server starter. | HTTP WebMVC or WebFlux server starter. |
| `orders-mcp` transport property | `spring.ai.mcp.server.stdio=true`. | `spring.ai.mcp.server.protocol=STREAMABLE`. |
| Host client config | `stdio.connections.orders-local`. | `streamable-http.connections.orders-http`. |
| Endpoint | No HTTP MCP endpoint. | Base URL + `/mcp` endpoint. |
| Authorization | Process/system boundary + app policy. | HTTPS, OAuth/resource auth + app policy. |
| Tool catalog | Baseline `tools/list` snapshot. | Identical contract or explicitly versioned change. |
| `ChatClient` callbacks | Tools callable over STDIO. | Tools callable over HTTP with no duplicate callbacks. |
| Resources/prompts | Readable/fetchable. | Still intact per capabilities. |
| Retry/writes | Idempotency protects side effects. | Still protects side effects across timeouts/reconnects. |
| Operations | Start/stop child process. | Independent deploy, health checks, canary, rollback. |

**Overall PASS criteria:** identical inputs + valid principal produce the identical permitted business outcome; HTTP neither leaks data nor escalates privileges; `ChatClient` invokes the right remote tool; and on lost responses, side effects never repeat.

### Tools and Assumptions

- Java/JDK and Spring Boot versions **explicitly supported by your Spring AI release**.
- Maven or Gradle using a single consistent Spring AI BOM.
- An MCP test client / Inspector compatible with your chosen Streamable HTTP version.
- A sandbox `orders-backend` capable of counting real business effects.
- A free test port, e.g., `8081`.
- Narrowly scoped test credentials; never use real tokens or production DBs.
- Logging with correlation IDs that **never captures raw prompts, tokens, or tool results**.
- Ability to run host and server in separate processes/containers.

This article provides configurations and a test plan; **do not assume your current repository already contains a pre-built JAR or implemented tool handlers**.

## 5. Pinning Spring AI Versions and Dependency Graph

Before changing transports, resolve your exact **Spring Boot, Spring AI, and MCP Java SDK** versions. Never mix starters or versions from mismatched releases just to make the code compile.

### Illustrative Maven Structure

```xml
<!-- orders-mcp POM: dependencyManagement section -->
<properties>
  <java.version>21</java.version>
  <spring-ai.version>VALIDATED_SPRING_AI_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-bom</artifactId>
      <version>${spring-ai.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

`VALIDATED_SPRING_AI_VERSION` is a placeholder to replace with a real release verified against your Spring Boot and JDK versions. A real project also needs a Boot parent/plugin; this snippet shows only the BOM block, not a full standalone POM.

### Server Before: STDIO Dependency

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

### Server After: WebMVC Streamable HTTP

```xml
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

Or if your project **genuinely uses the reactive stack**, substitute `spring-ai-starter-mcp-server-webflux`. **Never include both WebMVC and WebFlux carelessly.** Pick the transport starter matching your Spring MVC/WebFlux stack and test startup/auto-configuration.

### Client Before and After

A Spring AI host can use `spring-ai-starter-mcp-client` for STDIO and HTTP connections in documented releases; `spring-ai-starter-mcp-client-webflux` also exists for reactive HTTP transport. **You do not necessarily have to switch client starters merely when moving from STDIO to HTTP**: pick based on sync/async mode and transport implementation in your release.

If adopting the WebFlux client starter, verify dependency compatibility and check whether any STDIO connections remain. In this lab, `knowledge-mcp` may still stay on STDIO—do not rip out STDIO support across the whole host if another server still depends on it.

### Commands to Run in a Real Project

```bash
# With Maven wrapper, run inside the respective module:
./mvnw -DskipTests dependency:tree
./mvnw help:effective-pom
./mvnw verify

# Or with Gradle wrapper:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency mcp --configuration runtimeClasspath
./gradlew check
```

These commands are **instructions for the learner** and were not executed in this guide. On Windows, use `mvnw.cmd`/`gradlew.bat`; in multi-module builds, target the appropriate module.

Check official sources: [Spring AI MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html), [MCP Server Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html), and [MCP Client Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html). Read the documentation version matching your installed release.

## 6. Baseline: STDIO MCP Server Configuration

Your **STDIO server** config might look like:

```yaml
# orders-mcp: application-stdio.yml
spring:
  application:
    name: orders-mcp
  main:
    banner-mode: "off"
    web-application-type: none
  ai:
    mcp:
      server:
        name: orders-mcp
        version: "1.0.0"
        stdio: true
        type: SYNC
        capabilities:
          tool: true
          resource: true
          prompt: true

# Backend URI is an illustrative setting.
orders:
  backend:
    base-url: "http://127.0.0.1:9090"
```

**Two critical STDIO rules:**

1. **stdout belongs exclusively to JSON-RPC MCP messages.** Banners, `System.out.println`, or console loggers writing to stdout break framing. Route diagnostic logs to stderr or another sink.
2. The child MCP Server process **must not inherit all host environment variables and secrets**. Pass only required variables under least-privilege OS permissions.

`spring.main.web-application-type=none` fits a standalone STDIO app without a web server; if your project co-hosts web apps, adjust architecture instead of applying it blindly.

### Host Calling Server Over STDIO

```yaml
# support-host: application-stdio.yml
spring:
  ai:
    mcp:
      client:
        enabled: true
        initialized: true
        type: SYNC
        request-timeout: 20s
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/lab/orders-mcp.jar
                - --spring.profiles.active=stdio
```

`/opt/lab/orders-mcp.jar` is a placeholder. On Windows, adjust the path/command and verify the Java executable. Batch launchers like `npx.cmd` need Windows-appropriate invocation; here we invoke Java directly.

**Note:** client starters may eagerly initialize MCP clients during Spring context startup. Thus server spawning can occur at host boot before any chat request arrives. The connection name `orders-local` is merely a connection alias, not proof of user identity.

## 7. Capturing the Baseline with MCP Inspector or a Test Client

Before changing the server, capture current contracts:

1. `initialize` completes; record negotiated protocol version, capabilities, and server info.
2. `tools/list` exposes `get_order_status` and `cancel_order`; save reviewed JSON Schemas.
3. `tools/call` reading `ORD-1001` returns the expected status.
4. `tools/call` for a cross-tenant order is rejected.
5. Write tool runs only after host confirmation; verify one test key on sandbox.
6. `resources/list`/`resources/read` succeed if the server exposes resources.
7. `prompts/list`/`prompts/get` succeed if prompts exist.
8. Capture `content`, `structuredContent` (if supported), and `isError` structure.
9. Record baseline side-effect counts, logs, and latency.
10. Record JDK, Spring AI, MCP SDK versions, and artifact checksums for comparison.

### Sample Contract to Preserve

```json
{
  "name": "get_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "pattern": "^ORD-[0-9]{1,12}$"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

`inputSchema` defines the tool's input shape, **not proof the caller may read an order**. Validation and authorization still run inside the handler/service.

### Golden Result Test

```json
{
  "content": [
    {
      "type": "text",
      "text": "Order ORD-1001 is currently CONFIRMED."
    }
  ],
  "structuredContent": {
    "orderId": "ORD-1001",
    "deliveryStatus": "CONFIRMED",
    "updatedAt": "2026-11-28T10:00:00Z"
  },
  "isError": false
}
```

`structuredContent` depends on MCP version/SDK support; if your baseline release returns text only, preserve the **published text format** and compatibility plan rather than assuming `structuredContent` exists automatically. Never let a transport migration silently drop or double-encode JSON.

## 8. Decoupling Business Logic from Transport

A crucial preparation step keeps business services **free of stdin or HTTP header details**. The MCP handler/adapter decides how to expose tools; the service executes business logic with a **verified caller context**.

### Illustrative Java Service Contract

```java
package com.example.orders;

public record VerifiedCaller(
        String subject,
        String tenantId,
        java.util.Set<String> permissions) {}

public record OrderStatus(
        String orderId,
        String deliveryStatus,
        java.time.Instant updatedAt) {}

public record CancelOrderRequest(
        String orderId,
        String reason,
        String idempotencyKey) {}

public record CancelOrderOutcome(
        String orderId,
        String outcome,
        String commandReference) {}

public interface OrderApplicationService {
    OrderStatus getStatus(
            VerifiedCaller caller, String orderId);

    CancelOrderOutcome cancel(
            VerifiedCaller caller, CancelOrderRequest request);
}
```

Key points:

- `VerifiedCaller` must come from a trusted principal/auth context or verified internal mechanism—**never** from JSON fields filled by the model.
- `cancel` enforces permissions, order state, workflow confirmation/approval, and **idempotency**.
- Business services return safe DTOs; never leak credentials, full customer entities, or raw exceptions into results.
- STDIO vs. HTTP wiring stays purely in adapters; switching transports should never require changing order-cancellation logic.

### Transport-Independent Service Tests

```text
Given Alice in tenant-a holds orders.read
When getStatus(Alice, ORD-1001)
Then return valid status without customer street address

Given Bob lacks orders.cancel
When cancel(Bob, ORD-1001)
Then ACCESS_DENIED and zero database UPDATEs

Given Alice confirmed cancelling ORD-1001 with key K
When cancel(Alice, ORD-1001, K) runs twice
Then only one business effect occurs; second call returns saved receipt
```

Java service tests verify domain logic, **but do not test HTTP endpoints or transport**. Add separate integration tests next.

## 9. Registering Tool Adapters on the Server

In Spring AI releases that convert `ToolCallback` into MCP tools, one approach registers a `ToolCallbackProvider`.

Conceptual example for a **non-sensitive read tool**:

```java
package com.example.orders.mcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.stereotype.Service;

@Service
public class OrderReadTool {

    private final OrderLookupFacade facade;

    public OrderReadTool(OrderLookupFacade facade) {
        this.facade = facade;
    }

    @Tool(
        name = "get_order_status",
        description = "Look up status of an order within caller access scope")
    public OrderStatusView getOrderStatus(String orderId) {
        // Facade uses the authenticated request identity;
        // never accepts tenantId/isAdmin from the model.
        return facade.getVisibleStatus(orderId);
    }

    public record OrderStatusView(
            String orderId,
            String deliveryStatus) {}
}
```

`OrderLookupFacade` is an **application-implemented component**, not a Spring AI class. Over multi-user HTTP, the facade must resolve **the per-request principal**; a mutable singleton `currentUser` leaks data across users. If you cannot prove principal propagation works across adapter/async boundaries, **do not expose sensitive tools**.

Spring AI bean registration pattern:

```java
package com.example.orders.mcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolRegistration {

    @Bean
    ToolCallbackProvider orderReadTools(OrderReadTool tool) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tool)
                .build();
    }
}
```

**Verify imports and APIs against your pinned release.** Some releases use `@McpTool` annotations or programmatic MCP SDK specifications; never conflate registration models. Crucially, the **exact same tool schema** must appear in `tools/list` after migration.

### Why Not Expose `cancel_order` in Every `ToolCallback` Directly?

Sensitive write tools need real authorization, confirmation, idempotency, and auditing. Never simply write:

```java
// ANTI-PATTERN: dangerous if exposed globally to all callers.
@Tool(description = "Cancel any order")
public void cancelAnyOrder(String orderId) {
    repository.deleteById(orderId);
}
```

A safer design: the host exposes write callbacks only after workflow confirmation; the server **re-verifies** principal, tenant, scope, and uses a stable command ID. Under per-request auth in your SDK, verify exactly how handlers obtain the principal rather than inventing fake annotations just to make code compile.

## 10. Switching `orders-mcp` from STDIO Starter to HTTP Starter

On the HTTP server, choose **one** of two paths:

- **WebMVC:** `spring-ai-starter-mcp-server-webmvc`.
- **WebFlux:** `spring-ai-starter-mcp-server-webflux`.

For a WebMVC lab, remove the STDIO server starter dependency if no longer used by this service, and add the BOM-managed WebMVC server starter. If you need both transports side-by-side during migration, build **two controlled deployment artifacts/profiles** rather than assuming dropping both starters into one JVM isolates lifecycles and configs properly.

### Target Server Config

```yaml
# orders-mcp: application-streamable.yml
server:
  port: 8081

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        name: orders-mcp
        version: "1.0.0"
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
          resource: true
          prompt: true
        streamable-http:
          mcp-endpoint: /mcp

orders:
  backend:
    base-url: "http://127.0.0.1:9090"
```

`protocol: STREAMABLE` and `streamable-http.mcp-endpoint` come from Spring AI Streamable HTTP server docs. Ports, paths, and capabilities here are lab choices, **not mandatory for every project**. If a server only exposes tools, leave resources/prompts disabled; if enabled, wire matching handlers.

**Profile-switch warning:** verify `spring.ai.mcp.server.stdio=true` from old configs **is no longer active** in HTTP deployments. Remove or override `spring.main.web-application-type=none` so the HTTP server actually boots. Never just append `protocol: STREAMABLE` onto an old file while leaving STDIO flags active.

### Verify the Exact URL

Lab target:

```text
Base URL:  http://127.0.0.1:8081
Endpoint:  /mcp
Full URL:  http://127.0.0.1:8081/mcp
```

Plain HTTP localhost is for lab use only; network deployments require **HTTPS + auth + access restrictions**. If sitting behind a reverse proxy with a context path, ensure the client URL matches the effective external route.

## 11. Running the HTTP Server as a Standalone Service

Two-process lab layout:

```text
Terminal A:
  orders-mcp HTTP process — listens on 8081
  dedicated service account, redacted logs

Terminal B:
  support-host — connects to http://127.0.0.1:8081/mcp
  no longer spawns orders-mcp child process
```

Sample launch command once JAR is built:

```bash
java -jar /opt/lab/orders-mcp-http.jar \
  --spring.profiles.active=streamable \
  --server.port=8081
```

In Windows PowerShell/cmd, keep the command on one line or use the shell's line-continuation syntax. Paths are placeholders.

### Startup Checks

- JVM runtime matches Spring Boot / Spring AI release requirements.
- Server binds the intended interface and port.
- `/mcp` is mounted by the MCP transport.
- Health endpoint (if Actuator is enabled) reports accurate readiness.
- `ToolCallback`s/annotations are registered rather than yielding an empty catalog.
- Test backend is reachable with the right permissions.
- Logs scrub raw tokens, arguments, and results.
- Zero unauthenticated production endpoints exposed to the Internet.

### Liveness and Readiness Are Not MCP `initialize`

`/actuator/health/readiness` (when enabled and secured) helps orchestrators track service readiness. However, **HTTP 200 on a health endpoint does not prove MCP `initialize` or `tools/list` succeeds**.

Add a synthetic **MCP protocol smoke test** using an MCP test client after startup. Never use a write tool as a health check.

## 12. Switching MCP Client Config on `support-host`

Once the HTTP server runs and standalone contract tests PASS, switch the host config from STDIO to Streamable HTTP.

### Config Before

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/lab/orders-mcp.jar
```

### Config After

```yaml
# support-host: application-streamable.yml
spring:
  ai:
    mcp:
      client:
        enabled: true
        initialized: true
        type: SYNC
        request-timeout: 20s
        streamable-http:
          connections:
            orders-http:
              url: "http://127.0.0.1:8081"
              endpoint: /mcp
```

`streamable-http.connections.[name].url` and `endpoint` (often `/mcp` by default in documented releases) are Spring AI MCP Client properties—**do not paste `/mcp` into `url` and also set `endpoint: /mcp` without knowing how the SDK joins paths**.

### Three Critical Config Pitfalls to Check

**1. Duplicate connections.** If both `stdio.connections.orders-local` and `streamable-http.connections.orders-http` stay active, the host may register **two copies of `get_order_status`** or unexpectedly spawn a STDIO child process. Remove the old orders STDIO entry while optionally keeping `knowledge-mcp` on STDIO.

**2. Broken URL splitting.** With `url: http://127.0.0.1:8081` and `endpoint: /mcp`, the combined path is `/mcp`. Avoid putting `/mcp` into both `url` and `endpoint`.

**3. Missing HTTP credentials.** Configuring a URL does not grant authorization. If the HTTP Server uses OAuth protection, integrate token acquisition/injection via the appropriate **per-request context or service identity**; verify in tests that tokens actually ride the request with the right audience/resource.

### Standardizing Source Identity

If the model-facing tool was previously aliased `orders_local_get_order_status` and changes to `orders_http_get_order_status`, model prompts or allowlists may break. Consider maintaining **a stable business alias** in the host while mapping it to remote name `get_order_status` and the right server identity. Never rely solely on bare tool names to distinguish multiple MCP Servers.

## 13. Keep `ChatClient` and MCP Client Roles Separate

Flow with `ChatClient`:

```mermaid
sequenceDiagram
    participant U as User
    participant H as Host / ChatClient
    participant M as Model
    participant C as MCP Client
    participant S as orders-mcp HTTP
    participant B as Backend
    U->>H: Ask status of ORD-1001
    H->>M: Prompt + permitted tool catalog
    M-->>H: Proposes get_order_status
    H->>C: ToolCallback dispatch
    C->>S: tools/call over HTTPS
    S->>B: Check permissions + read order
    B-->>S: OrderStatus DTO
    S-->>C: CallToolResult
    C-->>H: Filtered tool result
    H->>M: Tool observation
    M-->>H: Reply
    H-->>U: Status from verified data
```

**MCP Client** handles connections, discovery, and `tools/call`. The **Spring AI `ToolCallback` adapter** bridges the tool framework. **`ChatClient`/model** receives the catalog and proposes calls, while **host/server** own authorization, approval, and real side effects.

### Verification Checks

- Does `tools/list` over HTTP include `get_order_status`?
- Did the host build callbacks from the right MCP Client?
- Were the callbacks attached to the exact `ChatClient` request?
- Does the model-facing tool name collide with any other callback?
- Did the model actually invoke the tool instead of answering from memory?
- Did the tool result map back into observation properly?
- When the tool returns `isError=true`, do host and model report an error rather than claiming success?

**Inspector PASS + `ChatClient` FAIL** usually points to callbacks, scopes, aliases, model tool-calling, or credential differences between Inspector and host. Do not rewrite server handlers blindly just because the model skipped the tool.

## 14. Streamable HTTP: Handshake and JSON-RPC

In Streamable HTTP with `initialize`, client and server negotiate protocol version and capabilities before business exchanges.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP HTTP Server
    C->>S: POST /mcp initialize
    S-->>C: InitializeResult + session ID if issued
    C->>S: POST /mcp notifications/initialized
    S-->>C: HTTP acceptance per transport
    C->>S: POST /mcp tools/list
    S-->>C: JSON-RPC result (JSON or SSE)
    C->>S: POST /mcp tools/call
    S-->>C: CallToolResult (JSON or SSE)
```

### Illustrative Initialize Request

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-host-lab",
      "version": "1.0.0"
    }
  }
}
```

`2025-06-18` is an MCP version used in implementations; **there is no guarantee every new server supports this exact version**—rely on your client SDK and version negotiation. Newer revisions may introduce different lifecycles; this exercise specifically uses **Streamable HTTP** requiring `initialize`, without swapping in another protocol.

### Illustrative HTTP Request

```http
POST /mcp HTTP/1.1
Host: 127.0.0.1:8081
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"test-client","version":"1.0"}}}
```

Subsequent requests may require `Mcp-Session-Id` (if issued by the server) and `MCP-Protocol-Version` per transport/version; **never invent header values**. For real connection testing, prefer MCP Inspector or an MCP SDK client that handles sessions, notifications, and JSON/SSE responses.

### Limits of Manual Testing with `curl`

```bash
# Localhost lab only, to inspect HTTP headers/responses.
curl -isS -X POST "http://127.0.0.1:8081/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl-lab","version":"1.0"}}}'
```

`curl` does not complete the full MCP lifecycle on its own. Never fire a bare `tools/call` POST and blame the server when you skipped `notifications/initialized`, session IDs, protocol headers, or authentication. Against HTTPS auth endpoints, pass test credentials safely—**never put tokens in shell history or URL queries**.

## 15. Sessions: The Biggest Change Most Easily Overlooked

A STDIO client often maps to a dedicated child process; over HTTP, multiple users and even multiple host instances can share **the same server and the same client connection**.

### A Session ID Is Not a User Identity

`Mcp-Session-Id`, when issued by the server, manages protocol lifecycle. It is not an OAuth token and never replaces authorization. A request from Alice and a request from Bob are not isolated merely by sharing one `McpSyncClient` bean.

### Risks of Shared Client Auto-Configuration

In documented Spring AI MCP Client releases, auto-configured MCP clients are typically **application-scoped singletons**. Each connection creates one client/session shared across requests; `initialize` and `tools/list` run once under the connection-time identity, while subsequent users share that catalog and session.

**Consequences to inspect:**

- If tool catalogs are user-filtered, one-time discovery caches the first user's catalog.
- If the server stores per-session state (working directory, subscriptions, contextual caches), Alice and Bob may share state.
- Server-initiated sampling/elicitation/notifications on a shared session may lack attribution to a specific end user.
- If scope/tenant is inferred from session instead of **each authenticated request**, cross-tenant leaks occur.
- If the client uses a service token, the MCP Server sees only workload identity, not the real chat user.

### Two Safe Strategies

**A. Share one client/session** only when the server **holds no sensitive per-session state**, catalogs are user-agnostic, and every tool/resource request enforces authorization against a trusted per-request principal. When using a service identity, backend/policy must ensure user permissions are never exceeded.

**B. Use separate clients/sessions per principal/tenant** when the server maintains user-specific discovery, user-specific session state, or attributed server-initiated interactions. Manage client lifecycles/pooling and session closure explicitly instead of assuming an auto-configured singleton creates per-user sessions.

**Never use `Mcp-Session-Id`, `traceId`, or a connection object as proof a user is authenticated.**

## 16. Securing the HTTP Endpoint: From Local Process to Network Resource

This is the highest-risk change. A STDIO MCP Server has no inbound HTTP endpoint; post-migration, **any client with network reachability to `/mcp` can attempt `tools/call`**.

### Mandatory Security Boundaries

- **TLS/HTTPS** on the transport channel (mTLS when architecture requires).
- **Authentication** (commonly OAuth-based protected resource) before any MCP handler runs.
- **Authorization** by scope, tool, object, and tenant—even after `initialize`.
- **`Origin` validation** / DNS rebinding defense on endpoints reachable locally or via browsers.
- **CORS** restricted strictly to allowed origins; never mistake CORS for authentication.
- Request body limits, JSON depth limits, timeouts, rate limits, and concurrency caps.
- Block unnecessary network exposure; localhost is a lab convenience, not a complete safeguard.
- Never log raw `Authorization` headers, cookies, tokens, query strings, or tool results.
- Enforce SSRF and egress allowlist protections in tools and backends.

**Important:** Spring AI MCP Server starters do not automatically wire your business authentication/authorization onto the endpoint. Configure Spring Security or an approved gateway, and test with **unauthenticated requests** to verify handlers never run.

### Simulated Permission Matrix

| Caller | `get_order_status` | `cancel_order` | `resources/read` |
| --- | --- | --- | --- |
| Alice, `tenant-a`, `orders.read` | `tenant-a` orders only | Denied without `orders.cancel` and approval | Authorized docs only |
| Alice, plus `orders.cancel` & approval | Allowed | Allowed per status/idempotency | Per policy |
| Bob, `tenant-b` | `tenant-b` orders only | Per Bob's permissions | Per policy |
| Anonymous / no token | Rejected per HTTP auth policy | Rejected | Zero internal content leaked |
| Token wrong audience/issuer | Rejected | Rejected | Rejected |

**Never pass `userId`, `tenantId`, or `isAdmin=true` in tool arguments and treat them as authority.** Derive identity from security context and verify per-order ownership.

### Inbound OAuth and Backend Credentials Differ

`support-host` -> `orders-mcp` uses a token issued for the **MCP resource**, not the model provider key. `orders-mcp` -> `orders-backend` uses a separate workload credential or authorization-server-backed delegation/token exchange. **Never pass through a mismatched-audience token** just because a server lacks proper config.

## 17. Preserving Permissions Across Tools, Resources, and Prompts

### Read-Only Tools

Moving `get_order_status` from STDIO to HTTP opens it to broader request sources. The MCP Server must verify caller/tenant **on every invocation**.

### Write Tools

`cancel_order` requires at least:

- Authenticated principal.
- Appropriate scope/role and object ownership.
- Valid user confirmation / action intent from the host.
- Business state preconditions (never cancel an already shipped order).
- Stable idempotency key across retries.
- Receipt / unique constraint or backend deduplication.
- Safe auditing without raw PII or tokens.

### Resources

`kb://shipping/policy/vi` is a document URI. After moving to HTTP, ensure arbitrary clients cannot read internal resources simply because `resources/read` is discoverable.

### Prompts

`prompts/get` returns message templates that may include sensitive data. Returned prompts never become host `system` instructions automatically. Servers must enforce authorization on prompt templates and any data rendered into them.

### Sampling and Elicitation

If a server can send server-to-client requests, shared HTTP sessions complicate user attribution. Enable these capabilities only when client/host enforce permissions, rate limits, and accurate context attribution. Never assume every Inspector or Spring AI release supports every optional capability.

## 18. Preserving `content` and `structuredContent` Contracts

A tool result may carry text content or structured content where supported by the release:

```json
{
  "jsonrpc": "2.0",
  "id": 15,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order ORD-1001 is in transit."
      }
    ],
    "structuredContent": {
      "orderId": "ORD-1001",
      "deliveryStatus": "IN_TRANSIT",
      "updatedAt": "2026-11-28T14:30:00Z"
    },
    "isError": false
  }
}
```

Transport migration must never mutate `structuredContent` into:

```json
{
  "structuredContent": "{\"orderId\":\"ORD-1001\"}"
}
```

when the prior contract specified a **JSON object**. The two shapes differ and will break existing clients.

### Additional Checks

- Vietnamese Unicode and emoji survive HTTP/proxy transit without UTF-8 corruption.
- `updatedAt` preserves `Instant`/offset/timezone semantics.
- Nested objects and arrays retain exact JSON types.
- Raw entities containing PII are never copied into new results.
- `isError=true` is never treated as success merely because HTTP returned 200.
- JSON-RPC `error` remains distinct from business tool errors inside `CallToolResult`.
- Multiple content blocks are not truncated to only the first block.
- Large results and binary MIME payloads obey size caps and policies.

## 19. Diagnosing `initialize`, `tools/list`, and Tool Calls with Inspector

**MCP Inspector** is invaluable before involving a live model. In test environments, pick Streamable HTTP and point to `http://127.0.0.1:8081/mcp` or an authenticated HTTPS URL.

### Inspection Sequence

```text
1. Connect over Streamable HTTP
2. Inspect initialize protocol version and serverInfo
3. Inspect server capabilities
4. tools/list -> verify get_order_status, cancel_order
5. tools/call(get_order_status, ORD-1001) -> verify safe data
6. tools/call with missing/wrong-type orderId -> validation error
7. resources/list, resources/read if capability advertised
8. prompts/list, prompts/get if capability advertised
9. Auth negative tests (no token, bad token, wrong scope)
10. Timeout/disconnect/reconnect (on sandbox)
```

If Inspector cannot connect:

- Check whether the server process is running.
- Check endpoint, port, and HTTPS certificates.
- Verify Streamable HTTP transport is selected rather than legacy SSE.
- Check HTTP 401/403, `Content-Type`/`Accept`, and `Origin`.
- Check `initialize` protocol compatibility and session headers.
- Inspect **redacted** server/gateway logs; never dump raw tokens.
- Hold off modifying `ChatClient` until Inspector completes the handshake.

If Inspector PASSES yet `ChatClient` FAILS, inspect client config, tool callbacks, aliases, model behavior, and credential/session boundaries.

## 20. HTTP and JSON-RPC Errors: Classify Before Retrying

| Observation | Probable Error Layer | Action |
| --- | --- | --- |
| Connection refused / TLS handshake failure | Network/TLS | Check service/CA/route; no MCP result exists. |
| HTTP 404 | Wrong endpoint or expired session per transport semantics | Check URL, session lifecycle, re-initialize if appropriate. |
| HTTP 405 | Unsupported HTTP method, e.g., GET SSE disabled | Check transport/method; do not blame tool handler. |
| HTTP 401 | Missing/invalid token | Refresh/reauthorize per flow; never bypass. |
| HTTP 403 | Insufficient scope / policy denial | Never escalate to a broader credential. |
| HTTP 406 | `Accept` negotiation mismatch | Check `Accept` and transport compatibility. |
| HTTP 415 | Wrong `Content-Type` | Send JSON body with proper headers. |
| HTTP 429/503 | Rate limiting / backpressure | Bounded retries if safe, with backoff/jitter. |
| HTTP 200 + `isError=true` | Tool business failure | Never report success; read business error code. |
| JSON-RPC `error` | Protocol/dispatch/params error | Fix schema, method, or capabilities. |
| SSE stream closes | Transport/connection lifecycle | Outcome may be `UNKNOWN` if tool already started. |
| HTTP 202 for notification | Transport accepted notification | Never treat as a `tools/call` result. |

These HTTP codes are **diagnostic hints**; exact responses depend on gateway, server/transport version, and config. A proper MCP client decodes **JSON-RPC results/errors**, not HTTP status codes alone.

### Never Retrying Write Tools Unconditionally

For read tools, bounded retries with deadlines and backoff are reasonable. For write tools, once a request reaches the server and the response drops, **you do not know whether the side effect committed**. Require an idempotency receipt or status lookup.

## 21. Practicing Idempotency Over Unreliable Networks

Scenario to prove:

```mermaid
sequenceDiagram
    participant H as support-host
    participant C as MCP Client HTTP
    participant S as orders-mcp
    participant D as orders-backend
    H->>H: Confirm cancel intent + generate key K
    H->>C: cancel_order(key=K)
    C->>S: tools/call id=21, key=K
    S->>D: Cancel transaction + receipt K
    D-->>S: COMMIT
    Note over S,C: Response lost after commit
    C--xH: Timeout / UNKNOWN
    H->>C: Retry same payload, same key K
    C->>S: tools/call id=22, key=K
    S->>D: Read receipt K, DO NOT cancel again
    D-->>S: Prior outcome
    S-->>H: Safe result
```

Here `idempotencyKey` is an **application-defined parameter in the tool contract**, not a standard field guaranteed by MCP for every tool.

### Three Invariants

1. **One approved action intent -> one stable key**, never minting a fresh key on HTTP reconnect.
2. **Same key with different payload/actor/tenant -> conflict/deny**, zero extra effects written.
3. **Backend business invariants** must hold even if two different keys both try to cancel the same order.

If the backend calls external payment or email providers outside the DB transaction, add **downstream idempotency, outbox, and reconciliation**—never promise exactly-once from a local receipt alone.

### Tests Must Count Real Side Effects

Two responses both saying "cancelled" are **not enough**. Assert database audit rows, order state transitions, published events, email/refund counts, and command receipts.

## 22. HTTP Deployment and Reverse Proxies: Where Migrations Fail

When running behind a gateway or Ingress:

- Route `/mcp` cleanly to the backend without stripping or doubling context paths.
- Configure TLS termination and forwarded headers reliably.
- Ensure the proxy supports **HTTP response streaming / SSE** if the server can return SSE.
- Disable or tune proxy buffering on streaming routes per approved config.
- Align idle/read/write timeouts with MCP client/server timeouts and long-running calls.
- Never log raw `Authorization` headers, session headers, or SSE payloads.
- Cap maximum request body size and concurrent connections.
- Trust `X-Forwarded-*`/`Forwarded` headers only from trusted proxies, never arbitrary clients.
- Enforce origin/DNS-rebinding policies, CORS, and browser protections.
- Audit gateway retries: **never auto-replay `POST` write tools** without idempotency.

**Dangerous pitfall:** the gateway auto-retries a timed-out `POST /mcp` and the host also retries. Even though `ChatClient` proposed the tool once, the system can execute it multiple times unless the backend deduplicates.

### Sessions Across Multiple Server Replicas

In `STREAMABLE` deployments using stateful MCP sessions:

- Session state held in memory binds to a single instance.
- Load balancers may route subsequent requests to a pod lacking that session.
- Rolling restarts cut SSE streams and force client reconnects.
- Sticky routing or a shared session store may be required per SDK design—**never assume two replicas work automatically**.
- Validate tokens on every request per policy; session IDs never replace principals.
- Test session termination/expiry, HTTP 404 handling, client re-initialization, and cleanup.

If you want true statelessness, evaluate **`STATELESS` as a distinct migration**—never flip modes mid-exercise without re-running contract and lifecycle tests.

## 23. Minimal Container Deployment for the HTTP Server

Illustrative Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY --chown=10001:10001 orders-mcp-http.jar /app/server.jar

USER 10001:10001
EXPOSE 8081

ENTRYPOINT ["java", "-jar", "/app/server.jar", "--spring.profiles.active=streamable"]
```

**Limitations:** image tag is not digest-pinned and runtime hardening is minimal; production requires security scans, SBOMs, read-only root filesystems, temp mounts, seccomp/capability drops, and runtime secret injection. Never bake real API keys into `ARG` or `ENV` in a Dockerfile.

### Abbreviated Deployment Manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mcp
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-mcp
  template:
    metadata:
      labels:
        app: orders-mcp
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: registry.example/orders-mcp:lab-1.0
          ports:
            - name: http
              containerPort: 8081
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 10
      volumes:
        - name: tmp
          emptyDir:
            medium: Memory
```

**This is not a drop-in production manifest for every cluster.** `/actuator/health/readiness` must be enabled per your Actuator/Spring Boot config; image digests, namespaces, Services, Ingress, TLS, auth, network policies, and secrets are omitted. Running two replicas is safe only once **session routing/state** is addressed.

### Secrets and OS Privileges

- Give the HTTP server its own **service account / workload identity**.
- Load backend credentials from a secret manager or read-only mount—never from prompts or tools.
- Never copy the host's model provider API key to the MCP Server.
- Restrict egress from `orders-mcp` strictly to the backend, identity provider/JWKS, and required telemetry.
- Never mount Docker sockets, host filesystems, or unneeded Kubernetes API tokens.

## 24. Checkpoint-by-Checkpoint Migration Execution

### Checkpoint A — Working Baseline

1. Start sandbox `orders-backend` and seed `ORD-1001`, `ORD-1002`, and `ORD-2001`.
2. Build STDIO `orders-mcp` and `support-host` with a compatible Spring AI BOM.
3. Verify host `stdio.connections.orders-local` connects.
4. Capture `tools/list` and test authorized read/write calls.
5. Record golden fixtures, latency, and business effect counts.

**PASS A:** STDIO tool calls succeed with zero logs on protocol stdout and zero secret leaks.

### Checkpoint B — Standalone HTTP Server

6. Add the WebMVC/WebFlux HTTP server starter and `protocol: STREAMABLE`.
7. Remove or override legacy STDIO flags in the HTTP profile.
8. Start the server independently on port `8081`.
9. Enable auth boundaries, `Origin` policies, rate limits, and safe logging per environment.
10. Use Inspector / SDK test client to run `initialize`, inspect catalog, and call read tool.

**PASS B:** service serves real MCP over `/mcp`; unauthorized requests never reach handlers.

### Checkpoint C — Migrating Host Connection

11. Remove `orders-local` from active `stdio.connections`.
12. Add `orders-http` under `streamable-http.connections` with exact base URL and endpoint.
13. Keep `knowledge-mcp` on STDIO if it is not part of this migration.
14. Verify host attaches credentials matching the principal and resource.
15. Inspect callback counts, alias/source mappings, and model tool selection.
16. Test `ChatClient` queries with a fake/controlled model before a live model.

**PASS C:** host maintains a single route to `orders-mcp` and feeds tool results cleanly into model observations.

### Checkpoint D — Failures, Security, and Performance

17. Test wrong types, missing fields, and cross-tenant orders.
18. Test missing, expired, wrong-audience, and insufficient-scope tokens.
19. Simulate gateway/proxy timeouts; never replay write tools without preserving the key.
20. Run two users/tenants through a shared HTTP client/session and verify isolation.
21. Simulate server restarts, reconnects, and session expiry.
22. Compare latency/CPU/memory and confirm logs/traces contain zero PII or credentials.

**PASS D:** zero cross-tenant leaks, duplicate effects, unauthorized invocations, or severe regressions.

### Checkpoint E — Rollout

23. Deploy canary with a slice of test traffic or synthetic read probes.
24. Monitor metrics and contract checks.
25. Shift traffic within approved thresholds while preserving a rollback path.
26. Decommission old STDIO processes, secrets, and entrypoints **only after** zero consumers remain.

**PASS E:** independently operable, monitored for failures, and cleanly reversible.

## 25. JSON Schema and Catalog Compatibility Testing

When changing transports, subtle shifts in serialization or `ToolCallback` registration can alter the published catalog even though business code stayed untouched.

| Field | STDIO Baseline | HTTP Target | PASS? |
| --- | --- | --- | --- |
| `get_order_status.name` | Fixed name | Same name | Required |
| `orderId.type` | `string` | `string` | Required |
| `orderId.required` | `true` | `true` | Required |
| `orderId.pattern` | `^ORD-[0-9]{1,12}$` | Same rule | Required |
| `cancel_order.reason` | Policy-bound string | Unchanged semantics | Required |
| `idempotencyKey` | Bound to action intent | Preserved across retries | Required |
| Output status enum | `CONFIRMED/SHIPPED/...` | Same semantics | Required |
| `updatedAt` | ISO timestamp | Never silently converted to mismatched epoch units | Required |
| `content` | Contract content blocks | No lost text | Per contract |
| `structuredContent` | If supported | Valid JSON object schema | Per contract |
| Resource URI | `kb://shipping/policy/vi` | Unchanged by HTTP path | Per capability |
| Prompt name/args | `explain_delivery_status` | Unchanged | Per capability |

**Never assert raw JSON key ordering** unless required by contract; use structural JSON equality and semantic checks. For signatures, hashes, and idempotency fingerprints, document canonicalization rules explicitly.

## 26. Comprehensive Integration and Failure Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | STDIO baseline `initialize` | PASS before migration. |
| T02 | HTTP server `initialize` | PASS with negotiated protocol. |
| T03 | Wrong HTTP URL/endpoint | Controlled 404/routing error. |
| T04 | Legacy SSE selected instead of Streamable HTTP | Never fakes success; reports transport mismatch. |
| T05 | `tools/list` post-migration | Tool names/schemas match baseline. |
| T06 | Valid `get_order_status` call | Returns authorized order data. |
| T07 | Missing `orderId` | Validation error; zero business calls. |
| T08 | Numeric `orderId` instead of string | Wrong type rejected per schema policy. |
| T09 | Unknown tool | Dispatch error; never runs another tool. |
| T10 | Authorized `resources/read` | Exact URI, MIME, and UTF-8 text. |
| T11 | Unauthorized resource URL/URI | Denied; leaks zero content. |
| T12 | `prompts/get` with all args | Valid prompt messages returned. |
| T13 | Prompt missing required arg | Controlled error. |
| T14 | Nested `structuredContent` | Zero double-encoding. |
| T15 | Unicode `Đà Nẵng 📦` | Diacritics and emoji preserved intact. |
| T16 | Timestamp with `+07:00` | Preserves instant/offset per contract. |
| T17 | HTTP request missing token | Never reaches handler. |
| T18 | Expired / wrong-issuer / wrong-audience token | Rejected; session never bypasses auth. |
| T19 | Read-only scope calls `cancel_order` | Denied; zero side effects. |
| T20 | Cross-tenant order | Zero information leaked. |
| T21 | Two users share one MCP Client | Zero mixing of principals, catalogs, or private state. |
| T22 | Expired session / invalid ID | Re-initializes/recovers per protocol. |
| T23 | Client reconnects after server restart | Zero stale results; clean lifecycle. |
| T24 | Proxy buffers or closes SSE response | Clear client timeout/error; no fake success. |
| T25 | JSON-RPC error | Never confused with `CallToolResult.isError`. |
| T26 | HTTP 200 + `isError=true` | Host never claims tool succeeded. |
| T27 | Wrong HTTP `Content-Type` | Controlled error; handler never runs. |
| T28 | Mismatched `Accept` negotiation | Controlled error; no silent data loss. |
| T29 | Unapproved `Origin` | Rejected per policy without leaking endpoint. |
| T30 | Rate limit / 429 | Bounded backoff; never bypasses policy. |
| T31 | Timeout after order cancellation commit | Retry with same key produces one effect. |
| T32 | Two concurrent requests with same key | Unique receipt blocks duplicate effect. |
| T33 | Same key with different payload | Conflict; zero new effects. |
| T34 | Gateway auto-retries POST | Deduplication/idempotency still protects. |
| T35 | No legacy STDIO orders connection active | Zero spawned child processes or duplicate callbacks. |
| T36 | `knowledge-mcp` STDIO remains active | Zero resource/prompt regressions. |
| T37 | Fake model invokes tool | Exact callback routing and tool observation. |
| T38 | Model skips tool call | Diagnose model/callback rather than hacking server. |
| T39 | Logs/traces tested with fake secret | Zero raw tokens, PII, or tool results leaked. |
| T40 | Rollback HTTP -> STDIO | Zero duplicate writes; revoked secrets stay revoked. |

### Scoring Test Results

**PASS requires hard evidence**: parsed tool results, DB update counts, raw HTTP status (without tokens), client trace IDs, sanitized server logs, and explicit assertions. "The LLM answer sounded right" never proves transport or auth correctness.

### Sample Given/When/Then

```text
Given orders-mcp Streamable HTTP is running with auth
And support-host uses streamable-http.connections.orders-http
And Alice has orders.read on tenant-a ORD-1001

When ChatClient receives an order status question
And fake model proposes get_order_status(ORD-1001)
Then MCP Client sends tools/call over HTTP to orders-mcp
And server authenticates and checks Alice's tenant
And returned result conforms to JSON schema
And host passes safe tool observation to model
And zero new orders-mcp STDIO child processes spawn

When Bob from tenant-b queries Alice's ORD-1001
Then server denies without revealing order status

When Alice confirms cancel_order and response drops after commit
Then host retries with the identical idempotency key
And backend records exactly one cancellation
```

## 27. Performance Before and After Migration

Streamable HTTP changes the execution path; latency is no longer just a local pipe and JVM call. You add TLS, network hops, gateways, authentication, session management, and serialization/framing. In exchange, the server operates independently, shares resources, and scales under control.

### Metrics to Compare

| Metric | STDIO Baseline | HTTP Target |
| --- | --- | --- |
| Startup / initialize latency | Process spawn + handshake. | Network/TLS + handshake. |
| `tools/list` latency | Local pipe + server. | HTTP/network + server. |
| `tools/call` p50/p95/p99 | Local IPC overhead. | Network/proxy/connection overhead. |
| Error rates | Broken pipes / process crashes. | HTTP errors / SSE / session failures. |
| CPU / memory | Host + child on same host. | Host and service deployed separately. |
| Tool catalog refresh | Tied to client lifecycle. | Tied to client/session/cache. |
| Concurrency | Process/pipe bounds. | Server worker pools and HTTP connections. |
| Token usage / model cost | Tool catalog / model choices. | Confirm no duplicate tools inflated prompts. |
| Retry / duplicate effects | Local process failures. | Gateway/client retries and reconnects. |
| Log privacy | stdout/stderr. | HTTP headers, gateway, log collectors. |

**Never assume HTTP is faster than STDIO by default.** Compare identical workloads, sample sizes, callers, backends, JDKs, model stubs, and datasets. For end-to-end `ChatClient` runs, isolate model latency from MCP latency.

### Disciplined Timeout Tuning

If client timeout is 20s, server is 30s, and gateway is 15s, the gateway will cut off both. Establish a consistent **overall deadline budget**, connect/read timeouts, retry policies, and streaming idle timeouts. Never crank timeouts to infinity to hide failures.

## 28. Operations and Observability Post-Migration

Define safe structured log events:

```json
{
  "event": "mcp.tool.call.completed",
  "service": "orders-mcp",
  "sourceId": "orders-http",
  "transport": "streamable_http",
  "tool": "get_order_status",
  "outcome": "SUCCESS",
  "durationMs": 57,
  "traceRef": "trace-test-101"
}
```

**Never log raw `arguments`, `content`, `structuredContent`, JWTs, `Authorization` headers, or session IDs.** Source names may change during migration, so update dashboard label mappings or preserve a stable alias.

Suggested metrics:

- `initialize` success/failure counts and negotiated versions.
- `tools/list` latency, errors, and refresh counts.
- `tools/call` counts by source, tool, and outcome.
- HTTP status classes: 401/403/404/429/5xx.
- Session creations, expirations, and reconnects.
- Active HTTP connections, SSE streams, and queue depth.
- Tool execution p95/p99 and backend latency.
- Idempotency replays, conflicts, and unknown outcomes.
- Duplicate business effects detected.
- Logging queue drops and zero PII/secret leak checks.

Never use `orderId`, email, access token, or `traceId` as metric labels; high cardinality and sensitive data will spiral out of control.

## 29. Phased Cutover with a Reliable Rollback

Two migration approaches:

### Option A — Synchronous Cutover in a Defined Window

1. Validate the HTTP server with auth and contract tests.
2. Disable the host's orders STDIO connection.
3. Enable the new HTTP connection config.
4. Run 4–5 read and authorization smoke tests.
5. Reopen traffic per plan.
6. If issues arise, roll back host config with a compatible server version and credentials.

Pros: low risk of duplicate tool names. Cons: may require a clear maintenance window.

### Option B — Canary Across Two Deployments

1. Keep STDIO **for the legacy cohort** and HTTP **for the canary cohort**, never exposing both copies simultaneously to one model request.
2. Route at the host by config/cohort so each request hits **exactly one backend transport**.
3. Share the same business service/DB constraints without letting both cohorts run un-idempotent writes accidentally.
4. Watch handshakes, auth, latency, errors, and duplicate effects.
5. Ramp HTTP traffic once gates PASS.
6. Remove the STDIO dependency/entrypoint when zero consumers remain.

**Never run both transports calling `cancel_order` in parallel** as a comparison shadow test without a safe shadow-write architecture; shadow traffic should stay **read-only** or inside sandbox environments.

### Rollback Checklist

- Are older JARs/versions compatible with current database schemas?
- Do newer credentials work with the older build, or can you refresh safely?
- Were OAuth scopes/audiences kept strict instead of relaxed just to make things run?
- Are zero revoked API keys restored during rollback?
- Are HTTP sessions and in-flight writes drained/reconciled before shifting traffic?
- Can the older build still query current action intents and idempotency receipts?
- Do tool catalog aliases and prompts keep `ChatClient` intact?
- Do logs, metrics, and alerts continue functioning after rollback?

**Rollback does not undo already committed business effects.** Reconcile any write in `UNKNOWN` state before issuing fresh actions.

## 30. Capstone Acceptance Checklist

| Criterion | Acceptance Evidence |
| --- | --- |
| **Pinned release** | Resolved Spring AI BOM, Boot, and MCP SDK dependency graph recorded. |
| **STDIO baseline** | Inspector / test client passes pre-migration contracts. |
| **HTTP server** | Proper WebMVC/WebFlux starter, `protocol: STREAMABLE`, `/mcp` active. |
| **Host client config** | `streamable-http.connections` uses exact URL/endpoint; no duplicate orders STDIO. |
| **Handshake** | `initialize` and capabilities negotiated cleanly. |
| **Tool catalog** | `get_order_status`/`cancel_order` preserve schemas and semantics. |
| **Resources/prompts** | Reads and prompt gets succeed where capabilities are supported. |
| **`ChatClient`** | Fake/real model routes through exact callbacks and sources. |
| **Auth** | Missing, wrong-issuer, wrong-audience, and insufficient-scope tokens rejected before handler. |
| **Tenant** | Alice/Bob isolated; shared client/session causes zero leakage. |
| **Write tools** | Confirmation/idempotency ensures single effect across timeouts/retries. |
| **Transport** | HTTP `Content-Type`/`Accept`, JSON/SSE, and reconnect/session flows work. |
| **Privacy** | Zero raw tokens, prompts, or tool results in logs/HTTP errors. |
| **Performance** | p95 and timeouts within approved budgets. |
| **Rollback** | Tested on sandbox without reviving revoked secrets. |

### Submission Guidelines

Submit an evidence package containing:

- Before/after architecture and trust boundaries.
- Dependency versions and **redacted** config snippets.
- Sanitized `tools/list`/`tools/call` JSON fixtures or Inspector outputs.
- Test matrix with PASS/FAIL, environment, transport/version, and trace references.
- Backend test business effect/receipt counts.
- Latency and error-rate comparison table.
- Cutover, canary, and rollback runbook.
- List of known limitations or untested areas if unsupported by the environment.

Never submit bearer tokens, private keys, tokenized URLs, real customer data, or config secrets.

## 31. Stretch Challenges

Once the basic HTTP path works and is secured, try these extensions in your sandbox:

1. Run **two MCP Server replicas** and verify whether sticky sessions or external session state are needed per your SDK.
2. Separate principal/tenant sessions when the server holds per-user catalogs or working state; compare against a shared client only when the backend is user-stateless.
3. Configure OAuth protected resource metadata and token audience validation; test 401/403 and missing-token rejections.
4. Add a resource with a URI template; test path traversal, Unicode, MIME types, and ACLs.
5. Test a client GET SSE listener stream where supported by capability/transport, then disconnect and reconnect.
6. Inject a fault **after database commit but before the HTTP response** and prove idempotency holds.
7. Measure p95/p99 with proxy buffering toggled on/off in test, using synthetic loads.
8. Verify `ChatClient` merges tools from STDIO `knowledge-mcp` and HTTP `orders-mcp` without name collisions or context loss.
9. Compare `structuredContent` against text fallback for legacy clients without introducing data leaks.
10. Simulate secret rotation/expiry, server restarts, and rolling upgrades with zero unauthorized requests.

### What Not to Do in Stretch Exercises

- Never expose an unauthenticated HTTP MCP endpoint to the Internet for a demo.
- Never disable TLS validation, issuer checks, or audience checks just to pass.
- Never run chaos tests against production orders, refunds, or notifications.
- Never attach `isAuthorized=true` to a model-facing write tool.
- Never assume Spring AI starters protect SSRF, `Origin`, and CORS out of the box.
- Never confuse `STREAMABLE` with `STATELESS`, `MODERN`, or legacy SSE just because names look similar.

## 32. Technical References and Version Verification

Always consult **release-matched documentation** rather than just the default "latest" page:

- [Spring AI MCP integration overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): starters, capabilities, and transport choices.
- [Spring AI MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): server types, STDIO, WebMVC/WebFlux, and protocol properties.
- [Spring AI Streamable HTTP Server](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html): `protocol=STREAMABLE`, `streamable-http.mcp-endpoint`, capabilities, and HTTP server setup.
- [Spring AI MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): `stdio.connections`, `streamable-http.connections`, client lifecycle, and session boundaries.
- [MCP specification](https://modelcontextprotocol.io/specification): JSON-RPC protocol, lifecycle, authorization, and revisions.
- [MCP Java SDK releases](https://github.com/modelcontextprotocol/java-sdk/releases): transport/API/schema changes in specific SDK releases.
- [Spring AI releases](https://github.com/spring-projects/spring-ai/releases): release notes and migration guides before bumping BOMs.

For real submissions, replace generic links with the **specific release/tag/version** used to build, and record the expected negotiated protocol version. This separates transport migration bugs from simultaneous SDK/Boot upgrade issues.

## 33. Summary

**Migrating from MCP STDIO to Streamable HTTP is a shift in operational and security boundaries, not just swapping two YAML properties.** Keep a consistent tools/resources/prompts contract, decouple service logic from transport, pick the matching Spring AI HTTP server starter with `protocol: STREAMABLE`, and configure client `streamable-http.connections` pointing to the exact URL and endpoint.

Verify `initialize`/`tools/list`/`tools/call` independently of `ChatClient` first; then validate callback mappings and model replies. Never skip these invariants: **the HTTP endpoint must enforce real authentication and authorization**, **sessions are not user identities**, **singleton clients can share sessions across requests**, and **write tools must remain safe across lost responses and retries**.

Finally, measure performance, test gateway/proxy/SSE behavior, execute a monitored canary, and maintain a clean rollback path. A capstone succeeds when protocol, permissions, data, and business side effects are all proven intact post-migration—**never merely when the endpoint returns HTTP 200**.
