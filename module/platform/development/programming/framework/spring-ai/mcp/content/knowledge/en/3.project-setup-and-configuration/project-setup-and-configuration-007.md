# Preparing AI Models and Managing Connection Details Outside Source Code

In the **Project Setup and Configuration** chapter of the **SPRING_AI_MCP** module, we establish the foundation for a Spring AI application to use the **Model Context Protocol (MCP)**: a conversational model capable of tool calling, an MCP Client connecting to an MCP Server, and supplying **API keys, URLs, program paths, and tokens** without embedding secrets in source code.

The goal of this lesson is to build an application whose runtime environment and model provider can change through configuration alone. When connecting to a local MCP Server over `stdio` or a remote server over Streamable HTTP, an operator only needs to supply the right configuration and access permissions. The application can still use `ChatClient` to orchestrate requests, yet must distinguish model errors from MCP connection errors and control which tools may be called.

> The examples use **Spring AI 1.x** configuration style with Spring Boot. Specific artifacts, properties, and APIs can vary across Spring AI / MCP Java SDK releases. Always check the documentation for your exact version before applying settings to a running project. Model names, addresses, and paths below are **illustrative values**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Choose an appropriate chat model for Spring AI to invoke tools through MCP.
2. Explain the distinct responsibilities of the model provider, `ChatClient`, MCP Client, and MCP Server.
3. Declare minimal dependencies and configuration for a Spring AI application with a model and MCP Client.
4. Externalize API keys, endpoints, server commands, JAR paths, and credentials outside source code.
5. Use environment variables, Spring profiles, and environment-specific secret management systems.
6. Choose `stdio` or Streamable HTTP based on how the server is deployed, and understand authentication and authorization boundaries.
7. Quickly verify configuration using success cases, missing secrets, connection failures, models lacking tool-calling support, and denied access scenarios.

## 2. Architecture to Prepare

A Spring AI application typically coordinates two **independent** connections:

- **Connection to the model provider**: `ChatClient` works with a `ChatModel` to send conversations and receive answers or tool-call requests.
- **Connection to the MCP Server**: the MCP Client discovers tools, resources, and prompts and executes the corresponding MCP methods over the chosen transport.

`ChatClient` does not replace the MCP Client. Nor is the MCP Client an AI model provider. An MCP Server can operate completely without any model provider API key.

```mermaid
flowchart LR
    U[User] --> A[Spring Boot Application]
    A --> CC[Spring AI ChatClient]
    CC <-->|Model API + credentials| L[ChatModel / AI Provider]
    A --> C[MCP Client]
    C <-->|stdio or Streamable HTTP| S[MCP Server]
    S --> T[Tools]
    S --> R[Resources]
    S --> P[Prompts]
    CC <-->|Tool callbacks when configured| A
```

**Typical flow:** a user asks about an order's status; the model receives the catalog of tools permitted by the application; the model proposes calling `lookup_order`; Spring AI forwards the call via the MCP Client to the MCP Server; the result returns to the conversation so the model can draft an answer. This outcome requires **both a model supporting tool calling** and **a working MCP connection**.

| Component | What to Prepare | Typical Errors |
|---|---|---|
| `ChatModel` | Provider, model ID, credentials, endpoint, quota | `401`, nonexistent model, quota exceeded, model lacks tool support |
| Spring AI `ChatClient` | Model bean, tool callbacks, system instructions | Tools not visible, wrong tools registered, bean conflicts |
| MCP Client | Transport, connection name, URL or command, lifecycle | Connection failure, timeout, wrong protocol/transport |
| MCP Server | Registered tools, data-read config, authentication and permissions | Empty `tools/list`, `tools/call` failure, `403` |
| Config infrastructure | Environment variables, profiles, secret store, file permissions | Missing env var, leaked key, wrong production endpoint |

## 3. Choosing an AI Model Capable of Tool Calling

