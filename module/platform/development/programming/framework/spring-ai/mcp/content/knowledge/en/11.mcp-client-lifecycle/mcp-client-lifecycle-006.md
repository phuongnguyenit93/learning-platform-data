# Initializing the client and reading server info and capabilities

## 1. Why does an MCP Client need to initialize before calling tools?

In the **SPRING_AI_MCP** module, Spring AI allows AI applications to interact with **tools**, **resources**, and **prompts** through the **Model Context Protocol (MCP)**. When building an MCP Server, you advertise the capabilities the Server provides; when building an **MCP Client**, the first job is not immediately calling `tools/call`, but **establishing the connection, initializing the protocol, and reading the contract declared by the Server**.

For example, a Spring Boot Host using `ChatClient` wants to connect to two MCP Servers:

- **Orders Server**: provides `orders.lookup` and `orders.cancel` tools to query and manage orders.
- **Knowledge Server**: provides resources and prompts to read policies and prepare customer reply templates.

Before the Host displays or exposes a tool to the model, the MCP Client needs to answer several questions:

1. Is the transport between Client and Server active yet?
2. Have the Client and Server selected a **compatible MCP version**?
3. What application name and version does the Server report for itself?
4. Which **capabilities** groups does the Server advertise: tools, resources, prompts, completions, or other features?
5. Which capabilities require additional conditions, such as subscriptions or list-change notifications?
6. When the connection breaks, how will the Host report, recover, or close the Client?

Calling a method the Server does not support can fail even when TCP/HTTP is healthy. Conversely, seeing `capabilities.tools` does not guarantee suitable tools are ready to call: **capabilities declare feature support, while the specific catalog must be discovered after initialization**.

This lesson in **Building an MCP Client and Managing Its Lifecycle** focuses on `initialize`, `notifications/initialized`, `serverInfo`, `capabilities`, how to use them on the Spring AI side, and minimum checks before integrating `ChatClient`.

## 2. MCP Host, MCP Client, and MCP Server are three distinct roles

```mermaid
flowchart LR
    U[User] --> H[Spring Boot Host / ChatClient]
    H --> C1[MCP Client - Orders]
    H --> C2[MCP Client - Knowledge]
    C1 --> T1[STDIO or HTTP transport]
    C2 --> T2[STDIO or HTTP transport]
    T1 --> S1[Orders MCP Server]
    T2 --> S2[Knowledge MCP Server]
    S1 --> B1[(Order Service)]
    S2 --> B2[(Knowledge Repository)]
```

| Role | What does it do? | What not to confuse it with |
| --- | --- | --- |
| **Host** | Application orchestrating users, models, tool permissions, and conversation context. | The Host is not necessarily an MCP Server. |
| **MCP Client** | Manages an MCP connection/session, initializes, discovers capabilities, and sends MCP methods. | The MCP Client is not `ChatClient` talking directly to the model. |
| **MCP Server** | Exposes tools/resources/prompts and handles corresponding MCP requests. | The Server is not automatically granted access to all Host data. |
| **Transport** | Carries JSON-RPC messages over STDIO or HTTP. | The transport does not automatically determine the capabilities list. |

In a Host with multiple MCP Servers, there is typically **a separate Client–Server relationship per connection**. Do not mix `serverInfo`, protocol version, or discovery results from Server A with Server B. Nor should you assume every Server uses the same MCP version or supports the same tool types.

### 2.1. Distinguishing MCP Client from Spring AI `ChatClient`

Spring AI `ChatClient` is a convenient API for invoking models and orchestrating tool calling. The MCP Client speaks the **MCP protocol**. Some Spring AI starters can auto-configure MCP Clients and expose discovered tools as `ToolCallback` instances for `ChatClient`; bean names and wiring details depend on the release.

Conceptually accurate flow:

```text
User
    -> ChatClient / model
        -> Host-approved MCP ToolCallback
            -> Initialized MCP Client
                -> tools/call to MCP Server
                    -> Business backend
```

**`ChatClient` does not perform authorization checks on behalf of the MCP Server**. The Server must still authenticate callers, validate arguments, and enforce business rules where each tool is handled.

## 3. Initialization lifecycle: transport first, handshake second

Initializing an MCP Client is more than instantiating a Java object. At the protocol level, it requires an active transport and a successful **MCP initialization**.

Typical stages:

1. **Configure transport**: select a STDIO launch command or HTTP URL, credentials, timeouts, and stream handling.
2. **Connect**: for STDIO this may mean spawning the process and attaching stdin/stdout; for HTTP, preparing the HTTP transport and endpoint.
3. **Send `initialize`**: the Client proposes a protocol version, declares the Client's own capabilities, and provides Client identity metadata.
4. **Read `InitializeResult`**: the Server returns the chosen MCP version, `serverInfo`, `capabilities`, and optional metadata.
5. **Check compatibility**: proceed only if the Server-selected version is actually supported by the Client and the transport contract is valid.
6. **Send `notifications/initialized`**: marks that the Client side has completed initialization per the MCP sequence.
7. **Discover features**: call `tools/list`, `resources/list`, `prompts/list`, etc. only when the Server advertises the corresponding capability.
8. **Use in the application**: supply verified features to the Host/`ChatClient`, monitor errors, and close connections per lifecycle rules.

```mermaid
sequenceDiagram
    autonumber
    participant H as Spring AI Host
    participant C as MCP Client
    participant T as Transport
    participant S as MCP Server
    H->>C: Create Client from configuration
    C->>T: Open STDIO or HTTP transport
    T-->>C: Ready for exchange
    C->>S: initialize (protocolVersion + clientInfo + capabilities)
    S-->>C: InitializeResult (version + serverInfo + capabilities)
    C->>C: Validate version and metadata
    alt Compatible
        C->>S: notifications/initialized
        C-->>H: READY, metadata/capabilities
        H->>C: Request tools/list if tools supported
        C->>S: tools/list
        S-->>C: Actual tool list
    else Incompatible
        C-->>H: Initialization failed
        C->>T: Close / cleanup per SDK
    end
```

**Calling `initialize` repeatedly on the same connection is not the way to refresh the tool list.** When the Server supports list-change notifications, the Client should use the appropriate notification/refresh mechanism. If a fresh session is needed after an error, use the reconnect or reinitialize APIs supported by the MCP SDK rather than replaying out-of-state messages manually.

## 4. Reading and understanding the JSON-RPC `initialize` request

An illustrative request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "roots": {
        "listChanged": true
      }
    },
    "clientInfo": {
      "name": "spring-ai-orders-host",
      "version": "1.0.0"
    }
  }
}
```

This is an **example for a specific MCP version**, without claiming `2025-06-18` is the latest. Real Clients must use the version and fields supported by their SDK.

Key fields:

| Field | Meaning | Notes |
| --- | --- | --- |
| `jsonrpc` | Value `"2.0"` identifying the JSON-RPC framing protocol. | **Not** the MCP version. |
| `id` | Matches the response to the sent request. | The `initialize` response reuses the same ID. |
| `method` | `initialize`. | Distinct from `notifications/initialized`, which is a notification. |
| `params.protocolVersion` | MCP version proposed by the Client. | Must verify the version returned by the Server. |
| `params.capabilities` | Capabilities the **Client** can provide. | Not the Server's capabilities. |
| `params.clientInfo` | Name and version of the **Client application**. | Not the model's or Server's name/version. |

In the example, `roots.listChanged` is a **Client** capability, meaningful when the Client provides a roots list to the Server per the protocol/SDK. If the application does not implement roots, **do not advertise this capability merely because an example includes it**. A minimal Client can send `capabilities: {}` when it does not support specialized Client-side features.

### 4.1. Client capabilities are not Server capabilities

A common reasoning mistake is seeing `capabilities` in the `initialize` request and assuming the Server already has `tools` or `resources`. In reality:

- `initialize.params.capabilities` describes the **Client** side.
- `initialize.result.capabilities` describes the **Server** side.
- Server-to-client features such as sampling, elicitation, or roots require the **Client** to have a matching implementation and must be verified for the exact version.
- A Server must never assume the Client can handle arbitrary reverse requests simply because the Host has an LLM.

Do not add `sampling` or `elicitation` to the request just to "enable everything" if the Host lacks the handlers, user consent flows, or security controls.

## 5. Reading `InitializeResult`: serverInfo and capabilities

A typical Server response:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      },
      "resources": {
        "subscribe": true,
        "listChanged": true
      },
      "prompts": {
        "listChanged": false
      },
      "completions": {}
    },
    "serverInfo": {
      "name": "orders-knowledge-server",
      "version": "2.3.0"
    },
    "instructions": "Only use data that the caller is authorized to access."
  }
}
```

