# Configuring the client starter and named connections

## 1. Problem statement and objectives

In a **Spring AI MCP** (Model Context Protocol) application, a Spring Boot assistant may need to communicate with multiple MCP Servers: an orders server for lookup tools, a documentation server for knowledge resources, and a local server for development tasks. Spring AI provides the **MCP Client starter** so the application can declare these connections via configuration instead of having to write all the transport initialization, protocol handling, and client lifecycle code manually.

A common design looks like this:

| Host-assigned connection name | Where the server runs | Transport | Illustrated capability |
|---|---|---|---|
| `orders-local` | JAR launched by the host | STDIO | `get_order_status` |
| `knowledge-http` | Internal service | Streamable HTTP | `search_policies` and resources |
| `legacy-catalog` | Legacy service | Legacy HTTP+SSE if still supported | Product lookup tool |

Each name like `orders-local` is a **configuration key chosen by the client application**, not an MCP tool name, user identity, authentication credential, or necessarily the name the MCP Server declares for itself.

This lesson belongs to the chapter **Building an MCP Client and Managing Its Lifecycle**, under the topic **Configuring the client starter and named connections**. After completing this lesson, you will be able to:

1. Choose the right MCP Client starter and a compatible set of Java/Spring Boot/Spring AI versions.
2. Declare one or more STDIO and Streamable HTTP connections, and recognize legacy SSE configurations.
3. Understand the process of client creation, initialization, capability discovery, tool invocation, and connection closing.
4. Integrate MCP tool callbacks into `ChatClient` without confusing tools with resources/prompts.
5. Manage permissions, environment configuration, connection errors, and duplicate tool names.
6. Test two practical named connections and identify evidence of a working connection.

```mermaid
flowchart LR
    U[User] --> H[Spring Boot MCP Host<br/>ChatClient]
    H <--> L[LLM]
    H --> C[Spring AI MCP Client starter]
    C -->|orders-local / STDIO| S1[Orders MCP Server]
    C -->|knowledge-http / HTTP| S2[Knowledge MCP Server]
    S1 --> O[OrderService]
    S2 --> K[KnowledgeService]
```

**Principle:** each MCP Server is a capability source with its own trust boundary. The fact that the application can connect to a server does not mean all of its tools or data are appropriate to expose to the LLM in every conversation.

## 2. How do starter, named connection, and MCP Server differ?

### 2.1. Responsibilities of the MCP Client starter

In Spring AI branches that include MCP Client auto-configuration, the starter helps:

- Read properties under `spring.ai.mcp.client` from the Spring Environment.
- Create transports per configuration: a child process over STDIO or HTTP to a remote server.
- Initialize synchronous/asynchronous MCP Clients according to the supported SDK and configuration.
- Perform the `initialize` exchange, negotiate the protocol version and capabilities, and send the initialized notification.
- Provide client objects to discover tools, resources, and prompts and invoke the corresponding MCP methods.
- Where supported, provide a `ToolCallbackProvider` to integrate tools into `ChatClient`.

The starter **does not generate business data on its own**, does not grant permission to read sensitive data, and does not guarantee that every server supports all capabilities. Nor does it turn a resource or prompt into a tool just because they come from the same MCP Server.

### 2.2. Distinguishing identifiers

| Concept | Example | Who decides? |
|---|---|---|
| Host application name | `support-assistant` | Application development team |
| Connection name | `orders-local` | Host application, in YAML/properties |
| MCP Server name | `orders-mcp` | Announced by the server during initialize |
| MCP tool name | `get_order_status` | Announced by the server via `tools/list` |
| Resource URI | `orders://A123/status` | Announced or defined per resource by the server |
| Prompt name | `summarize_order` | Announced by the server via `prompts/list` |
| Session ID if any | `Mcp-Session-Id` header over HTTP | Managed by the MCP Server |