In MCP lessons, **not every chat model is suitable**. If the application wants the model to decide when to invoke MCP tools, both the model and the provider integration must support **tool/function calling**. A text-generation-only model without tool-calling support may answer ordinary chat prompts yet fail to execute the `tools/call` workflow.

### 3.1. Selection Criteria

| Criterion | Evaluation Question | Impact on MCP Project |
|---|---|---|
| Tool calling | Do the model and provider API support tool calls? | Mandatory for model-driven MCP tool invocation |
| Tool selection accuracy | Does the model pick the right tool and populate schema-valid arguments? | Reduces wrong calls and parameter errors |
| Context window | Is it large enough for the query, tool descriptions, and results? | Large tool catalogs increase token count |
| Cost / latency | What are the time and budget costs across multiple turns? | One request may involve model call, tool call, then another model call |
| Data and residency | What data is sent to the provider and where is it stored? | Governs which data may enter prompts/tool responses |
| Quotas | Are rate limits/quotas and suitable retry mechanisms in place? | Prevents errors under high load or parallel requests |
| SDK compatibility | Does Spring AI's provider starter support the needed model/features? | Affects `ChatClient` and tool callback wiring |

You can use a commercial provider or a self-hosted model, as long as Spring AI's chat integration and tool-calling support meet your requirements. **MCP does not mandate a specific provider or model ID.** Choosing the model provider is independent of whether the MCP Server runs over `stdio` or HTTP.

### 3.2. Using a Model Suitable for Development

In development, start with a model documented by the provider as supporting tool calling, with valid access and controlled testing cost. Configuration examples use `gpt-4o-mini` to illustrate the OpenAI API; before deploying, confirm whether that model ID is available in your account and API version. The model ID can be swapped via an environment variable, enabling testing and upgrades without editing Java code.

Set realistic limits on **response time, tool-call iterations, and output tokens** at the application/provider layer where supported by the SDK. For data-mutating tools, even if the model picks the right tool, the backend must still validate permissions, arguments, and user confirmation.

## 4. Creating a Minimal Project and Dependencies

A Spring Boot application needs at least these pieces:

- The Spring AI starter for the chosen **model provider**.
- The Spring AI **MCP client starter** when the application acts as a client calling servers.
- A web starter only if the application exposes a REST API or HTTP UI; **an MCP Client application using stdio does not automatically need a web starter**.
- Database drivers and business libraries only when tools/servers actually need data access.

The Maven example below illustrates the Spring AI BOM alongside two starters without pinning an arbitrary version:

```xml
<properties>
    <!-- Choose a Spring AI version compatible with the Spring Boot version in use. -->
    <spring-ai.version>REPLACE_WITH_TESTED_VERSION</spring-ai.version>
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

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
</dependencies>
```

**Remember each role:** `spring-ai-starter-model-openai` configures the connection to an example model provider; `spring-ai-starter-mcp-client` connects to an MCP Server. If you use a different provider, use that provider's model starter and properties. Do not add an MCP server starter to a client application just because it wants to call tools. An application acting as an **MCP Server** has its own server dependencies and configuration.

Use a Spring Boot, Spring AI, and MCP Java SDK version set tested together. When upgrading, pay special attention to property names, tool callback creation, transports, and paginated tool catalog handling.

## 5. Managing Configuration and Secrets Outside Source Code

### 5.1. Classifying Information

Not every configuration value is secret, yet all values that vary across environments should stay outside business code:

| Value | Example | Is It Secret? | Appropriate Source |
|---|---|---|---|
| Model API key | `OPENAI_API_KEY` | **Yes** | Secret manager or protected environment variable |
| MCP HTTP access token | `MCP_ACCESS_TOKEN` | **Yes** | Secret manager, dynamic token, or integrated auth mechanism |
| Provider endpoint | `AI_PROVIDER_BASE_URL` | Usually no, though may be internal | Per-environment configuration |
| MCP Server URL | `MCP_SERVER_URL` | Usually no; avoid exposing internal addresses | Profile / environment variable |
| Local JAR path | `MCP_SERVER_JAR_PATH` | Usually no | Environment variable or launch config |
| Model ID | `AI_CHAT_MODEL` | No | Per-environment configuration |
| Tenant/namespace | `MCP_TENANT` | May be sensitive depending on context | Managed configuration; permissions checked in backend |