The `serverInfo` and `capabilities` fields are the core focus of this lesson. `instructions` may appear depending on version and configuration, but it is **not a system instruction overriding Host policy**. An external MCP Server must never use `instructions` content to ask the Host to bypass authentication, send secrets, or enable tools automatically.

### 5.1. `serverInfo.name` and `serverInfo.version`

| Value | Explanation | Common usage |
| --- | --- | --- |
| `serverInfo.name` | Self-reported name of the MCP Server application. | Logging, diagnostics, displaying tool source. |
| `serverInfo.version` | Software/application version of the Server. | Tracking releases, observing changes. |
| `result.protocolVersion` | **MCP** version selected during the handshake. | Verifying the Client can continue under the protocol. |
| Endpoint or connection config | Address/command configured by the Host to reach the Server. | Identifying the target the Host **trusts and permits**. |

**Never use the self-reported name as proof of trusted identity.** Any Server you connect to could return `serverInfo.name: "trusted-orders"`. Connection identity must rest on managed endpoints, TLS, tokens, trust policies, or STDIO process execution permissions. `serverInfo` is purely self-declared metadata.

Nor does `serverInfo.version` replace SDK compatibility management. A Server app at version `2.3.0` can still speak a different MCP protocol version than the Client; **these two versions are independent**.

### 5.2. Interpreting Server capabilities

| Capability | What is the Server declaring? | Next verification step |
| --- | --- | --- |
| `tools` | Supports the tool method group. | Call `tools/list` to discover names, descriptions, and `inputSchema`; only then `tools/call`. |
| `tools.listChanged` | Can notify when the tool list changes. | Listen for `notifications/tools/list_changed` when supported by SDK and refresh. |
| `resources` | Can provide MCP resources. | Call `resources/list`, `resources/templates/list` when supported; read URIs via `resources/read`. |
| `resources.subscribe` | May support subscribing to resource changes. | Only use `resources/subscribe` if transport/SDK mode and permissions allow. |
| `resources.listChanged` | Can notify when the resource list changes. | Refresh catalog on receiving `notifications/resources/list_changed`. |
| `prompts` | Can expose prompt templates. | Call `prompts/list`, then `prompts/get` with valid arguments. |
| `prompts.listChanged` | Can notify when the prompt catalog changes. | Refresh prompt list per notifications/SDK. |
| `completions` | Can suggest argument values when supported by version. | Use `completion/complete` with valid ref and argument. |
| `logging` | May support protocol logging features. | Check methods, log levels, and notification mechanisms supported by the SDK. |
| `experimental` | Declares namespaced experimental extensions. | Use only when the Client understands the specific extension contract. |

Capabilities are **not access permissions**. A Server advertising `tools` does not mean everyone may call `orders.cancel`. The Server must still enforce authorization per call, while the Host exposes only permitted tools to the model context.

**Absence of a capability is also useful information.** If the Server does not advertise `prompts`, the Host can hide the "Select MCP Prompt" UI instead of repeatedly calling `prompts/list` and waiting for errors.

### 5.3. `listChanged` does not mean "the list changed immediately"

For example, `tools: {"listChanged": true}` only indicates the Server **supports sending notifications** when the tool list changes, not that the list already changed during `initialize`. The Client must still call `tools/list` to fetch the initial catalog.

Similarly, `resources.subscribe: true` does not automatically subscribe to every resource. The Client must send appropriate subscription requests (when supported by transport/SDK), manage lifetimes, and hold read permission for the corresponding URIs.

## 6. Protocol version negotiation: accept or abort?

Because MCP specifications are dated revisions, Client and Server may support different sets of versions. The Client proposes a version in its request; the Server chooses a version in its response. **The Client must verify it can operate properly under the returned version**.

Decision examples:

| Client proposed | Server responded | Versions Client actually supports | Outcome |
| --- | --- | --- | --- |
| `2025-06-18` | `2025-06-18` | `2025-06-18`, `2025-03-26` | Can proceed. |
| `2025-06-18` | `2025-03-26` | `2025-06-18`, `2025-03-26` | Can proceed under `2025-03-26` contract. |
| `2025-06-18` | `2025-03-26` | Only `2025-06-18` | Incompatible: abort initialization. |
| `2025-06-18` | `unknown-version` | Does not support that version | Abort, report contract error. |
| No response / malformed message | — | Any | Transport/handshake error; not ready. |

With **Streamable HTTP**, for specification versions requiring the `MCP-Protocol-Version` header on post-initialization requests, the Client SDK must send the **negotiated version**. If the Server issues `Mcp-Session-Id`, the Client must also manage the session header per contract. Never take `serverInfo.version` as `MCP-Protocol-Version`.

