# Building a Supported Capabilities Matrix for Each Transport

In **SPRING_AI_MCP**, an application can use Spring AI to connect tools, resources, and prompts through the **Model Context Protocol (MCP)**. When deploying an MCP Server and MCP Client, choosing **STDIO**, **Streamable HTTP**, or **legacy HTTP+SSE** directly affects startup, connection maintenance, message transmission, and security. However, a common misconception is assuming "transport X supports tools but not prompts" or "picking WebFlux gives you every capability automatically."

To make sound choices, build a **multi-dimensional matrix**: capabilities defined by MCP, capabilities a transport can carry, capabilities **actually advertised by Server and Client**, and capabilities implemented by your **MCP Java SDK and Spring AI Starter version**. This lesson belongs to the **Choosing Transports and Execution Models** chapter and builds a verification matrix you can use during design, `ChatClient` integration, authorization setup, and failure testing.

## 1. Distinguish Protocol Capabilities from Transport Properties

A **Capability** in MCP is the set of features an endpoint declares support for during session initialization—for example, a Server advertising `tools`, `resources`, and `prompts`, while a Client may advertise `sampling` or `roots`. Specific methods and notifications depend on the negotiated capabilities and protocol version.

A **Transport** is the mechanism carrying MCP messages between Client and Server. It answers "how do messages travel," whereas capabilities answer "which operations are available in this session."

```mermaid
flowchart TB
    A["MCP application logic<br/>Tools · Resources · Prompts<br/>Sampling · Roots · ..."] --> B["MCP protocol<br/>JSON-RPC · Initialize · Capabilities"]
    B --> C{"Choose transport"}
    C --> D["STDIO<br/>stdin/stdout"]
    C --> E["Streamable HTTP<br/>HTTP request/response<br/>and SSE when applicable"]
    C --> F["Legacy HTTP+SSE<br/>SSE + POST"]
    D --> G["MCP peer"]
    E --> G
    F --> G
    H["SDK version, Starter,<br/>config, and permissions"] -.-> A
    H -.-> E
```

For instance, the same `lookup_order_status` tool can be exposed via a STDIO or HTTP server. As long as both session setups support `tools`, the Client can still invoke `tools/list` and `tools/call`. What changes are **message delivery**, startup procedures, endpoint configuration, and transport error handling.

Conversely, an HTTP server declaring only `tools` will not magically support `resources/list` merely because HTTP carries JSON. You must **register resource handlers**, advertise the capability, and verify how the Client consumes those resources.

### Four Questions to Answer Before Marking "Supported"

1. **Protocol:** is the method or notification specified in the negotiated MCP version?
2. **Server:** does the Server declare the capability and register the matching handler?
3. **Client:** does the Client support and configure that feature, and do access permissions allow it?
4. **Transport and implementation:** can the channel, session, response stream, SDK, and Starter transmit and map the required message form?

If any answer is "unknown," mark it **UNVERIFIED** in your matrix. Never infer support from a starter name or merely from an HTTP `200` status.

## 2. Matrix Marking Conventions

This lesson uses labels you can adopt directly in project checklists:

| Label | Meaning | How to Verify |
| --- | --- | --- |
| **YES*** | The MCP transport can carry that operation when both sides implement it compatibly; does not guarantee the feature is enabled | Inspect capabilities, methods, and runtime test results |
| **CONDITIONAL** | Requires additional conditions on sessions, streams, optional features, or SDK support | Check capabilities, stream/lifecycle behavior, and tests |
| **NOT BY DEFAULT** | The transport does not inherently supply the feature or guarantee | Verify supplementary design and operational policies |
| **LEGACY** | Appropriate only when interoperating with older MCP systems using the legacy transport | Check version/endpoints; plan migration |
| **UNVERIFIED** | Lacks empirical evidence for the specific Client/Server combination | Add an evidence-backed test |

A capability may exist at the **protocol level** yet be denied by **authorization**. Therefore, separate the access-control column from technical support; "Client can call it" and "user is permitted to call it" are two different statements.

## 3. Overview of the Three Transports for the Matrix

