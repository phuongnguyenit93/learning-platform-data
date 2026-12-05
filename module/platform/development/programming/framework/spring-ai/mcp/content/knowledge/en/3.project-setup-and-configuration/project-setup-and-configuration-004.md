# Choosing Starters for STDIO, WebMVC, and WebFlux

## 1. Purpose and Context

When starting a **SPRING_AI_MCP** project, your starter choice determines whether the application acts as an **MCP Server** or **MCP Client**, runs locally over **STDIO** or serves/calls MCP over **HTTP**, and uses the **Spring MVC** or **Spring WebFlux** web stack. This choice directly affects dependencies, process lifecycle, deployment, security, and testing.

The Model Context Protocol (MCP) enables AI applications to access **tools**, **resources**, and **prompts** through a shared contract. Spring AI provides starters and bridges to build Servers, connect Clients, and expose MCP tools to `ChatClient`. Before writing code, distinguish three concepts:

- **Role**: does the application **provide** tools/resources/prompts (Server) or **consume** them (Client, inside the Host)?
- **Transport**: are MCP messages sent over a local process's `stdio` or over HTTP?
- **Web stack**: if deploying an HTTP Server, does the application use servlet-based **Spring MVC (WebMVC)** or reactive **Spring WebFlux**?

These three concepts are related but not synonymous. **WebMVC and WebFlux are Spring HTTP stack choices**, whereas **STDIO is a transport choice**. An MCP Server using WebMVC still speaks the same MCP protocol as one using WebFlux; the main differences lie in the runtime, HTTP integration, and operational characteristics.

After this lesson, you will be able to select starters based on deployment requirements, identify matching starters for Server and Client, write a minimal configuration, register an illustrative tool, and test the tool-call flow along with common configuration errors.

## 2. Starter Selection Table by Purpose

For **Spring AI 1.x** releases following the common MCP starter layout, typical artifact names are:

| Role | Connection / Stack | Starter to Consider | When to Choose |
| --- | --- | --- | --- |
| **MCP Server** | **STDIO** | `spring-ai-starter-mcp-server` | Tool runs in a process launched by the Host, such as desktop or CLI tools. |
| **MCP Server** | **WebMVC** (Servlet HTTP) | `spring-ai-starter-mcp-server-webmvc` | Spring Boot service already using Spring MVC or integrating blocking libraries, security, servlet filters, and servlet web infrastructure. |
| **MCP Server** | **WebFlux** (Reactive HTTP) | `spring-ai-starter-mcp-server-webflux` | WebFlux-based service with reactive/streaming pipelines wanting to stay on the same web stack. |
| **MCP Client** | **STDIO**, or transports supported by the release starter | `spring-ai-starter-mcp-client` | Host connecting to a local MCP Server via process configuration. |
| **MCP Client** | **HTTP via WebFlux/WebClient** | `spring-ai-starter-mcp-client-webflux` | Host needing to connect to remote MCP Servers over HTTP using a release-supported transport. |

Artifact names and transport capabilities for each starter can vary across Spring AI releases or MCP SDK versions. Before adding dependencies, verify **the documentation for the exact Spring AI version** paired with your chosen Spring Boot version, especially regarding **Streamable HTTP** and **legacy SSE**. This table is a starting point for selecting roles and starter types; it does not mean every release shares the same property set or default behavior.

**Do not add all three MCP Server starters to one application just to "support everything."** First choose one execution model and one clear web stack; implement multi-transport only if explicitly required and clearly supported by your library version.

### Decision Flowchart

```mermaid
flowchart TD
    A[What are you building?] --> B{Providing or consuming MCP?}
    B -->|Providing capabilities| C{Where does the Server run?}
    B -->|Consuming capabilities| D{What does it connect to?}
    C -->|Local process launched by Host| E[Server starter: mcp-server - STDIO]
    C -->|HTTP service| F{Which web stack does the app use?}
    F -->|Spring MVC / Servlet| G[Server starter: mcp-server-webmvc]
    F -->|Spring WebFlux| H[Server starter: mcp-server-webflux]
    D -->|Local server over stdio| I[Client starter: mcp-client]
    D -->|Remote server over HTTP| J[HTTP-capable client starter, typically mcp-client-webflux]
```