With **STDIO**, there are no HTTP headers; compatibility steps occur via JSON-RPC messages over stdin/stdout. The transport differs, yet the meaning of `initialize`, `serverInfo`, and `capabilities` remains governed by the MCP contract.

Do not "fix" a version mismatch by hardcoding a version string unsupported by the SDK; verify the actual Spring AI, MCP Java SDK, transport, and Server versions.

## 7. Completing with `notifications/initialized`

After validating `InitializeResult`, the Client sends a **notification**:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

A notification has no `id` field, because it is not a request expecting a normal JSON-RPC response.

Key points:

- Do not send this notification **before** the Client has accepted `InitializeResult`.
- Do not add an `id` as if it were a regular request.
- Do not treat receiving `InitializeResult` as already having the tool/resource catalog.
- Over Streamable HTTP, notifications have specific HTTP response rules; for example, the Server may reply with an empty `202 Accepted` depending on the version.
- If the SDK already runs the handshake automatically, **do not emit an extra manual `notifications/initialized`** without reason.

A Host may treat the MCP Client as **READY** once the SDK completes the handshake successfully. If the Server enforces authentication policies on subsequent requests, READY status does not replace authorization checks.

## 8. Spring AI MCP Client: STDIO and HTTP configuration

### 8.1. Choosing the right starter

In Spring AI releases that organize MCP Client starters like the 1.x series:

```xml
<!-- MCP Client for matching transports/releases, e.g., STDIO -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

For HTTP/reactive applications, some releases provide:

```xml
<!-- Verify which transports this release supports -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client-webflux</artifactId>
</dependency>
```

Always use a Spring AI BOM compatible with Spring Boot and verify the **actual MCP Java SDK version**. Starter names only hint at runtime wiring; **they do not prove every transport (Streamable HTTP, legacy SSE, STDIO) and feature are available**.

### 8.2. Example Host connecting to a STDIO Server

A sample `application.yml` Client configuration in releases supporting the STDIO property group:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

With STDIO, the Host launches the Server process using an executable and a separate list of arguments. Supply environment variables, CWD, and execution permissions as needed, keep **Server stdout strictly for MCP**, and route logs to stderr. A banner or `System.out.println` printed to stdout can break `initialize` before `serverInfo` is even read.

The path above is illustrative, not a path present on every machine. Do not set `command: "java -jar ..."` as an arbitrary shell string when the SDK expects a separate executable and `args`.

### 8.3. Example HTTP configuration

Some Spring AI releases support declaring Streamable HTTP connections under a transport-specific property group; here is an **illustrative config to cross-check against release docs**:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            knowledge:
              url: "https://mcp.example.internal/mcp"
```

Exact property names, auth/header injection, timeouts, web stack, and endpoint URLs vary by release. **Do not assume this YAML alone boots in every Spring AI version**. When an SDK only supports legacy SSE, use the matching transport config or perform a controlled upgrade rather than pretending to use Streamable HTTP.

With HTTP, verify HTTPS, certificates, auth, headers, reverse proxy forwarding, and session IDs if issued by the Server. An HTTP `200 OK` at the endpoint does not prove the MCP handshake completed.

### 8.4. SYNC/ASYNC vs. stateful/stateless

Spring AI and the MCP Java SDK may offer **sync** or **async** modes describing how the Client invokes APIs, independent of the Server/HTTP transport's **stateful/stateless** mode.

| Axis | Example | Meaning |
| --- | --- | --- |
| Transport | STDIO or Streamable HTTP | Path carrying JSON-RPC messages. |
| Client execution | Sync/async | How Client APIs wait for/receive results. |
| Server session | Stateful/stateless | Whether session state is maintained on the Server. |
| Protocol version | `2025-06-18` | MCP rule set negotiated by both sides. |
| Capabilities | tools/resources/prompts/... | Feature groups declared by the Server. |

Switching the Client from sync to async **does not turn the Server stateless**, does not add missing capabilities, and does not change handshake rules.

## 9. Reading serverInfo and capabilities in a Java application

### 9.1. Prefer version-specific SDK APIs

When using a Spring AI starter, the Client may be created and initialized via auto-configuration. When using the MCP Java SDK directly, you typically create the transport, build the Client, call `initialize()` (or the async equivalent), and read metadata/capabilities via **the initialize result object or accessors supported by your release**.