### 3.1. STDIO: Client and Server Bound to Process Lifecycle

With **STDIO**, the host typically launches the MCP Server as a subprocess and exchanges JSON-RPC messages over that process's `stdin` and `stdout`.

```mermaid
sequenceDiagram
    participant H as Host / MCP Client
    participant P as MCP Server process
    H->>P: Spawn process
    H->>P: JSON-RPC initialize (stdin)
    P-->>H: initialize result (stdout)
    H->>P: notifications/initialized
    H->>P: tools/list, tools/call
    P-->>H: JSON-RPC response
    Note over P: Application logs go to stderr
```

**Strengths:** fits locally executed tools; minimal HTTP infrastructure; bidirectional messaging via process pipes. **Operational constraints:** the host must manage process lifecycle, executable paths, environment variables, and process permissions. Writing ordinary logs to `stdout` breaks the protocol; use `stderr`.

STDIO **needs no HTTP endpoint**, so HTTP status codes, reverse proxies, CORS, and HTTP bearer tokens do not apply directly to this link. Instead, OS permissions and how the host grants process privileges become critical.

### 3.2. Streamable HTTP: Request/Response and Situational Streaming

**Streamable HTTP** carries MCP messages over HTTP. The Client sends messages via POST requests; appropriate responses may be JSON or an SSE stream depending on request type and Server behavior. In supporting versions, the Client may also issue GET to open a message-receiving stream if the Server provides that capability. Never assume GET is always available or every response is SSE.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as HTTP MCP Server
    C->>S: POST /mcp (initialize)
    S-->>C: JSON or SSE per contract
    C->>S: POST /mcp (tools/list)
    S-->>C: JSON-RPC response
    C->>S: POST /mcp (tools/call)
    S-->>C: JSON or SSE response
    opt Server supports GET stream
        C->>S: GET /mcp (SSE)
        S-->>C: SSE messages per session/capabilities
    end