For example, an IDE launching a tool to read a local repository will prefer a **STDIO Server**. An internal chatbot system querying a product catalog service over HTTP that is already written with `spring-boot-starter-web` will prefer a **WebMVC Server**. If the service uses `spring-boot-starter-webflux` and `Mono`/`Flux` pipelines, consider a **WebFlux Server**.

## 3. Preparing Dependencies and Versions

### 3.1. Aligning Spring AI Versions via BOM

With Maven, manage Spring AI dependencies using the BOM of **a single release**. Abbreviated `pom.xml` example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION` is a **placeholder**: replace it with an actual Spring AI version compatible with your project's Spring Boot version. When using a Spring Boot parent or another BOM, maintain one consistent version management setup. Do not treat this snippet as a complete `pom.xml`, as it omits the basic sections of a Maven project.

After setting up the BOM, pick **one** of the three MCP Server dependencies below for your scenario:

**STDIO Server**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

**WebMVC Server**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

**WebFlux Server**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
```

For a **Host** application connecting to an MCP Server, choose the Client dependency according to the transport:

```xml
<!-- Host connecting to a local server over STDIO -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Or, if your release provides HTTP transport through the WebFlux starter:

```xml
<!-- Host connecting to an HTTP MCP Server -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client-webflux</artifactId>
</dependency>
```

Dependencies for models (`spring-ai-starter-model-...`), security, persistence, logging, or the Host's web API are **separate** choices; an MCP starter alone does not provide an LLM for `ChatClient` reasoning. Web starters can bring in transitive dependencies: inspect the dependency tree and check actual runtime behavior rather than arbitrarily adding both `spring-boot-starter-web` and `spring-boot-starter-webflux`.

### 3.2. Why Be Careful About Mixing WebMVC and WebFlux?

Spring MVC uses servlet infrastructure; Spring WebFlux uses a reactive model. Spring Boot determines the web application type from the classpath and configuration. When both Spring MVC and WebFlux are present, **you cannot look only at the MCP starter name and assume the app will run reactively**. Verify the application type, the transport bean actually created, and the exposed endpoints.

Selection rules:

- **Existing application uses Spring MVC**: prefer the **WebMVC** MCP Server, especially when the business layer uses JDBC/JPA and blocking APIs.
- **Existing application uses Spring WebFlux**: prefer the **WebFlux** MCP Server, especially when the business layer and I/O are also reactive.
- **No HTTP needed, tool runs on the Host machine**: prefer the **STDIO** MCP Server.

WebFlux does not automatically turn a blocking database call into a non-blocking one. If a tool blocks threads for too long, design an appropriate execution strategy instead of assuming switching starters fixes performance issues.

## 4. Scenario A: MCP Server Running Over STDIO

### 4.1. Execution Model

With STDIO, the Host spawns or manages a **local MCP Server process** and exchanges protocol messages via `stdin` and `stdout`. No HTTP port needs to be opened.

```mermaid
sequenceDiagram
    participant H as Host / MCP Client
    participant P as Spring Boot MCP Server Process
    participant T as Business Tool
    H->>P: Launch java -jar ...
    H->>P: initialize via stdin
    P-->>H: initialize result via stdout
    H->>P: notifications/initialized
    H->>P: tools/list
    P-->>H: Tool list
    H->>P: tools/call
    P->>T: Execute logic
    T-->>P: Result
    P-->>H: tools/call result