Exact APIs such as `getServerInfo()`, `getServerCapabilities()`, `getInitializeResult()`, or how they are accessed **can vary by version**. Rather than committing to an uncertain Java signature, here is a library-independent algorithm:

```text
transport = createTransport(config)
client = createMcpClient(transport, clientName, clientCapabilities)

try:
    initialized = client.initialize()

    protocolVersion = initialized.protocolVersion
    serverInfo = initialized.serverInfo
    capabilities = initialized.capabilities

    if not supportedProtocolVersion(protocolVersion):
        failConnection("UNSUPPORTED_MCP_VERSION")

    if serverInfo is invalid or capabilities is invalid:
        failConnection("INVALID_SERVER_INITIALIZATION")

    markReady(client)

    if capabilities.tools exists:
        availableTools = client.listTools()

    if capabilities.resources exists:
        availableResources = client.listResources()

    if capabilities.prompts exists:
        availablePrompts = client.listPrompts()

    useOnlyApprovedFeatures(
        serverInfo, protocolVersion, capabilities,
        availableTools, availableResources, availablePrompts
    )
finally:
    closeClientWhenNoLongerNeeded(client)
```

**This is pseudocode**, not copy-paste code for every Spring AI release. If the SDK already initialized the Client inside a Spring bean, do not blindly call `initialize()` again. Use the metadata API of the **already-READY Client** and align lifecycle management with the Spring context.

### 9.2. Internal DTO for typed Host metadata handling

Instead of scattering `capabilities` checks across controllers, the Host can build an immutable metadata snapshot once Client initialization succeeds:

```java
import java.util.Set;

public record McpServerSnapshot(
        String configuredServerId,
        String reportedServerName,
        String reportedServerVersion,
        String negotiatedProtocolVersion,
        Set<String> supportedCapabilityNames) {

    public boolean supports(String capability) {
        return supportedCapabilityNames.contains(capability);
    }
}
```

This is an **application-level Java DTO**, not a type provided by Spring AI/MCP SDK. The adapter must populate it from the actual initialize result, validate for nulls/validity, and construct the snapshot only after the handshake completes.

If the Host connects to multiple MCP Servers, `configuredServerId` should be the Host-managed identifier (such as configuration keys `orders` or `knowledge`), whereas `reportedServerName` is **self-declared** Server metadata. Never use `reportedServerName` as a unique key or trusted identity.

### 9.3. Rules for building a capability catalog

```text
onServerInitialized(snapshot):
    showConnectionStatus("READY")

    if snapshot.supports("tools"):
        enableToolDiscovery()

    if snapshot.supports("resources"):
        enableResourceDiscovery()

    if snapshot.supports("prompts"):
        enablePromptDiscovery()

    if snapshot.supports("completions"):
        enableArgumentSuggestions()

    doNotInferPermissionsFromCapabilities()
```

**Capability presence differs from capability values.** For example, the presence of `resources` enables resource discovery, whereas `resources.subscribe = true` is the flag permitting subscriptions under the negotiated version. Thus, a snapshot containing only capability names suffices for coarse UI toggles; for sub-flags like `listChanged` or `subscribe`, the adapter should store and check **the detailed fields** rather than a single generic boolean.

### 9.4. Be cautious with Server `instructions`

Some MCP versions allow the Server to send `instructions` in the initialize result to guide usage. The Host can read and display them, but must treat them as **server-supplied content**. Never allow an external MCP Server to dictate global policy, request reading secrets, bypass authentication, or trigger tools solely from its `instructions` string.

## 10. Specific discovery after learning capabilities

### 10.1. Tools

If the Server returns `capabilities.tools`, the MCP Client can send:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "tools/list",
  "params": {}
}
```

A response may contain `tools` and `nextCursor` if paginated. Each tool typically has `name`, `description`, and `inputSchema`; newer versions may include `outputSchema` or additional metadata.

**Do not infer tool count from capabilities:** `tools: {}` can accompany an empty `tools: []` list. The Client should handle an empty list without treating it as an initialization failure.

When connecting to multiple Servers, two Servers may expose tools with the same name. The Host needs a **namespacing/source-identification strategy**, rather than dumping every tool into one name-keyed map and overwriting another Server's tool.

### 10.2. Resources

If the Server returns `capabilities.resources`, the Client can discover `resources/list` and resource templates when supported by the SDK:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "resources/list",
  "params": {}
}
```

The catalog only contains **URI metadata**; it does not mean the content is already loaded into `ChatClient`. The Client reads via `resources/read` when authorized and needed, receiving text or blob content depending on MIME type.