```

For HTTP, specify endpoints, sessions, methods, `Content-Type`, `Accept`, and related headers/IDs according to the **exact protocol version**. A Server may use session IDs; do not assume every Server maintains identical session state. When placing proxies in front, verify timeouts, stream buffering, long-lived connections, and authentication.

### 3.3. Legacy HTTP+SSE: Compatibility Option

In older MCP implementations, **HTTP+SSE** used an SSE stream for Server-to-Client messages and a separate POST path for Client-to-Server messages. That structure differs from Streamable HTTP. Just because a legacy Server uses HTTP **does not** mean a modern Streamable HTTP Client can connect simply by swapping the URL.

In your architecture matrix, mark HTTP+SSE as **LEGACY**, documenting exact URLs, message-endpoint discovery, and SDK versions. Keep it only for interoperating with legacy Servers/Clients; when migrating to Streamable HTTP, re-test initialization, sessions, and capabilities.

## 4. Matrix A — Functional MCP Capabilities

The matrix below answers: **in principle, which MCP features can travel across each transport?** The **YES*** label means *capable at the protocol level when both sides support and configure it properly*, not that the starter auto-creates handlers for you.

| MCP Capability / Operation | STDIO | Streamable HTTP | Legacy HTTP+SSE | Condition to Verify |
| --- | --- | --- | --- | --- |
| **Session initialization** (`initialize`, `notifications/initialized`) | YES* | YES* | LEGACY | Both sides negotiate a compatible version; matching transport |
| **List tools** (`tools/list`) | YES* | YES* | LEGACY | Server advertises `tools` and registers listing handler |
| **Call tool** (`tools/call`) | YES* | YES* | LEGACY | Tool has valid name/schema; Client is authorized to call it |
| **List resources** (`resources/list`) | YES* | YES* | LEGACY | Server advertises `resources` capability |
| **Read resource** (`resources/read`) | YES* | YES* | LEGACY | URI exists and Server grants access |
| **Resource templates** (`resources/templates/list`) | YES* | YES* | LEGACY | Server implements the method in a supported version |
| **List prompts** (`prompts/list`) | YES* | YES* | LEGACY | Server advertises `prompts` capability |
| **Get prompt** (`prompts/get`) | YES* | YES* | LEGACY | Valid prompt name and arguments |
| **Completion API** (when version supports) | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | Server supports method; compatible SDK version |
| **Set log level / receive logging** | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | `logging` advertised; notifications delivered |
| **List changed notifications** (tools/resources/prompts) | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | `listChanged` supported; Client receives notifications |
| **Resource subscribe / updates** | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | Server supports `subscribe`; notification stream works |
| **Progress / cancellation** (when in contract) | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | Requests/notifications correlated; check streams and timeouts |
| **Server-initiated sampling via Client** | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | **Client** advertises `sampling`; request-flow constraints met |
| **Client-provided roots** | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | **Client** advertises `roots`; Server does not assume file scope |
| **Elicitation** (when version supports) | CONDITIONAL | CONDITIONAL | LEGACY, CONDITIONAL | Client supports it; interaction flow and user permissions fit |

**Technical takeaway from Matrix A:** **tools, resources, and prompts are protocol features, not three "exclusive features" belonging to three different transports**. For features involving Server-to-Client messages outside a single response, the critical factor is bidirectional message support and transport/session lifecycle—especially over HTTP.

Features such as sampling and elicitation must be governed by protocol version as well as Client capabilities and host policies. They may be permitted only within the context of an active related request; never assume a Server can fire arbitrary requests at any moment merely because HTTP supports SSE.

### Three Misinterpretations to Avoid

1. **"Streamable HTTP always supports subscribe because it has SSE."** Not enough: the Server must advertise the capability, implement notifications, and the transport/Client must sustain a receiving channel.
2. **"STDIO doesn't support prompts/resources because it runs locally."** Fundamentally false: if the Server registers handlers and the Client supports the methods, those messages flow over STDIO just fine.
3. **"A starter named MCP Server means every MCP method is already implemented."** False: starters provide auto-configuration; whether capabilities are exposed still depends on beans, SDK, version, and configuration.

## 5. Matrix B — Transport and Execution Model Properties

This matrix differs from Matrix A: it describes **delivery, operational, deployment, and security properties**. These are the practical differences that drive transport selection.

| Technical Criterion | STDIO | Streamable HTTP | Legacy HTTP+SSE |
| --- | --- | --- | --- |
| Where Server runs | Typically a local host-managed subprocess | Can run on localhost or across a network | Typically a legacy HTTP service |
| Client send direction | Write to Server `stdin` | HTTP POST to MCP endpoint | POST to legacy message endpoint |
| Server response direction | `stdout` | HTTP JSON response or SSE per contract | SSE stream |
| Async server notifications | Possible over process pipe when app supports it | **Depends on SSE support, sessions, and send rules** | Depends on SSE connection and legacy session |
| Network connection | Not required | Yes | Yes |
| HTTP transport auth | Not directly applicable | Integrates with HTTP auth mechanisms; requires proper policy | Depends on legacy setup |
| Process management | Client/host manages subprocess | Server managed by deployment runtime | Similar to HTTP services |
| Session management | Tied to process pipe lifetime | Per Server contract/config; may use session ID | Per legacy Client/Server implementation |
| Proxies, TLS, load balancing | Not applicable on STDIO pipe | Essential over networks, especially for streaming | Essential per legacy HTTP architecture |
| Long-lived connections / streams | Tied to live process | Depends on SSE/GET/POST; not every request is long-lived | Typically holds SSE open |
| Retry on interruption | Host respawns/reconnects; must consider side effects | Retry and re-establish session per contract; guard side effects | Per legacy reconnect behavior |
| Stream resumption / resume | Not available by default | Resume mechanism possible if supported by version/Server; must test | Never assume compatible resumption |
| Failure observability | Exit codes, EOF, `stderr`, framing | HTTP status, headers, JSON-RPC body, stream events | HTTP status, SSE/POST logs, and lifecycle |
| Serving many independent clients | Usually separate process/session per host | Fits shared networked services | Only while legacy systems remain dependent |
| Green-field posture | Strong for local tools | Usually best for networked services | Only for integrating/migrating legacy systems |

Both a Spring MVC Server and a WebFlux Server can implement **Streamable HTTP**, depending on starter support. **WebMVC and WebFlux are Java web framework models, not two MCP capability sets**. Likewise, Java SDK `Sync`/`Async` describes how the API is consumed, not whether tools or prompts exist.

### Stateful and Stateless Are Not Synonyms for HTTP or STDIO

In HTTP applications, a Server may retain MCP sessions or run with minimal session state; its ability to send notifications, handle subscriptions, serve multiple requests, and recover sessions depends on that choice. Check properties and behavior **of your exact Starter version**.

- **Stateful:** can correlate notifications, progress, and context by session; brings session timeouts, load balancing, and cleanup concerns.
- **Stateless:** simplifies independent requests, though session/stream-dependent interactions may be constrained or require an alternate design.
- **STDIO:** usually has a session bound to process lifetime, yet business logic can still be stateful or stateless; these are two distinct concepts.

Never conclude "supports sampling = true" just because a Server is configured as stateful; the Client must advertise the capability and both sides must handle the associated requests.

## 6. Matrix C — Practical Support in Spring AI and MCP Java SDK

Matrix A covers the **protocol**, while a Spring AI project must also verify **implementation support**. Selecting compatible SDK and Starter artifacts is separate from a transport's theoretical capabilities.

| Deployment Need | Common Component | What to Verify Before Marking PASS |
| --- | --- | --- |
| STDIO MCP Server | `spring-ai-starter-mcp-server` and MCP Java SDK Server | Server genuinely runs STDIO, never pollutes `stdout`, initializes and lists tools properly |
| MVC HTTP MCP Server | `spring-ai-starter-mcp-server-webmvc` | Actual transport/endpoint for the version; initialize and tool calls over HTTP |
| WebFlux HTTP MCP Server | `spring-ai-starter-mcp-server-webflux` | Supported transport; real streaming and lifecycle behavior |
| Basic / STDIO MCP Client | `spring-ai-starter-mcp-client` | Transport types and connection properties supported by your current version |
| HTTP / Reactive MCP Client | `spring-ai-starter-mcp-client-webflux` | Connects to the right HTTP transport, endpoint, and response modes |
| Tool calling in Spring AI | `ChatClient` + `ToolCallbackProvider` / MCP adapter | Tools from MCP Client actually register on `ChatClient`; model supports tool calling |
| Resources & prompts | MCP Client APIs and application code | Explicit `resources/read` and `prompts/get` code; retrieved content is sanitized/controlled |
| Notifications / advanced capabilities | MCP Java SDK Client/Server + transport provider | APIs, handlers, notification listeners, and access policies exist on locked version |

**Version note:** artifact names and configuration properties vary across Spring AI lines. Use your project's BOM and compatibility matrix to lock Spring Boot, Spring AI, and MCP Java SDK together. Often the SDK version arrives transitively through the Starter. Upgrading a single dependency independently can alter transport support or error mapping without renaming a single tool.

**Never** equate a `@Tool` annotation or a `ToolCallbackProvider` bean with the Server having exposed the tool over MCP. Only direct `tools/list` and `tools/call` results prove the publication and execution path works.

### STDIO Client Configuration Example

The YAML below illustrates the typical connection shape for supporting Client Starters:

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
                - -jar
                - /opt/lab/orders-mcp-server.jar
```