```

Note: STDIO MCP sends **protocol messages over stdout**. Free-form log lines, startup banners, or `System.out.println` from application code can corrupt the message stream. Therefore, log and banner configuration is a mandatory part of the design.

### 4.2. Illustrative Configuration

For a Server using `spring-ai-starter-mcp-server`, the YAML configuration might look like this in Spring AI versions supporting these keys:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: local-catalog-mcp
        version: 1.0.0
        stdio: true
```

`web-application-type: none` prevents opening an unnecessary HTTP server. `banner-mode: "off"` reduces extra console output. **That alone does not guarantee clean stdout**: redirect console logging to `stderr` using appropriate logging configuration, or disable console output when running in a strict STDIO environment. Avoid any `print` calls to stdout from tools, libraries, and startup hooks.

A Host connecting to a local Server can configure the MCP Client by command name and arguments:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            localCatalog:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/local-catalog-server.jar"
```

The JAR path is just an example. The Host must have execution permission and be able to locate the file on the **machine running the Host**. If `command` is not found, the JAR does not exist, or the process exits during startup, the MCP Client cannot complete the handshake.

### 4.3. When Is STDIO a Poor Fit?

STDIO works well for local tools, yet is inconvenient when you need an MCP Server shared over the network, autoscaled independently, or serving multiple Hosts on different machines concurrently. In those cases, evaluate an HTTP Server with proper authentication and authorization.

With STDIO, the Server process's permissions typically come from the OS account and environment provided by the Host. Restrict the filesystem, credentials, network access, and data permissions available to that process.

## 5. Scenario B: WebMVC MCP Server

### 5.1. When to Choose WebMVC?

`spring-ai-starter-mcp-server-webmvc` is intended for MCP Server applications built on **Spring MVC/Servlet**. This is usually the most direct choice when a service already uses MVC controllers, a Spring Security filter chain, JDBC/JPA integrations, or blocking libraries.

Deployment diagram:

```text
Host / MCP Client --HTTP--> reverse proxy (optional)
                            |
                            v
                   Spring Boot WebMVC
                            |
                     MCP HTTP endpoint
                            |
                   ToolCallback / Service
                            |
                      Database / API
```

The MCP endpoint exposed by the starter supports the HTTP transport provided by your release, such as **Streamable HTTP** or **legacy SSE**. Endpoint paths and session mechanics depend on the Server version and configuration; **do not infer endpoints by appending tool names to URLs**. Calls such as `tools/list` or `tools/call` remain MCP protocol methods inside the protocol contract.

### 5.2. Illustrative WebMVC Configuration

```yaml
server:
  port: 8080

spring:
  ai:
    mcp:
      server:
        name: catalog-webmvc-mcp
        version: 1.0.0
        protocol: STREAMABLE
```

`protocol: STREAMABLE` is an example for **releases that expose such an HTTP protocol property**. If your release uses a different property or default, adjust according to that release's reference documentation. Do not copy this configuration to older SDK versions without checking; some releases only support SSE or configure endpoints differently.

A real service must add authentication, HTTPS, tool-level authorization, and appropriate rate limits. With proxies/load balancers, check buffering, timeouts, and streaming/session headers so MCP connections are not dropped unexpectedly.

### 5.3. Common Pitfalls with WebMVC

- Adding the right MCP Server starter, yet the application does not run under the expected servlet web stack.
- Confusing the application's port with the full MCP endpoint URL.
- Client and Server using incompatible HTTP transports (e.g., one configured only for legacy SSE, the other only for Streamable HTTP).
- Spring Security or a proxy blocking initialization requests while logs only show HTTP 401/403/404.
- Tools are registered, yet `tools/list` is empty because the callback provider bean was not created or not detected by the starter.

When errors occur, check **transport and MCP initialization first**, then check business tools.

## 6. Scenario C: WebFlux MCP Server

### 6.1. When to Choose WebFlux?

`spring-ai-starter-mcp-server-webflux` is intended for MCP Servers using **Spring WebFlux**. It fits when a project already uses a reactive web stack, performs heavy asynchronous I/O, or has streaming requirements well suited to WebFlux.

This model is **not mandatory** simply because MCP can stream content. WebMVC can still provide the HTTP streaming mechanisms supported by the starter and release. Choose WebFlux because your application architecture, operational characteristics, and business libraries align with reactive programming.

### 6.2. Illustrative WebFlux Configuration

With the `spring-ai-starter-mcp-server-webflux` dependency, a Server configuration similar in concept to WebMVC is:

```yaml
server:
  port: 8081