API keys and tokens **must never** be placed directly in Java code, committed to Git, embedded in URL diagrams, or inserted into model prompts. Externalizing configuration also makes rotating credentials, switching environments, and changing providers far easier to manage.

### 5.2. Configuring the Model via Environment Variables

Example `src/main/resources/application.yml` for a **client** application:

```yaml
spring:
  application:
    name: commerce-assistant
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL:gpt-4o-mini}
```

Meaning:

- `${OPENAI_API_KEY}`: requires an environment variable named `OPENAI_API_KEY`. The application never stores the key value in source code.
- `${AI_CHAT_MODEL:gpt-4o-mini}`: if unset, uses a default model ID for development convenience. **Never set a default value for a secret API key**.
- When using an API-compatible endpoint from another provider or private infrastructure, configure the base URL property matching your starter/version and its corresponding authentication settings. Do not assume changing the URL alone makes all APIs compatible.

Spring Boot resolves configuration from multiple property sources such as YAML files, environment variables, command-line arguments, and integrated config sources. Values can be overridden depending on precedence and launch flags. Using placeholder syntax clearly indicates which external settings are required.

### 5.3. How to Supply Environment Variables

When running from an **IDE**, set environment variables in the Run/Debug Configuration. In **containers**, use secret injection or orchestrator-provided environment variables; in **CI/CD**, use the platform's secret store rather than literal keys in pipeline scripts. On developer machines, use a secret manager or session-scoped environment variables with restricted access.

Example runtime environment values supplied to the application:

```text
OPENAI_API_KEY       = <injected by secret store at runtime>
AI_CHAT_MODEL        = gpt-4o-mini
MCP_SERVER_URL       = https://mcp.example.internal/mcp
```

Values in angle brackets are placeholders only; **never copy real keys into docs, commits, or logs**.

**Note on `.env` files:** Spring Boot does not automatically load arbitrary `.env` files just because they sit next to `application.yml`. If you use `.env` for development, you need explicit loading via your IDE, launcher, or an integration library. Files containing secrets must be excluded from Git, have restricted read permissions, and have a rotation/revocation plan if accidentally exposed. Do not rely on `.gitignore` alone, because files already tracked by Git do not stop being tracked automatically.

### 5.4. Spring Profiles: Local and Production

You can place shared settings in `application.yml` and environment-specific settings in `application-local.yml` and `application-prod.yml`. Example separating the model ID from credentials:

```yaml
# application-local.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${AI_CHAT_MODEL:gpt-4o-mini}
```

```yaml
# application-prod.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${AI_CHAT_MODEL}
```

Activate a profile via `SPRING_PROFILES_ACTIVE` or Spring Boot launch arguments. **Never hardcode `spring.profiles.active` inside a profile-specific file**. In production, require explicit model IDs, credentials, and endpoints to prevent accidentally running with illustrative defaults.

Profiles help **select configuration**; they are not a security layer. All real secrets must still come from environment variables or a secure secret management system.

## 6. Preparing a Local MCP Server Connection Over stdio

With `stdio`, the MCP Client launches a server process and exchanges protocol messages over that process's stdin/stdout. This fits well when tools run on the application's machine and the host can manage child process lifecycles.

Example addition to the **client application's** YAML:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            commerce-local:
              command: java
              args:
                - -jar
                - ${MCP_SERVER_JAR_PATH}