If you rename the connection from `orders-local` to `orders-dev`, the tool name `get_order_status` does not automatically change. Conversely, renaming a tool on the server side can break the client even if the connection name remains unchanged.

### 2.3. Connection names aid operations, not security

Connection names should be meaningful for reading logs and configuration, such as `catalog-staging` or `knowledge-prod`. However, a name containing "prod" does not verify that the actual URL is production, and a name containing "trusted" does not prove the server is authenticated. Verify endpoints, certificates, permissions, and server identity using appropriate mechanisms.

## 3. Preparing the Spring AI MCP Client dependency

### 3.1. Choosing versions with a clear rationale

A fixed configuration example used for learning purposes is **Java 17, Spring Boot 3.4.5, and Spring AI 1.0.0**. This set illustrates dependency management on the Spring AI 1.0 branch, **not a recommendation for the latest version or production patches in 2026**.

In real projects:

1. Choose a stable Spring AI release that includes the MCP Client and transport you need.
2. Check the support matrix to pick the right Spring Boot and JDK branches.
3. Use a single Spring AI BOM across modules, avoiding mixing starters/SDKs from different branches.
4. Verify the artifact names and properties for **that exact version** in the official documentation.
5. Test both the build and actual connections; a combination whose dependencies resolve is not guaranteed to be runtime-compatible.