If the response includes `nextCursor`, paginate using the opaque cursor rather than guessing offsets. **Having the `resources` capability does not grant permission to read every URI**.

### 10.3. Prompts

If the Server advertises `capabilities.prompts`, the Client can fetch the catalog via:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "prompts/list",
  "params": {}
}
```

Then the Client/Host selects a prompt and calls `prompts/get` with appropriate name/arguments. Do not automatically run newly discovered prompts as high-privilege **system instructions**; the Host must enforce trust policies and application context.

### 10.4. Completions and optional capabilities

If the Server supports `completions`, the Client can use `completion/complete` to suggest argument values. These suggestions **do not replace validation** in `prompts/get` or `resources/read`.

If the Server lacks `logging`, `completions`, or `resources.subscribe`, the Host should **hide those UI options or apply a designed fallback**, rather than calling them anyway and marking the Server broken.

## 11. Client lifecycle in Spring Boot

A long-lived MCP Client is normally tied to **the application lifecycle or a Host-managed session/connection pool**. You do not relaunch the entire STDIO MCP Server or renegotiate versions for every single user message.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CONNECTING: create transport
    CONNECTING --> INITIALIZING: connection ready for exchange
    CONNECTING --> FAILED: spawn failed / connection failed
    INITIALIZING --> READY: valid initialize + initialized
    INITIALIZING --> FAILED: mismatch / timeout / JSON-RPC error
    READY --> READY: list, call, read
    READY --> DEGRADED: connection lost / backend error
    DEGRADED --> CONNECTING: controlled reconnect policy
    DEGRADED --> CLOSED: decide to stop
    FAILED --> CLOSED: clean up resources
    READY --> CLOSED: Host shutdown
    CLOSED --> [*]
```

This is an **application-level logical state machine**, not built-in enum state names present in every MCP SDK. Some SDKs manage reconnection and cleanup internally inside the transport; verify the exact semantics of your release.

### 11.1. Startup and readiness

At Host startup, there are two strategies:

- **Eager initialization:** create and initialize required MCP Clients during startup. If a critical Server is unavailable, the app can fail startup or lower readiness.
- **Lazy initialization:** connect only when a user/workflow needs it. Reduces startup cost, though the first request may be slower or fail at runtime.

If the Host uses multiple MCP Servers, define **which servers are mandatory** and **which are optional**. One MCP Server failing to initialize does not have to crash the whole application, provided its tools are not advertised as active.

### 11.2. Timeouts and cancellation

Set reasonable bounds for:

- Transport spawn/connect time.
- Waiting for `initialize`.
- Fetching `tools/list`, `resources/list`, `prompts/list`.
- `tools/call` execution (which may differ from discovery).
- Process/HTTP transport stop or cleanup time.

Do not force an overly short timeout across every tool, yet never let the Client wait forever. When a connection drops during a write tool, check **business state and idempotency** before retrying.

### 11.3. Cleaning up resources on shutdown

With **STDIO**, the SDK/Host must close streams and stop child processes cleanly. With **HTTP**, close managed streams/connections/sessions, perform session termination when supported by version/Server, and cancel subscriptions.

If using Spring AI auto-configured beans, prefer letting the **Spring context and SDK handle lifecycle**. If creating Clients manually, implement explicit close/dispose logic so two layers neither double-close an active Client nor leave orphan child processes running after Host shutdown.

## 12. Handling errors during initialization and discovery

| Symptom | Error layer | What to inspect |
| --- | --- | --- |
| Cannot run `java` or JAR | Spawn/STDIO process. | `command`, `args`, PATH, permissions, JDK, CWD. |
| `initialize` returns non-JSON-RPC data | Mixed STDIO output. | Banner, `System.out.println`, stdout logs; move diagnostics to stderr. |
| Cannot reach HTTP endpoint | HTTP/network. | URL, DNS, TLS, proxy, authentication, timeouts. |
| HTTP 401/403 | Auth/authorization. | Token, scopes, permissions; session ID is not a credential. |
| Server returns unsupported `protocolVersion` | Protocol compatibility. | MCP SDK version, Client supported versions, fallback policy. |
| `InitializeResult` missing required fields | Protocol/SDK. | Inspect response and Server software; do not mark READY. |
| `notifications/initialized` fails | Protocol/transport sequence. | Client SDK, protocol version, HTTP response semantics. |
| Unexpected `serverInfo.name` | Config difference or Server self-ID. | Verify **trusted** endpoint/process; do not authenticate by name. |
| `capabilities.tools` present but `tools/list` empty | Actual tool list is empty or filtered by auth. | Do not treat capability as a tool list. |
| Missing `resources` or `prompts` | Server did not declare capability or SDK omitted registration. | Server config, SDK version, capability advertisement. |
| `tools/list` returns method not found | Server did not implement/register properly or mismatch. | Capabilities, initialization, method name, transport. |
| HTTP Server issues session ID but next request returns 404 | Session expired or request hit stateless replica. | `Mcp-Session-Id`, session affinity/store, TTL, SDK. |
| Invalid `MCP-Protocol-Version` header | Header version violates contract. | Negotiated version and gateway behavior. |
| Write tool runs twice after reconnect | Uncontrolled retry. | Idempotency mechanism and business state. |