```

Notes:

1. `MCP_SERVER_JAR_PATH` is the path **to a pre-built server JAR**, provided on the machine running the application.
2. The `java` command must be on the host process's `PATH`, or you must specify a valid executable path.
3. `type: SYNC` illustrates the synchronous client mode in a Spring AI line supporting this property; if using an asynchronous client, choose the matching APIs, callbacks, and configuration.
4. An MCP Server running over stdio must reserve **stdout for MCP messages**. Banners, debug prints, or application logs written to stdout can corrupt JSON-RPC; redirect logs to stderr or another supported sink.
5. Never pass API keys via command-line arguments when safer mechanisms exist, because command lines sometimes appear in shell history, process inspection tools, or startup logs.

In real deployments, an MCP Server may run via another executable, such as Node.js, Python, or a vendor-provided binary. The client only needs the right command, args, and process environment. **Be careful never to allow running user- or model-supplied commands**; commands and executables must be specified by the application administrator.

### 6.1. What Must Be Ready Before the Host Starts?

- The server runtime (e.g., an appropriate Java version) is installed and file execute permissions are granted.
- A valid server path exists on the **exact host/container** running the MCP Client.
- Environment variables needed by the MCP Server (such as database credentials) are supplied to the server process under least privilege.
- The MCP Server registers at least the required capability (such as `tools`), and call handlers can access business data.
- The host defines policies for timeouts, stopping child processes, and restarting after lost connections.

The MCP Server does not necessarily need to connect to the AI provider. If the server only provides `lookup_order` to read order data, provider credentials belong in the **host/chat** application, while database credentials (if any) belong to the server under its own permissions.

## 7. Preparing a Remote MCP Server Connection Over HTTP

When an MCP Server is deployed as a shared network service, **Streamable HTTP** can be used if both the MCP Java SDK and your Spring AI starter support this transport.

Example client configuration in a Spring AI branch supporting the `streamable-http` property name:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            commerce-remote:
              url: ${MCP_SERVER_URL}
```

Illustrative environment variable:

```text
MCP_SERVER_URL = https://mcp.example.internal/mcp
```

**Verify the MCP Server's actual endpoint path.** The exact URL may include a routing path such as `/mcp` and differ across deployments; do not assume every server uses the example path.

### 7.1. Securing HTTP Connections

Beyond the URL, a remote MCP Server may require OAuth/access tokens or another authentication mechanism advertised by the server and supported by the infrastructure. **Do not assume** every starter has a YAML property to pass arbitrary `Authorization` headers for every transport. How tokens/headers are attached, refreshed, and integrated with OAuth depends on the MCP Java SDK/Spring AI version and server policy; configure them at the transport or security layer as supported by the SDK.

For remote connections, ensure you:

- Prefer **HTTPS**, verify certificates and hostnames, and never disable TLS verification to work around connection errors.
- Supply credentials via a secret manager or dynamic tokens; protect tokens from logs and model payloads.
- Validate client identity, user/tenant permissions, and action scope on the MCP Server; connection authentication **does not replace per-tool authorization**.
- Set timeouts, retry limits, session management when required by the protocol/transport, and disconnect handling.
- Never allow arbitrary user-supplied MCP URLs to be connected automatically from the server side without an allowlist and network access controls, to prevent SSRF or unauthorized internal network access.

### 7.2. Comparing Operational Aspects

| Criterion | `stdio` | Streamable HTTP |
|---|---|---|
| Where does the MCP Server run? | Usually a child process started by the host | Service at a network address |
| Core configuration | `command`, `args`, environment | `url`, transport, security context |
| Access control | OS process permissions, environment variables | TLS, client authentication, tenant/user permissions |
| Failure detection | Dead process, corrupted stdout, missing runtime | DNS/TLS/HTTP status, timeouts, session state |
| Best fit | Local tools, IDE/desktop, single-host integration | Shared service infrastructure, multiple hosts |

Choose the transport based on where the server runs and how it is operated. **The MCP tools/resources/prompts contract keeps the same semantics**, while message delivery and connection management differ.