References: [Spring AI Reference](https://docs.spring.io/spring-ai/reference/), [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases), [Spring Boot System Requirements](https://docs.spring.io/spring-boot/system-requirements.html), and [MCP Specification](https://modelcontextprotocol.io/specification/).

### 3.2. Maven template

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.5</version>
    <relativePath/>
  </parent>

  <groupId>dev.example</groupId>
  <artifactId>support-assistant</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-bom</artifactId>
        <version>1.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>

    <!-- Add only if the host will call an LLM via OpenAI. -->
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
```

**Explanation:** `spring-ai-starter-mcp-client` sets up the client side, not the server. `spring-ai-bom` locks Spring AI module versions. The model starter is a separate component; if you only use the MCP Client to read resources or call tools without an LLM, the model starter may not be needed. When using real OpenAI, you must configure the API key and model through a separate secure mechanism.

Check inside the **practice project** directory:

```bash
java -version
mvn -version
mvn dependency:tree
mvn -DskipTests package
```

`mvn -version` shows the JDK Maven is using; it may differ from the IDE's or runtime container's JDK. These commands are instructions for the learner and should not be assumed to have been run while writing this article.

## 4. Configuring named STDIO connections

### 4.1. How STDIO works

With `stdio`, the host typically **launches a child process** using `command` and `args` and exchanges JSON-RPC over stdin/stdout. A server over STDIO does not need to open an HTTP MCP port. When the host starts the server, stdout must be kept **clean of non-protocol messages**; logs and the Spring Boot banner printed to stdout can cause JSON parsing errors on the client.

Example of a Spring Boot server built into `orders-mcp-server.jar`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/mcp/orders-mcp-server.jar
```

| Component | Role |
|---|---|
| `client.type: SYNC` | Selects the synchronous MCP Client model as supported by the starter branch |
| `stdio.connections` | Map containing child-process connections |
| `orders-local` | Connection name chosen by the host, not the tool name |
| `command: java` | Program to execute in the host environment |
| `args` | Ordered list of arguments, not a single shell string |

The path `/opt/mcp/orders-mcp-server.jar` is only an example for Linux/containers. On Windows, use the appropriate JAR path style and `java.exe` if needed; when the host cannot find `java` on `PATH`, pass the absolute path to the executable.

### 4.2. Multiple STDIO servers

A host can declare multiple connections in the same map:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/mcp/orders-mcp-server.jar
            developer-tools:
              command: java
              args:
                - -jar
                - /opt/mcp/dev-mcp-server.jar
```

Two entries create two logical connections and may launch **two separate processes**. Do not reuse the same key `orders-local` in the map. Do not assume a process lives forever: it can exit due to a JDK error, be stopped by the host, or close when stdin ends.

### 4.3. Risks to handle with STDIO

- Only launch verified JARs/binaries; never turn `command` into input provided by the LLM or users.
- Check the executable, working directory, JAR read permissions, and JDK in the host environment.
- Route server logs to stderr or a separate logging system; avoid `System.out.println` in the server.
- Do not pass tokens or secrets in `args`, as they can appear in process listings.
- If the server requires credentials, use a secret store or controlled environment variables according to the host and starter mechanisms.
- When stopping the application, release the client/transport and processes managed by the host.

## 5. Configuring named Streamable HTTP connections

### 5.1. Differences from STDIO

**Streamable HTTP** is suitable when the server runs as an independent service on the network. The client sends JSON-RPC via HTTP POST; the server can respond with JSON or SSE. GET SSE is an optional capability for receiving server-initiated messages or resuming streams when supported by the server. It differs from the legacy HTTP+SSE transport, which uses a different endpoint model.

An example with the named connection `knowledge-http`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            knowledge-http:
              url: http://localhost:8081
```

This configuration illustrates the `streamable-http.connections` property group on Spring AI branches that support it. `url` is the address the client uses according to starter/SDK rules. Some versions have an additional property for the endpoint path such as `/mcp`. **You must verify the effective path** on both sides; do not assume `http://localhost:8081` or `http://localhost:8081/mcp` applies to every version.

### 5.2. Multiple HTTP connections

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            knowledge-http:
              url: https://knowledge.internal.example
            catalog-http:
              url: https://catalog.internal.example
```

The `*.internal.example` addresses are only for configuration illustration. Each connection needs its own DNS/TLS/authorization policy and permission boundaries. Do not copy an administrative access token across all servers just because they sit together under `streamable-http.connections`.

### 5.3. Legacy HTTP+SSE servers

If an MCP Server only supports legacy HTTP+SSE and your Spring AI Client version still provides the corresponding transport, the configuration pattern may use the `sse.connections` group:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        sse:
          connections:
            legacy-catalog:
              url: http://localhost:8090
```

Do not mechanically replace `sse` with `streamable-http`. The two transports have different HTTP endpoint models. Confirm which type the server supports and which properties your starter documentation provides; if a compatible configuration is not possible, upgrade/migrate one end of the communication.

## 6. Combining named connections and organizing configuration

### 6.1. Example of a host with both STDIO and HTTP

```yaml
spring:
  application:
    name: support-assistant
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/mcp/orders-mcp-server.jar
        streamable-http:
          connections:
            knowledge-http:
              url: http://localhost:8081
```

Depending on the Spring AI version, auto-configuration may support multiple transports simultaneously in one application or require different configuration conditions. You need to verify the actual list of client beans and transports created. Do not infer that every YAML entry connected successfully simply because the file parses.

### 6.2. Connection names do not automatically resolve tool name collisions

Suppose two MCP Servers both expose a `search` tool. They belong to different connections, but if the host combines them into a single set of tool callbacks for `ChatClient`, name collisions, error messages, or wrong tool selection can occur.

**Do not assume** the framework automatically adds a prefix like `orders-local.search` or selects the right server automatically. Before granting tools to the LLM, inspect the actual callback set, use distinguishable business names such as `search_orders` and `search_policies`, or apply aliasing/namespacing mechanisms supported by your framework version.

### 6.3. Separating environments and secret configuration

| Environment | Recommended connections | What to verify |
|---|---|---|
| Development | STDIO JAR and HTTP localhost | JDK, paths, ports, sample data |
| CI/test | Fixed test servers | Do not call production, clean up processes after tests |
| Staging | HTTP TLS to staging | Test tokens, certs, timeouts, and permissions |
| Production | Controlled HTTPS/STDIO | IAM, network policy, tool limits, audit |

You can use Spring profiles, environment variables, and your organization's secret management system. Do not commit API keys into `application.yml`. Specific HTTP headers/timeout/retry properties vary by SDK; only use documented extension points and properties for your locked version.

## 7. MCP Client lifecycle and execution choices

### 7.1. Key stages

```mermaid
sequenceDiagram
    autonumber
    participant H as Spring Boot Host
    participant C as MCP Client
    participant S as MCP Server
    H->>C: Create from named connection configuration
    C->>S: Open transport / launch process
    C->>S: initialize
    S-->>C: protocol version and capabilities
    C->>S: notifications/initialized
    C->>S: tools/list or resources/list / prompts/list
    S-->>C: Declared capabilities
    H->>C: Call tool or read data
    C->>S: tools/call or resources/read
    S-->>C: Result or error
    H->>C: Stop application
    C->>S: Close transport / process
```

The diagram represents a **conceptual flow**, not a guarantee that the starter always initializes every capability right at startup. Some discovery APIs may run on demand. Successful initialization does not guarantee the server exposes the desired tool: check the actual `tools/list` response.

### 7.2. SYNC and ASYNC

| Configuration | Best suited for | What to watch out for |
|---|---|---|
| `SYNC` | Applications starting with blocking calls, simple to debug | Clear timeouts, avoid holding threads indefinitely |
| `ASYNC` | Reactive applications or asynchronous orchestration supported by the SDK | Cancellation, backpressure, lifecycle, and concurrency control |

`SYNC`/`ASYNC` refers to the **client API usage model**, not whether the server returns JSON or SSE. A Streamable HTTP connection can still use SSE in the protocol when the client uses the synchronous model. When switching between the two models, check bean types and how the corresponding APIs are called.

### 7.3. Fail-fast and degraded mode

A host with a required orders server and an optional knowledge server should clearly define:

- **Required server:** if initialization fails, the application can choose fail-fast or mark health as not ready.
- **Optional server:** the application can report that the knowledge portion is temporarily unavailable while keeping other features working, if the architecture/starter allows it.
- **High-privilege server:** when auth or policy fails, deny access instead of falling back to another connection with broader permissions.

Do not claim that "one broken connection will not affect startup" for all versions; auto-configuration, bean conditions, and initialization policies can differ. You must test against the exact SDK version your project uses.

### 7.4. Reconnect, session, and shutdown

With HTTP, the server may issue an `Mcp-Session-Id` or not, depending on the transport/SDK; reconnecting may require re-initializing. SSE resumption only works if the server has event IDs, an event store, and supporting APIs. With STDIO, when the server process terminates, the client must recognize that state; restarting the process does not automatically recover an in-flight tool call with an unknown outcome.

When the Spring context closes, let lifecycle management release transports and processes. If you create an MCP Client manually outside the starter, the application itself is responsible for closing it. For write tools, a timeout does not prove the server did not execute the action: reconcile transaction state or idempotency before retrying.

## 8. Integrating ChatClient with MCP tool callbacks

### 8.1. Configuring the ChatClient bean

If the host already has a model starter, Spring AI can provide `ChatClient.Builder`. MCP Client auto-configuration can provide a `ToolCallbackProvider` to expose MCP tools; a simple pattern is:

```java
package dev.example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {
        return builder
                .defaultSystem("""
                    You are a customer support assistant.
                    Only use order status from real tool results.
                    If the tool fails or lacks permission, clearly state that it could not be verified.
                    """)
                .defaultToolCallbacks(mcpToolCallbackProvider)
                .build();
    }
}
```

This pattern assumes the context contains **exactly one matching provider**. If there are multiple providers, you must explicitly select the bean or list of callbacks using your version's API; do not let dependency injection pick one implicitly or fail ambiguously. Some auto-configuration branches provide or auto-register tool callbacks differently, so inspect the actual beans and version documentation.

### 8.2. Asking a question that uses a tool

```java
// supportChatClient is injected from the Spring context.
String answer = supportChatClient.prompt()
        .user("What is the current status of order A123?")
        .call()
        .content();
```

**What to verify:** the LLM actually proposes calling `get_order_status`, the tool call is routed to the right MCP Server, and the final answer is based on the result. Merely seeing an answer that looks plausible does not prove the tool ran.

Having tool callbacks wired into `ChatClient` does not mean every resource or prompt is automatically loaded either. Resources must be read by the host via `resources/read` with selected content placed into the prompt; MCP prompts are retrieved via `prompts/get` and mapped to messages according to application policy.

### 8.3. Write tools require dedicated policies

Do not expose tools like `refund_order` or `delete_document` to every conversation just because the connection declares them. The application should filter tools by user/business context and require appropriate approval, while the backend must enforce authorization/tenant checks and prevent duplicate execution. The language model only proposes calls; it has no authority to bypass those checks.

## 9. Security with multiple MCP Servers

### 9.1. Trust boundary of each connection

- **STDIO:** launch only trusted binaries, restrict OS, filesystem, and environment permissions; do not print arbitrary logs to stdout.
- **HTTP:** use HTTPS over networks, validate endpoints/hosts, certificates, authentication, and authorization.
- **Tokens:** each server should have an appropriately scoped token; avoid sharing administrative tokens across different connections.
- **User/tenant:** connecting to a server does not prove the end user has permission on the data; backend services must check permissions on every tool/resource.
- **Config:** do not build commands/URLs from content proposed by the LLM; mitigate SSRF and unintended command execution.
- **External content:** tool/resource outputs may contain prompt injection; do not promote data to system instructions or allow it to trigger dangerous tools.

### 9.2. Time and resource limits

When a server is slow, the host needs to control connection timeouts, tool call timeouts, and overall processing budgets. With multiple STDIO servers, the number of processes must be bounded. With HTTP SSE, inspect proxy timeouts, reconnection behavior, and open stream counts. Specific configurations must rely on extension points supported by your Spring AI/MCP SDK version; do not invent undocumented properties.

## 10. Observability and per-connection error handling

### 10.1. Monitoring each connection individually

You should have logs/metrics for: connection name, transport, initialize status, server name and protocol version, discovered tool catalog, invocation count, latency, HTTP/STDIO error count, reconnects, and shutdown result.

Do not write bearer tokens, sensitive tool payloads, or full resources into default logs. Specific metric names depend on the application's observability setup; do not assume Spring AI emits all of them out of the box.

### 10.2. Troubleshooting table

| Symptom | Possible failure layer | Where to check |
|---|---|---|
| `java` not found | STDIO process | Host `PATH` and executable path |
| `Unable to access jarfile` | STDIO command/args | JAR path and read permissions |
| JSON-RPC parse error | STDIO transport | Banner/logs printed to server stdout |
| HTTP 404 | HTTP endpoint | MCP path and actual transport |
| HTTP 401/403 | HTTP security | Token, user scope, and ACL |
| GET SSE returns 405 | Streamable HTTP | GET is optional; verify POST still works |
| No tools visible | MCP discovery | `initialize`, `tools/list`, and server capabilities |
| Duplicate tool names | Tool aggregation | Filter callbacks or use distinct names/aliases |
| App fails to start when one server is down | Auto-configuration/lifecycle | Check fail-fast policy and bean initialization |
| Model does not call tool | ChatClient integration | Provider bean, tool definitions, and actual traces |
| Tool returns wrong result | Business/contract | Check schema, service logic, and authorization |
| Timeout after write tool | Transport + business state | Query state, use idempotency; do not retry blindly |

### 10.3. Investigation order

1. Check JDK/Spring Boot/Spring AI versions and the dependency tree.
2. Verify that named connections are properly bound by Spring properties.
3. For STDIO, verify command/args and clean stdout. For HTTP, check DNS/TLS/URL/authorization.
4. Test initialize and `tools/list` on each server individually.
5. Test `tools/call` using the MCP Client independently of the LLM.
6. Check provider injection and duplicate callback names before wiring `ChatClient`.
7. Run failure, disconnect, and shutdown scenarios; confirm handling policies.

## 11. Hands-on exercise: two named connections in one host

### 11.1. Requirements

Create a `support-assistant` application with two connections:

1. `orders-local`: uses STDIO to an MCP Server providing the read-only tool `get_order_status(orderId)`.
2. `knowledge-http`: uses Streamable HTTP to an MCP Server providing `search_policies(query)` or resource documents depending on the server you prepare.

Each server can be a separate practice program with sample data; production services are not required. If you are only testing MCP, configuring a model provider is optional.

### 11.2. Implementation steps

1. Choose a compatible version set and create a project with `spring-ai-starter-mcp-client`.
2. Declare the two entries `orders-local` and `knowledge-http` under the appropriate transport groups.
3. Build the STDIO server, use an absolute JAR path, and ensure there is no logging on stdout.
4. Start the HTTP server and verify the endpoint/path supported by the SDK.
5. Start the host; observe both clients initializing and inspect capability details.
6. Call `tools/list` on each server and verify each tool belongs to the right connection.
7. Call `tools/call` with valid arguments, invalid arguments, and a missing ID.
8. If using a model starter, configure `ChatClient` with read-only tools and inspect tool call traces.
9. Stop the HTTP server and STDIO process in separate tests; record how the host reacts.
10. Create a duplicate tool name scenario with `search` and propose an appropriate filtering/renaming strategy.
11. Verify that shutdown leaves no orphan STDIO processes and does not reuse expired sessions.

### 11.3. Acceptance criteria

| Criterion | Evidence |
|---|---|
| Correct starter and BOM selected | Build succeeds per the version support matrix |
| Clear connection names | Configuration contains `orders-local` and `knowledge-http` |
| Connections initialize | Initialization succeeds on each server |
| Accurate discovery | `tools/list` returns the expected list for each server |
| Accurate invocation | `tools/call` returns results matching sample data |
| Clear authorization | No data/secret leakage from one connection to another |
| Errors categorized | Distinguishes transport, tool schema, and business errors |
| ChatClient does not fabricate data | When a tool fails, reports unverified instead of guessing |
| Lifecycle managed | Transports/processes are released when the host stops |

## 12. Common misconceptions

- **"The connection name is the server name."** No: the host assigns the connection name; the server announces its own name.
- **"Installing the MCP Client starter automatically gives you ChatClient."** No: ChatClient requires a model starter and proper provider configuration.
- **"If two servers both have a `search` tool, the starter automatically namespaces them."** Do not assume this: inspect the actual callbacks.
- **"`type: SYNC` means SSE cannot be used."** No: execution model and transport response are two separate concerns.
- **"Legacy HTTP+SSE and Streamable HTTP have the same configuration."** No: verify the corresponding transport and endpoint.
- **"Just connecting automatically grants access to all resources."** No: authentication and authorization are required per context.
- **"With tool callbacks configured, all MCP resources/prompts also go into the system message."** No: the host must handle each capability separately.
- **"A client timeout proves the tool did not run."** False: reconcile state before retrying a tool with side effects.
- **"An MCP Client over STDIO always runs in the same JVM."** No: `command`/`args` normally run a child process.
- **"Startup success means all connections and tools are healthy."** No: you must verify initialization, discovery, and actual invocations.

**Key takeaway:** Spring AI MCP Client configuration consists of a **compatible starter**, the **right transport**, and **clear named connections**. Each connection has its own lifecycle, permission boundaries, and failure modes. When exposing tools to `ChatClient`, the application must select appropriate tools, verify discovery, and ensure all data is verified on the backend. This is the foundation for scaling from one MCP Server to many while preserving stability and safety.