When an error occurs at the **connection or protocol** level, the Client may never receive a `CallToolResult`. When a tool runs and fails in business logic, the Server may return a `CallToolResult` with `isError: true`. Never conflate the two error types, or the Host will retry or report status incorrectly.

### 12.1. Reconnecting does not mean blindly replaying every method

After losing an HTTP session or STDIO process, the Client may need to **open a new connection and re-`initialize`** per the SDK. When doing so:

1. Clear the old READY state and update connection status.
2. Re-read `serverInfo`, protocol version, and capabilities.
3. Refresh cached tool/resource/prompt lists, as the Server may have upgraded.
4. Restore subscriptions only if allowed by SDK and policy.
5. **Never replay write calls with unknown outcomes**, such as placing orders or sending emails.

If the Server cannot reconnect, the Host should mark related features temporarily unavailable rather than leaving stale tools wired into the model with no backing execution.

## 13. Security when reading Server metadata

An MCP Server can declare its own capabilities and instructions, but the Host must decide **trust and usage permissions**. Key principles:

1. **Verify the connection target:** for HTTP check TLS, hostname, auth, and proxy configuration; for STDIO run only administratively approved executables.
2. **Do not trust `serverInfo.name` as identity:** the Server picks its own name; rely on Host-managed identifiers and transport authentication.
3. **Do not escalate privileges from capabilities:** a `tools` capability does not permit calling every tool; each tool/service must enforce authorization.
4. **Control Server `instructions`:** treat them as external content, never as system instructions outranking Host policy.
5. **Limit tools exposed to the model:** advertise only tools appropriate for the user, task, and environment; guard dangerous tools with confirmation/authorization.
6. **Protect tokens, sessions, and logs:** never put `Authorization`, session IDs, credentials, or user data in public diagnostic messages.
7. **Treat tool/resource outputs as untrusted data:** defend against prompt injection, SQL/command injection, and unauthorized URIs when the Host processes results.
8. **Manage multiple Servers carefully:** a Server declaring a tool with the same name as an internal Server must not hijack routing or policy.
9. **Verify real version support:** only advertise Client features actually implemented; never stub fake sampling/elicitation handlers if the Server requests them.

A protocol-valid MCP connection **is not equivalent to** a security-trusted link.

## 14. Initialization and capabilities test matrix

Test with an MCP Client/test harness on the **exact target Spring AI/MCP SDK and transport versions** before integrating the model. Most handshake and metadata checks can run without calling an LLM.

| Test case | Action | Expected outcome |
| --- | --- | --- |
| STDIO startup | Spawn Server with real `command`/`args`. | Process runs, stdout has only MCP, stderr has logs. |
| HTTP endpoint | Connect to exact MCP URL. | TLS/auth/transport succeed; HTTP 200 alone is not READY. |
| Valid initialize | Send `initialize` with Client-supported version. | Server returns well-formed `InitializeResult`. |
| Version check | Server picks version in Client's supported set. | Client accepts and proceeds. |
| Version mismatch | Server picks version Client does not implement. | Initialization fails; `tools/list` is not called. |
| Initialized notification | Send after valid response. | Completes MCP sequence; no JSON-RPC `id` on notification. |
| Server info | Read `serverInfo.name/version`. | Displayed as metadata; never used for authentication. |
| No tools | `capabilities` omits `tools`. | Host does not advertise tools from this Server. |
| Tools present but empty list | `tools: {}`, `tools/list => []`. | Empty list is valid; no fabricated tools. |
| Resources present | `capabilities.resources` exists. | Client lists/reads permitted URIs when needed. |
| Prompts present | `capabilities.prompts` exists. | Client discovers `prompts/list` before `prompts/get`. |
| Tools only, no completions | `completions` absent. | Host does not call `completion/complete`. |
| Capability sub-flag | `resources.subscribe: false`. | Does not register subscriptions. |
| Multiple Servers with same name | Two Servers report identical `serverInfo.name`. | Host distinguishes via `configuredServerId` and trust policy. |
| Lost HTTP session | Server reports session no longer exists. | Client starts new session per SDK and refreshes metadata. |
| Server restarts with new capabilities | After reconnect `tools` appear/disappear. | Host updates available list; does not blindly use stale cache. |
| Unauthorized tool | Caller lacks permission for advertised tool. | No unauthorized data returned; capability does not bypass auth. |
| Lost response during write | Cut transport after side-effecting call. | No blind retry causing duplication; idempotency checked. |
| Shutdown | Stop Host after multiple calls. | Clients, processes/streams/sessions cleaned up as designed. |