This configuration works only if **the Server JAR actually supports STDIO**. A Server exposing only a WebMVC HTTP endpoint does not turn into a STDIO Server simply because you run it with `java -jar`. To use HTTP, configure the Client transport and connection properties **per your active version's reference docs**, using the exact endpoint URL.

## 7. Building a Capability Matrix for a Specific Connection

Suppose a system has two MCP Servers:

- **Orders Local:** order-reading tools running over STDIO in development.
- **Orders Gateway:** an order-management service running Streamable HTTP on an internal network.

Both aim to provide `tools`, `resources`, and `prompts`. Still, do not mark all three PASS merely because the startup command succeeded. Observe actual behavior.

### Step 1 — Record Session and Deployment Metadata

```yaml
connection:
  id: orders-gateway
  service: orders-mcp
  transport: streamable-http
  deployment: internal-http
  endpoint: https://orders-mcp.example.internal/mcp
  springAiVersion: "<project-version>"
  mcpJavaSdkVersion: "<project-version>"
  negotiatedProtocolVersion: "<actual-initialize-value>"
  authMode: "token-and-business-authorization"
```

This is an **architecture audit template**, not a working Spring AI `application.yml`; never paste these keys as auto-configuration properties. When filling out real records, never store tokens or secrets in the sheet.