spring:
  ai:
    mcp:
      server:
        name: catalog-webflux-mcp
        version: 1.0.0
        protocol: STREAMABLE
```

As with WebMVC, verify the protocol property name and endpoint shape against your Spring AI version.

If your business code relies on `Mono`/`Flux`, follow the callback contracts and **SYNC/ASYNC** server types supported by your MCP Server version. **WebFlux transport** and **SYNC/ASYNC server mode** are two distinct configuration dimensions: do not assume they are always identical. Never run blocking JPA/JDBC calls directly on the event loop; if you must use them, isolate execution to avoid blocking reactive worker threads.

### 6.3. WebMVC vs. WebFlux When Both Run HTTP?

| Criterion | WebMVC | WebFlux |
| --- | --- | --- |
| Application model | Servlet, typically suited for blocking processing. | Reactive, event-loop/non-blocking I/O. |
| Existing ecosystem | Integrates MVC controllers, servlet filters, blocking libraries. | Integrates WebFlux handlers/filters and reactive pipelines. |
| MCP connection | HTTP transport provided by the release starter. | HTTP transport provided by the release starter. |
| Deployment | HTTP service JAR/container, network port. | HTTP service JAR/container, network port. |
| Authorization | Configure Spring Security and enforce checks in tools/services. | Configure reactive security and enforce checks in tools/services. |
| Preferred situation | Existing application already running Spring MVC. | Existing application already running Spring WebFlux. |

Actual performance depends on connection count, I/O types, load, thread usage, and tool logic. Do not conclude WebFlux is always faster than WebMVC without benchmarking your application's workload.

## 7. Registering an MCP Tool: Shared Across Server Starters

After choosing a transport, the Server still needs to expose real capabilities. A familiar pattern in Spring AI is writing business methods annotated with `@Tool` and providing a `ToolCallbackProvider` to the starter's MCP Server mechanism.

Illustrative Java example:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogMcpToolsConfiguration {

    @Bean
    ToolCallbackProvider catalogToolCallbacks() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new CatalogTools())
                .build();
    }

    static class CatalogTools {

        @Tool(description = "Look up availability status for a product SKU")
        public String checkAvailability(String sku) {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            // Illustrative: replace with an authorized business query.
            return "SKU " + sku + " must be looked up in the inventory service";
        }
    }
}
```

This code illustrates the **registration mechanism**, not a complete inventory service: the method returns a placeholder string without accessing a real warehouse system. In a real system, the service must validate inputs, verify caller permissions, and return accurate results; errors must be converted into appropriate results/messages.

The key point is that `@Tool` and `ToolCallbackProvider` define the **tools a Server can expose**; the starter connects those tools to the MCP transport and protocol. Classes, methods, and auto-configuration strategies vary by release; verify the bean declarations supported by your release documentation.

### From Exposed Tool to Host ChatClient

```mermaid
sequenceDiagram
    actor U as User
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant T as CatalogTools
    U->>H: Is SKU SP-01 in stock?
    H->>C: ToolCallback invokes checkAvailability
    C->>S: MCP tools/call
    S->>T: checkAvailability("SP-01")
    T-->>S: Business result
    S-->>C: MCP result
    C-->>H: ToolCallback result
    H-->>U: Answer grounded in tool result
```

For a Host using Spring AI `ChatClient`, the MCP Client can be integrated to convert discovered tools into `ToolCallback` instances and register them with `ChatClient`. The model proposes calls, while the Host orchestrates them and the MCP Client transmits messages. Spring AI's `ChatClient` and the **MCP Client** are two distinct components.