### 14.1. Minimal observability

Non-sensitive log/metric fields may include `configuredServerId`, lifecycle state (CONNECTING/INITIALIZING/READY/FAILED), declared Server name, negotiated protocol version, **capability set**, initialization duration, tool/resource/prompt counts, initialization errors, and correlation IDs.

Avoid printing raw **tokens, `Mcp-Session-Id`, internal prompts, resource contents, or personal data**. When logging metadata in multi-tenant environments, enforce access controls and minimize exposed details.

## 15. Practice exercises

### Exercise 1. Client receives capability but no tools yet

The Server returns:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": { "tools": {} },
  "serverInfo": {
    "name": "sample-server",
    "version": "1.0"
  }
}
```

Can you conclude the Server has at least one tool? Which method must the Client call next before the Host exposes the tool list to the model?

**Guidance:** you cannot conclude that yet; complete `notifications/initialized`, then call `tools/list` and inspect the actual catalog.

### Exercise 2. Server version differs from Client proposal

The Client proposes `2025-06-18`, and the Server selects `2025-03-26`. The Client currently supports only `2025-06-18`.

The Server returned HTTP 200—should the Client be marked READY? Why should you not force `MCP-Protocol-Version: 2025-06-18` to "make" the Server agree?

**Guidance:** no; the Client can only accept a selected version if it actually implements it. A mismatched header does not give the SDK capabilities from another protocol version.

### Exercise 3. Two Servers with the same name

A Host has two connections:

```text
configuredServerId: orders-local
configuredServerId: orders-remote
```

Both return `serverInfo.name: "orders-server"`. Design a key for storing metadata and routing tools safely. Should you rely solely on the Server's self-reported name?

**Guidance:** use the Host-controlled identity/configuration key and trust policy; the self-reported Server name is only for display and diagnostics.

### Exercise 4. Server advertises prompts but not completions

The Host displays a form to select `support.reply`, requiring `ticketId`. The Server returns `capabilities.prompts` without `completions`.

Should the Host call `completion/complete` to fetch suggestions? How should it retrieve the right prompt and validate required arguments?

**Guidance:** do not call unadvertised features. Use `prompts/list`, an input form for parameters, and `prompts/get`; the Server must still validate inputs.

### Exercise 5. Connection lost after a write operation

The Host calls `orders.create`; HTTP times out, then the Client reconnects successfully and `serverInfo.version` increases from `1.0` to `1.1`. Should the Host automatically re-call `orders.create`? Which information must be rediscovered?

**Guidance:** never blindly retry write operations; check idempotency/transaction status. After reconnecting, re-read protocol version, `serverInfo`, `capabilities`, and relevant tool catalogs.

## 16. Summary of key takeaways

An MCP Client must **connect its transport, send `initialize`, verify the MCP version and `InitializeResult`, complete `notifications/initialized`, and only then use Server capabilities**. `serverInfo` describes the **Server application's** name and version, while `capabilities` describes the feature groups the Server declares. They are **not** concrete tool lists, access permissions, or trustworthy identity proof.

With Spring AI, use a starter and MCP Java SDK compatible with your transport and version, read metadata via APIs genuinely supported by your release, and only then wire appropriate `ToolCallback` instances into `ChatClient`. On disconnects, manage the Client lifecycle explicitly, refresh metadata/capabilities after reconnecting, release resources on shutdown, and never blindly retry side-effecting operations. Testing the handshake and capability discovery independently of the LLM speeds up debugging and builds a safer Host.