### Step 2 — Run Initialize and Inspect Capabilities

Example Server capabilities returned in an `initialize` result:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {"listChanged": true},
      "resources": {
        "subscribe": true,
        "listChanged": true
      },
      "prompts": {"listChanged": false},
      "logging": {}
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
```

This payload is **an example only** of an initialize response in a compatible protocol version, not live output from a server executed in this lesson. The real version must be whatever Client and Server actually negotiate/permit, and the listed capabilities must correspond to implemented handlers.

From the sample payload you can read:

- The Server declares support for tools, resources, prompts, and logging.
- `tools.listChanged=true` means the Server advertises notifications when the tool list changes; test the notification path before marking PASS.
- `resources.subscribe=true` means the Server advertises subscription support; **it does not yet prove** a specific resource URI allows subscribing or that HTTP streaming delivers updates.
- `prompts.listChanged=false` does not mean `prompts/get` is unusable; it simply reports the state of **an optional notification feature**.

The Client also sends its own `capabilities` during initialize. For example, a Client may support `roots` or `sampling`; the Server must not assume every Client supports them. **A complete matrix records both capability sets.**

### Step 3 — Verify Specific Operations

After initialize, query directly from the MCP Client without involving the model:

1. `tools/list`: is `lookup_order_status` named correctly and is its input schema accurate?
2. `tools/call`: does calling with `orderId="A-1001"` return the expected fixture?
3. `resources/list`: does the Server return the expected resource URIs? Does `resources/read` enforce tenant permissions?
4. `prompts/list` and `prompts/get`: are prompt names, arguments, and contents accurate?
5. If `listChanged`, `subscribe`, logging, or progress exist: trigger a controlled event and verify the Client actually receives the message.
6. If `sampling`/`elicitation`/`roots` exist: verify Client support and authorization policy; test cases permitted only for related requests and matching versions.

For applications using `ChatClient`, verify next that tools register as `ToolCallback` instances and that **the model actually invokes tools**. A passing `tools/list` does not prove the model will pick the tool. Resources and prompts are usually fetched explicitly by application code; never assume they automatically become `ToolCallback` entries.

### Step 4 — Record Evidence-Backed Matrix Results

A sample audit table separating **transport** from **empirical verification**:

| Capability | Orders Local (STDIO) | Orders Gateway (Streamable HTTP) | Evidence Required for PASS |
| --- | --- | --- | --- |
| Initialize | UNVERIFIED | UNVERIFIED | `initialize` returns a compatible version |
| Tools list | UNVERIFIED | UNVERIFIED | `tools/list` includes tools and schemas |
| Tools call | UNVERIFIED | UNVERIFIED | `tools/call` returns expected fixture |
| Resources list/read | UNVERIFIED | UNVERIFIED | URI and content pass authorization checks |
| Prompts list/get | UNVERIFIED | UNVERIFIED | Prompt returns accurate content and arguments |
| ListChanged notification | UNVERIFIED | UNVERIFIED | Client receives list-changed events |
| Resource subscribe | UNVERIFIED | UNVERIFIED | Client receives valid update events |
| Logging/progress | UNVERIFIED | UNVERIFIED | Expected notification types observed |
| Sampling/roots/elicitation | UNVERIFIED | UNVERIFIED | Client + Server coordinate per capability |
| Tenant authorization | UNVERIFIED | UNVERIFIED | Users from other tenants cannot read data |
| Tool integration with ChatClient | UNVERIFIED | UNVERIFIED | Trace confirms tool callback and chat output |

Cells start as **UNVERIFIED** intentionally because this lesson has not executed those two servers. In a real lab report, update each cell to **PASS**, **FAIL**, or **N/A** (when out of scope) with links to logs, traces, or test case IDs. If a Server does not expose `resources`, record **N/A — not implemented** rather than blaming STDIO or HTTP.

## 8. Matrix D — Security and Host Policy Constraints

MCP gives the model structured access to tools, yet **it never replaces authentication, authorization, and side-effect controls**. A capability only states that a class of call exists; it never decides which user may read an order, mutate data, or access a resource.

| Control | STDIO | Streamable HTTP | Mandatory Verification |
| --- | --- | --- | --- |
| Server operator identity | Verify executable, install source, and process permissions | Verify hostname/TLS, service/gateway, and credentials | Connects only to authorized Servers |
| End-user identity | Host passes controlled context; never trust model-supplied arguments | AuthN/AuthZ per request/session and business context | Never use prompt-supplied `tenantId` for access decisions |
| Tool invocation permission | Enforced at host and Server handlers | Enforced at host and Server handlers | Users lacking `tickets:write` cannot create tickets |
| Resource/prompt read permission | Filtered at Server by scope/tenant | Filtered at Server by scope/tenant | Cross-tenant URIs are rejected |
| Write action limits | Confirmation, idempotency, timeouts | Confirmation, idempotency, timeouts | Retries never duplicate side effects |
| Secrets in configuration | Restrict env vars and subprocess privileges | Protect tokens, headers, TLS, and logs | Zero key leakage via `stdout`, SSE, or traces |
| Untrusted data sources | Tool results/resources may embed malicious instructions | Same risk | Host never treats tool content as system instructions |
| Endpoint / boundary controls | Restrict executable paths and filesystem scope | Restrict endpoints, origins, proxies, and sessions | No access outside explicit policy |

When a STDIO Server runs under the user's or host process's OS privileges, filesystem access can be broad. Over HTTP, beyond business authorization, you also need transport authentication and endpoint protection against unintended callers. **Never** use transport choice alone as justification to skip a security control.

## 9. Matrix E — Failures and Behavior When Delivering Capabilities

Because many teams mistake connectivity errors for tool errors, your capability table should document **observable failure modes** across all three layers.

| Test | STDIO | Streamable HTTP | What It Proves |
| --- | --- | --- | --- |
| Server fails to start / unreachable | Bad executable, dead process, EOF | DNS/TLS/connect timeout, proxy 502/503 | Transport failure; cannot conclude method/tool support yet |
| Invalid MCP request | May receive JSON-RPC `error` on stdout if Server stays up | May receive JSON-RPC `error` in valid HTTP response | Protocol error; inspect `error.code` |
| Controlled tool failure | `tools/call` returns `result.isError=true` | Equivalent MCP result over HTTP | Tool execution error result; transport itself still works |
| Notification never arrives | Check handler, listener, lifecycle order, and process | Check stream, session, proxy buffering, and listener | Async feature not yet proven PASS |
| Client mismatches transport/version | Fails initialize or mismatches message framing | Wrong endpoint/HTTP mode/version/session | Compatibility error; adjust Client/Server |
| Timeout after write tool | Process may disconnect after writing | Response/stream may drop after writing | Never auto-retry before verifying side effects |
| Tool listed, yet ChatClient skips it | Inspect ToolCallback, model, and policy | Inspect the same | AI integration issue, not automatically a transport bug |

Decision flow for handling a `tools/call` response:

```mermaid
flowchart TD
    A["Invoke tools/call"] --> B{"Received valid<br/>MCP response?"}
    B -->|No| C["Check transport,<br/>session, timeout, process"]
    B -->|Yes| D{"Has JSON-RPC<br/>error field?"}
    D -->|Yes| E["Protocol/contract error<br/>Inspect error.code"]
    D -->|No| F{"Is result.isError<br/>true?"}
    F -->|Yes| G["Tool execution error<br/>Apply business policy"]
    F -->|No| H["Normal tool result<br/>Validate data"]