## 8. Combining Model and MCP Client Configuration in One Application

The following example shows configuration for a **client application using an OpenAI model + MCP stdio** in development. Both secret values and actual paths are externalized:

```yaml
# application.yml — shared configuration for the demo application
spring:
  application:
    name: commerce-assistant
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL:gpt-4o-mini}
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            commerce-local:
              command: java
              args:
                - -jar
                - ${MCP_SERVER_JAR_PATH}
```

A `ChatClient` bean can receive tool callbacks from the MCP client integration. Java example:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {

        return builder
                .defaultSystem(
                    "Answer based on verified data. "
                    + "Do not fabricate tool results."
                )
                .defaultToolCallbacks(mcpToolCallbacks)
                .build();
    }
}
```

This snippet assumes Spring AI has created a `ToolCallbackProvider` from the MCP Client. If multiple providers exist in the application, select the right bean via qualifiers or explicit configuration to avoid invoking the wrong tools. When the SDK version changes, verify callback APIs and catalog reload behavior.

**Important distinction:** adding `defaultToolCallbacks(...)` supplies **tools** to the model's tool-calling loop. It **does not automatically read** every MCP resource or **apply** every MCP prompt. The host must decide when to use `resources/read` or `prompts/get` and pass content through appropriate trust checks.

### 8.1. Success Flow

```mermaid
sequenceDiagram
    actor U as User
    participant A as Spring AI Host
    participant M as ChatModel Provider
    participant C as MCP Client
    participant S as MCP Server
    A->>C: Initialize connection
    C->>S: initialize + tools/list
    S-->>C: Capabilities + tool definitions
    U->>A: Check order DH-1001
    A->>M: Question + permitted tool definitions
    M-->>A: Tool call lookup_order(DH-1001)
    A->>C: Invoke tool callback
    C->>S: tools/call
    S-->>C: Order details
    A->>M: Tool result
    M-->>A: Final answer
    A-->>U: Grounded response