## 8. Configuring an MCP Client for an HTTP Server

A Host connecting to an MCP Server on an internal network must pick a Client starter supporting the HTTP transport the Server provides. For releases supporting **Streamable HTTP** via `spring-ai-starter-mcp-client-webflux`, configuration may be structured as:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            catalog:
              url: "https://mcp.example.internal/mcp"
```

This is an illustrative template and does not assert that `/mcp` is the default URL for every MCP Server. The exact endpoint must come from the Server's configuration or documentation. In other releases, property group names or URL shapes may differ; do not reuse this config for legacy SSE if the Client requires separate properties.

For an HTTP Client, verify:

1. **Connectivity**: are DNS, proxy, TLS, URL/endpoint, and Server/Client transport compatible?
2. **Initialization**: does `initialize` complete; is the returned `protocolVersion` supported?
3. **Capability discovery**: does the Server advertise `tools`; does `tools/list` return the expected tools?
4. **Authorization**: do the Host's credentials have sufficient permissions to call tools and read data?
5. **Lifecycle**: are timeouts, retries, concurrency limits, session handling, and disconnections configured sensibly?

Do not put access tokens, API keys, or passwords directly into a committed `application.yml`. Use secret management mechanisms and pass credentials according to the authentication model of your transport and Server.

## 9. Environment-Specific Configuration: Local, Test, and Production

| Context | Usually Reasonable Choice | What to Confirm |
| --- | --- | --- |
| Building a tool for a desktop agent | STDIO Server, command configured on the Host. | Process launches, stdout is clean, paths and OS permissions are right. |
| Existing Spring MVC business app | WebMVC Server; Host connects over HTTP. | Spring Boot web stack, HTTP endpoint, Spring Security, proxy, timeouts. |
| Existing reactive service | WebFlux Server; Host connects over HTTP. | Reactive pipeline, blocking code isolation, session/streaming management. |
| Integration testing | Start test Server using the chosen transport. | Handshake, `tools/list`, `tools/call`, authorization errors. |
| Production sharing Server across Hosts | HTTP Server with appropriate operational security. | TLS, auth policy, permissions, observability, scaling, and endpoint protection. |

With STDIO, the Server's files and secrets live in the **Host machine's** environment. With HTTP, the Server can run as an independent service; therefore, identify callers, restrict permissions per tool, secure service-to-service traffic, and define session retention policies. Never assume every Server on the network is trustworthy merely because it speaks MCP.

## 10. Testing Your Starter Choice and Troubleshooting

To verify you chose the right starter, checking only that the Spring Boot app "starts successfully" is not enough. A properly configured MCP Server must complete initialization with a compatible Client and expose expected capabilities.

**Recommended smoke-test flow**:

1. Build the application with the chosen starter and matching transport configuration.
2. Connect using a compatible MCP Client/Inspector. For STDIO, let the Client launch the process; for HTTP, use the exact endpoint and transport.
3. Observe `initialize` → response containing `protocolVersion` and `capabilities` → `notifications/initialized`.
4. Call `tools/list`; confirm `checkAvailability` appears with the right description and input schema.
5. Call `tools/call` with a valid `sku`, then try an empty `sku` or wrong data type.
6. If connected from `ChatClient`, verify the model can suggest the tool and incorporate the returned result into its response.
7. Test scenarios where the Server is down, the Client times out, and the caller lacks permissions.

| Symptom | Cause to Investigate | How to Verify |
| --- | --- | --- |
| STDIO Client reports JSON parse error right at startup | Banner, logs, or `println` mixed into stdout. | Confirm stdout contains only MCP messages; redirect logs to stderr. |
| Client reports process/JAR not found | Wrong `command`, `args`, path, or execute permissions. | Check the Host process environment and permissions. |
| HTTP returns 404 | Wrong endpoint or transport not enabled. | Compare actual route from Server config and release docs. |
| HTTP returns 401/403 | Unauthenticated or insufficient permissions. | Check credentials, security filter chain, and caller permissions. |
| HTTP connects yet MCP initialize fails | Client/Server version, header, or transport mismatch. | Check protocol versions and transports supported by both sides. |
| Client sees an empty tool list | Tool/provider not registered or capability not advertised. | Inspect `ToolCallbackProvider` bean, starter config, and `tools/list` output. |
| Tool runs yet operation returns no result | Blocking tool, timeout, backend error, or improper exception handling. | Inspect business logs, execution duration, and `tools/call` output. |
| WebFlux Server runs unusually slowly | Blocking logic running on the event loop. | Check DB/API calls and scheduler/async boundaries. |
| Service runs servlet stack despite expecting reactive | WebMVC and WebFlux dependencies mixed together. | Check classpath, `web-application-type`, and actual transport beans. |

Distinguish **JSON-RPC** or transport errors from **tool business errors**. A tool can report an execution error via a `tools/call` result with `isError: true`; the Server should not send a fake success result to hide a backend failure. For operations with side effects, evaluate **idempotency** before retrying.

### Pre-Completion Configuration Checklist

- [ ] Clearly identify the **Server** or **Client** role.
- [ ] Choose **STDIO**, **WebMVC HTTP**, or **WebFlux HTTP** based on the runtime environment.
- [ ] Verify starter names and properties for the exact **Spring AI / MCP SDK release** in use.
- [ ] Align BOM versions, inspect the classpath, and avoid unintended mixing of MVC and WebFlux.
- [ ] Verify `initialize`, `protocolVersion`, `capabilities`, and `tools/list`.
- [ ] Register `ToolCallbackProvider` (when exposing tools) and validate input schemas.
- [ ] Verify access permissions, secrets, and TLS/OS permissions for the chosen transport.
- [ ] Test at least one successful tool call and one controlled error case.

## 11. Starter Selection Exercises

**Scenario 1:** You are writing a note-management tool for a desktop assistant. The assistant can run a `java -jar` command and communicate with that process over pipes. Which starter should you choose, and why is HTTP unnecessary?

**Scenario 2:** An enterprise already has an order management service built with Spring Boot MVC, Spring Security, and JPA. It wants to share an `orders.lookup` tool across multiple Hosts on the internal network. Which starter should be chosen, and what security concerns matter?

**Scenario 3:** A team has a WebFlux service integrating with reactive upstream APIs and wants to expose an MCP endpoint over HTTP. Which starter should they choose, and why must they verify that the tool is truly non-blocking?

**Scenario 4:** The Host connected to the MCP URL, yet `tools/list` does not show `orders.lookup`. Is this conclusive proof that the wrong starter was chosen? What steps will you check?

**Answer guidelines:** (1) `spring-ai-starter-mcp-server` with STDIO, no open port required; (2) `spring-ai-starter-mcp-server-webmvc`, securing both the transport and business authorization; (3) `spring-ai-starter-mcp-server-webflux`, because blocking code can still stall the event loop; (4) no, inspect the handshake, capabilities, `ToolCallbackProvider`, bean registration, tool filters, and permissions.

## 12. Key Takeaways

**Choose starters first by role and operational architecture**: `spring-ai-starter-mcp-server` for a STDIO Server; `spring-ai-starter-mcp-server-webmvc` for an MVC-based HTTP Server; `spring-ai-starter-mcp-server-webflux` for a WebFlux-based HTTP Server. On the Host side, choose the MCP Client starter matching the transport the Server actually supports, and wire discovered tools into `ChatClient`.

A properly configured Spring AI MCP project requires **version-compatible dependencies, matching transports on both sides, explicitly registered tools/resources/prompts, a successful MCP handshake, and controlled access permissions**. A starter alone does not guarantee those things; verify them with real connections and MCP calls.