```

Never mark `tools/call` as PASS simply because the HTTP request returned 200. Confirm the Server returned a contract-compliant response with valid business output.

## 10. Transport Selection Matrix by Deployment Scenario

Lock in the transport based on infrastructure needs, Server lifecycle, and how capabilities are consumed, then **run capability tests** against the real SDK stack.

| Scenario | Reasonable Starting Choice | Rationale | Priority Test |
| --- | --- | --- | --- |
| IDE/desktop running local host-launched tools | STDIO | Natural fit for local subprocesses and tool control | Executable path, stderr/stdout, initialize, process permissions |
| Multiple Spring AI apps sharing business services | Streamable HTTP | Shared network endpoint, clean service integration and HTTP auth | initialize, auth, tenant rights, timeouts, proxy streaming |
| Existing internal server on Spring MVC | Streamable HTTP with version-matched WebMVC starter | Leverages active MVC infrastructure | Endpoint, request/response, real capabilities |
| Reactive app with high connection/stream concurrency | Streamable HTTP with version-matched WebFlux starter | Fits reactive stack when truly needed | Backpressure, connection lifecycle, SSE, timeouts |
| Client compatible only with legacy MCP Server | Legacy HTTP+SSE during transition window | Preserves existing integration | Legacy endpoints, version, auth, migration plan |
| Write tools risking duplicate execution | STDIO or HTTP per topology | Transport does not provide idempotency automatically | Permissions, confirmation, idempotency, post-write timeout |
| Continuous resource updates required | STDIO or streaming-capable HTTP | Driven by subscribe/notification capability and lifecycle | Subscribe, event delivery, reconnect, state sync |

For example, a customer support chatbot deployed on Kubernetes will generally find Streamable HTTP far more practical for an internal order MCP Server. Yet if that Server only speaks legacy HTTP+SSE, you must either use a compatible Client or upgrade the Server first; never assume a modern HTTP starter auto-detects and downgrades transports.

## 11. Per-Transport Capability Testing Checklist

The suite below can be run via a dedicated MCP Client or integration tests using the MCP Java SDK. **No LLM calls are needed** to test the protocol: run `ChatClient` tests only after direct protocol tests pass.

| Test ID | Action | Passing Criterion |
| --- | --- | --- |
| `TR-01` | Boot Server on target transport, establish channel | Can exchange valid MCP messages |
| `VER-01` | `initialize`; check `protocolVersion` and both sides' capabilities | Session initializes; actual negotiated version recorded |
| `CAP-01` | Inspect `capabilities` on both sides | Advertised capabilities recorded |
| `TOOL-01` | Call `tools/list` | Tool names and JSON schemas match expectations |
| `TOOL-02` | Call `tools/call` with valid inputs | Accurate tool result and permissions enforced |
| `RES-01` | Call `resources/list`, `resources/read` when Server exposes resources | Valid URIs and authorized content |
| `PROMPT-01` | Call `prompts/list`, `prompts/get` when Server exposes prompts | Accurate prompts and arguments |
| `NOTIF-01` | If Server advertises `listChanged`, trigger a list change | Client receives matching notification |
| `SUB-01` | If Server advertises `subscribe`, subscribe to URI and mutate data | Client receives update; subscription cleans up |
| `STREAM-01` | For streaming HTTP, test long responses/notifications | Proxy/Client does not prematurely cut or buffer stream |
| `ERR-01` | Send invalid method or params | JSON-RPC error received and classified properly |
| `ERR-02` | Have tool return `isError=true` | Tool error distinguished from protocol and transport failures |
| `ERR-03` | Kill STDIO process or sever HTTP mid-request | Client reports clear error without hanging forever |
| `SEC-01` | Use an unauthorized principal | Tool/resource denied per policy |
| `CHAT-01` | Wire MCP tools into Spring AI `ChatClient` and ask sample query | Trace confirms model/tool callback invoked live MCP |
| `REC-01` | Re-initialize Client/Server after interruption | Connection recovers without duplicate side effects |

Run `NOTIF-01` and `SUB-01` strictly according to your Server and version capabilities. If your project does not require subscriptions, mark them **N/A** with rationale rather than treating N/A as a transport flaw. Conversely, if live resource updates are required, missing `subscribe` support is a real functional gap even when `tools/call` passes.

### Reusable Audit Sheet Across Connections

```markdown
# Capability Matrix — MCP connection audit