```

Here, the model provider only sees information sent by the host in prompts and tool calls; the MCP Server can hold business data that the model does not know until a tool is called and its result is shared. Therefore, the system must control what data may leave to the provider.

## 9. Lifecycle Secret Governance

Moving keys to environment variables only solves where they are **declared**. To operate safely, manage the full lifecycle:

1. **Creation and provisioning:** issue API keys/tokens in authorized systems with clear purposes and quotas; prefer service accounts or identities controllable per environment.
2. **Distribution:** use a secret manager, runtime injection, or secured config channel; never send keys via chat, issues, study notes, or commits.
3. **Usage:** the program reads keys from the environment and uses them only for the intended provider/endpoint; never print values at startup or in exceptions.
4. **Monitoring:** track call counts, quotas, `401`/`403` errors, token expirations, costs, and anomalous access; scrub secret fields from traces.
5. **Rotation / revocation:** swap keys without editing source code; establish processes for updating and revoking old keys and verify recovery after rotation.

### 9.1. Secrets in Kubernetes or Orchestrated Environments

Containers typically receive configuration via secret/environment injection or mounted secret volumes. For example, Kubernetes can map a key to a pod's `OPENAI_API_KEY` environment variable. However, **Kubernetes Secrets do not automatically guarantee encryption everywhere**; configure RBAC, etcd protection, encryption at rest, and environment-specific access controls.

In CI/CD, grant secret access only to jobs that genuinely need it, and avoid running untrusted steps with secret privileges. **Never bake tokens into build artifacts or container images.** An image is built once; different environments can run the same image with separate configurations and secrets.

### 9.2. Controlling Logs and System Observability

Log:

- Logical config/connection names, environment, transport, model ID, and startup time.
- Whether credentials are present or absent, **never the credential values themselves**.
- Tool call counts, error categories, latencies, and failure rates, with sensitive inputs masked.
- Configuration changes relevant to system behavior when incidents occur.

Never log raw `Authorization` headers, cookies, API keys, tokens in URIs, full MCP requests containing personal data, or sensitive tool responses. Beyond application logs, audit reverse-proxy access logs, APM tools, and distributed tracing.

## 10. Verifying Configuration Before Calling Tools

Start with **controlled quick checks**, since failures can occur at multiple layers:

| Step | What to Verify | How to Confirm |
|---|---|---|
| 1. Configuration | Active profile is right, required variables are set | Application resolves placeholders without keys in files |
| 2. Model | `ChatModel` bean initializes, provider accepts key/model ID | A plain chat request without tools succeeds |
| 3. MCP transport | Local server launches or HTTP server is reachable | MCP connection and initialization succeed |
| 4. Discovery | `tools/list` includes expected tools | Tool names/schemas appear; no missing pages from pagination |
| 5. Registration | `ChatClient` has the right tool callbacks | Tools are presented to the model in the right session |
| 6. Execution | `tools/call` with valid arguments | Server returns an application-validated result |
| 7. Authorization | Unauthorized user cannot perform actions | Backend denies per policy |
| 8. Failure behavior | Timeout, stopped server, wrong key | App reports error at the right layer without fabricating data |

First try a simple chat **without tools** to verify the model provider. Next, test `tools/list` and invoke a **read-only** tool using mock data. Finally, combine them in `ChatClient`. This isolates failure points without triggering side-effecting business operations.

### 10.1. Error Patterns and Diagnostics

**Case A: Missing model API key.** The `${OPENAI_API_KEY}` placeholder fails to resolve or the provider rejects authentication. Check that the variable is set in the **running Java process**, not just in another terminal window. Never fix this by committing a key to Git.

**Case B: Model lacks tool-calling support.** Basic chat works, yet the model never produces a tool call or the provider rejects tool schemas. Switch to a compatible model/API and inspect the starter/provider config. Do not blame the MCP Server if `tools/list` is valid.

**Case C: Wrong stdio path.** The client cannot launch `MCP_SERVER_JAR_PATH` or cannot find `java`. Verify the path **on the host machine**, execute permissions, and runtime. If the server prints a banner to stdout, fix server logging.

**Case D: Wrong or unreachable HTTP endpoint.** DNS, TCP connectivity, TLS, reverse proxy, endpoint path, or transport mismatch. Verify the configured URL, server status, and transport type. `401` usually points to authentication and `403` to permissions, while `404` may indicate a wrong path; actual semantics depend on the server/proxy.

**Case E: `ChatClient` sees no tools.** Both the model and MCP Server are running, yet callbacks are missing, tools are unregistered, or the catalog was only partially loaded. Check the `ToolCallbackProvider` bean, `tools/list` output, capabilities, and pagination support in your SDK version.

**Case F: Tool runs yet returns an error.** Distinguish JSON-RPC/transport errors from business errors reported in `tools/call` results. Never give the user an affirmative answer without verifying the actual result.

### 10.2. Managing Timeouts and Retries

At minimum, enforce timeouts on model calls, MCP initialization/catalog reads, and tool execution. These limits may need separate configuration on the HTTP client, transport, or SDK depending on version.

- For safe **read-only** requests, bounded retries with backoff can be helpful.
- For **side-effecting** tools such as creating orders, processing payments, or canceling requests, never retry blindly after a timeout. Check idempotency and business state first.
- When the model provider fails, the MCP Server can still operate normally. When the MCP Server fails, the model may still give a general answer, yet must never fabricate data obtainable only through the tool.

## 11. Practice: Moving Configuration Outside Source Code

**Context:** Build an order-lookup assistant with Spring AI, connecting a model provider and an MCP Server exposing `lookup_order(orderId)`. Test first with a local MCP Server, then switch to an HTTP server without changing Java logic.

### Part A — Prepare the Application

1. Create a Spring Boot application with compatible model provider and MCP Client dependencies.
2. Configure `OPENAI_API_KEY` and `AI_CHAT_MODEL` from the environment; never store key values in repository files.
3. Create a `stdio` configuration for `commerce-local` with `MCP_SERVER_JAR_PATH` supplied externally.
4. Build `ChatClient` with clearly sourced tool callbacks.
5. Verify regular chat works, then verify `lookup_order` is discovered and invoked with mock data.

### Part B — Switch Environments

1. Create a separate profile for the environment using Streamable HTTP and supply `MCP_SERVER_URL` via the environment.
2. Configure remote MCP authentication according to the SDK/transport and server policy; never put access tokens in URLs.
3. Leave the `ChatClient` business logic unchanged as long as the tool contract stays the same.
4. Verify client-server compatibility: handshake, capabilities, catalog, tool schemas, and results.
5. Confirm the server still enforces permissions when the tool executes, even when the model already sees the tool.

### Part C — Error and Security Scenarios

| Test Case | Expected Outcome |
|---|---|
| Omit `OPENAI_API_KEY` | Startup or model call fails clearly; never falls back to a hardcoded key |
| Set wrong `MCP_SERVER_JAR_PATH` | Client reports server launch/connection error rather than claiming the tool does not exist |
| Point `MCP_SERVER_URL` to a wrong endpoint | Reports a diagnosable connection/transport/path error |
| Use a model without tool calling | Identifies model limitation rather than falsely blaming MCP |
| Use an under-privileged MCP token | Operation is denied; privileges are not elevated through `ChatClient` |
| Stop MCP Server mid-call | Timeout or connection failure is reported faithfully |
| Enable debug logging | API keys/tokens never appear in logs or traces |
| Two environments run the same code/image | Each receives independent model IDs, endpoints, and secrets |

**Completion criteria:** model IDs, credentials, and MCP endpoints can be changed entirely outside source code; the application discovers and uses permitted tools; errors are attributed to the right layer; no secrets appear in source code, commits, logs, or prompts.

## 12. Pre-Run Preparation Checklist

- [ ] Choose a model and provider supporting tool calling with sufficient test quota.
- [ ] Align Spring Boot, Spring AI, and MCP Java SDK versions.
- [ ] Use the right model provider and MCP client starters for each role.
- [ ] API keys/tokens come from environment variables or a secret manager, never stored in the repository.
- [ ] Model IDs, endpoints, and command/JAR paths are configured per environment.
- [ ] `stdio` has the required runtime, path, and execute permissions; stdout is reserved for the protocol.
- [ ] Streamable HTTP uses the right URL/transport and is secured with HTTPS and proper authentication.
- [ ] Tool callbacks are attached to the right `ChatClient`; resources and prompts are loaded as needed.
- [ ] Appropriate timeouts, error handling, access controls, and retry limits are in place.
- [ ] Tested missing secrets, dropped connections, wrong models, permission errors, and failed tool calls.

## 13. Key Takeaways

In **SPRING_AI_MCP**, model selection and MCP Server connectivity are **two independent configuration areas that must both work** to build a tool-calling assistant. `ChatClient` uses `ChatModel`; the MCP Client connects to servers to discover and execute MCP capabilities. The model can propose tool calls, yet real data access and operational permissions must always be enforced by the application and server.

Using **Spring Boot externalized configuration**, environment variables, profiles, and secret managers lets applications move across environments without code edits. Each transport has its own setup and operational concerns; every remote connection requires attention to authentication, TLS, timeouts, and permission boundaries. A reliable setup must be tested end to end from the model provider through the MCP Server, not judged solely on successful application startup.

**Self-check question:** An application connects to the MCP Server and receives the full `tools/list`, yet the AI provider rejects tool-calling requests. What should you fix first? **Answer:** verify the model ID, tool-calling support, and provider/Spring AI configuration; a successful MCP connection alone does not guarantee the model can invoke tools.