Connection ID:
Client version / SDK:
Server version / SDK:
Transport:
Endpoint or process command:
Negotiated MCP protocolVersion:
Server capabilities:
Client capabilities:
Auth mechanism:

| Capability | Required? | Advertised? | Tested? | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- | --- | --- |
| tools/list | Yes | | | | |
| tools/call | Yes | | | | |
| resources/list + read | Depends | | | | |
| prompts/list + get | Depends | | | | |
| listChanged notifications | Depends | | | | |
| resources/subscribe | Depends | | | | |
| sampling / roots / elicitation | Depends | | | | |
| ChatClient ToolCallback | Depends | | | | |

Transport checks:
- Connection/reconnection:
- STDIO stdout/stderr or HTTP endpoint/headers:
- HTTP SSE streaming (if applicable):
- Timeouts and cancellation:
- Auth/tenant isolation:
- Retry/idempotency for write tools:

Open issues:
Decision: APPROVED / NEEDS_WORK
```

Complete this sheet **separately for each Client–Server connection**; never extrapolate one test result to conclude every MCP Server in the enterprise shares identical capabilities. After upgrading protocols, switching transports, or changing Starters, re-run any impacted tests.

## 12. Practice Scenarios and Common Misconceptions

**Scenario A:** An MCP Server runs over STDIO; `tools/list` works, yet `resources/list` returns "method not supported." Can you conclude STDIO does not support resources? **No.** First check whether the Server advertises `resources`, whether a handler is registered, and whether your SDK/Starter version supports it.

**Scenario B:** An HTTP MCP Server advertises `resources.subscribe=true`, yet the Client never receives updates. What must you check? Verify whether events are actually emitted, whether the Client registered a subscription/listener, whether the transport/version delivers notifications over the proper stream, whether a proxy buffers or drops the stream, and whether the caller is authorized to read that URI.

**Scenario C:** The HTTP Client invokes a tool successfully, yet `ChatClient` invents an order status different from real data. Does this prove HTTP does not support tool calling? **No.** Verify whether the model actually emitted the tool call, whether the adapter registered the right `ToolCallback`, and whether the tool result was passed back into context.

**Scenario D:** A desktop host wants to provide a single user with local read-only tools, while a business app must serve dozens of authenticated services over the network. Choosing STDIO for the local host and Streamable HTTP for the shared service is a sound architecture. Both can still support tools, resources, and prompts if both sides implement and advertise them properly.

Self-check questions:

1. Which side advertises capabilities in `initialize`? Do Server and Client advertise the same capability set?
2. Why cannot `resources/read` be assumed supported merely because the Client connected over HTTP?
3. Where do the key differences lie between Streamable HTTP and legacy HTTP+SSE?
4. What does `listChanged=true` prove, and what additional test is required before marking notifications PASS?
5. How do MVC/WebFlux, Sync/Async, and stateful/stateless choices shape implementation, and why do they never replace capability verification?
6. Could a write tool that timed out over STDIO or HTTP already have produced side effects? What must be verified before retrying?
7. What evidence would you record to compare capabilities between two MCP Java SDK or Spring AI Starter releases?

**Key takeaway:** when building an MCP matrix, **separate protocol capabilities from transport characteristics and implementation support**. Both STDIO and Streamable HTTP can carry tools, resources, and prompts; features relying on notifications, sessions, and callbacks must be tested under each connection's real conditions. A trustworthy matrix always captures **negotiated version, advertised capabilities, authorization policy, and direct test results** before moving on to Spring AI `ChatClient` integration.
