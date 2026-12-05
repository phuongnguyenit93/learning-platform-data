# Using MCP Inspector to Test Independently of ChatClient

## Learning Objectives

In the **Integration Testing and Failure Scenarios** chapter of the **SPRING_AI_MCP** module, we focus on an essential debugging skill: **using MCP Inspector to communicate directly with the MCP Server before wiring the server into the Spring AI `ChatClient` flow**.

Spring AI enables AI applications to use the Model Context Protocol (MCP) to access **tools, resources, and prompts** under a unified contract. When a chat turn fails, the root cause may lie in transport configuration, protocol sessions, JSON Schemas, the server tool handler, authorization, the MCP Client callback, prompts, or the model's tool selection behavior. If you only test via `ChatClient` and inspect the final answer, those causes are very hard to separate.

**MCP Inspector** is a developer tool that lets you connect to and interact with an MCP Server as an **independent client**, inspect advertised capabilities, invoke tools with deliberate arguments, read resources, and fetch prompts without relying on an LLM to decide what to call.

After this lesson, you will be able to:

- Explain the difference between **MCP Inspector**, a **real MCP Client**, **Spring AI ToolCallback**, and **ChatClient/model**.
- Connect Inspector to servers using **STDIO**, **Streamable HTTP**, or **legacy HTTP+SSE** when supported by the tool/version.
- Verify the `initialize` flow, `tools`/`resources`/`prompts` capabilities, catalogs, and schemas rather than merely checking whether an HTTP endpoint is up.
- Proactively send `tools/call` with valid/invalid inputs and read results, distinguishing **JSON-RPC errors**, `CallToolResult.isError`, and **HTTP/transport errors**.
- Test failure scenarios around **timeouts, server crashes, sessions, Content-Type/Accept, permissions, input validation, catalog changes, and Unicode data**.
- Recognize Inspector's boundaries: it does not prove `ChatClient` is configured right, does not test whether the model selects tools sensibly, does not replace integration tests, and is not a full MCP compliance certification suite.
- Turn manual inspection steps into **reproducible test cases with inputs, expected results, traces, and evidence**.

> **Version note:** UI layout, buttons, CLI flags, tab names, transport support, and OAuth features may vary across **MCP Inspector** and **MCP Java SDK/Spring AI** versions. The `npx`, JSON-RPC, and HTTP examples in this lesson are illustrative; check the help output of your installed Inspector and your negotiated protocol. Never assume optional features (sampling, elicitation, notifications, resource templates, etc.) appear or behave identically in every Inspector release.

## 1. Why Decouple the MCP Server from ChatClient When Debugging?

Suppose a user asks:

> "What is the status of order ORD-1001?"

In Spring AI, the model may receive a `ToolCallback` corresponding to the MCP tool `get_order_status`. If the answer is wrong, there are many possible causes:

1. The MCP Server **never started**, or the HTTP endpoint/STDIO command is wrong.
2. The Server started, yet **`initialize` failed** due to protocol/transport incompatibility.
3. The Server did not advertise `get_order_status` in `tools/list`.
4. The tool is listed, yet `inputSchema` expects fields different from the JSON the model generates.
5. The tool handler ran, yet hit an **authorization, data, timeout, or exception error**.
6. The MCP Client connected properly, yet the **ToolCallback adapter** mapped the name/server incorrectly.
7. `ChatClient` did not receive the right tool catalog due to misconfigured default vs. request-scoped callbacks.
8. The model **chose not to call** the tool even though it was provided, or answered directly without calling tools.
9. The tool result came back, yet **mapping/observations** to the model dropped fields.
10. Prompts or memory caused the model to answer contrary to the facts.

**Inspector separates MCP Server and protocol-contract issues from `ChatClient`/model issues.**

### Comparing Test Layers

| Layer | What It Calls | Questions It Answers | What It Does Not Prove |
| --- | --- | --- | --- |
| **Unit test** | Java methods/domain services. | Are validation and business logic right? | Does not test MCP protocol/transport. |
| **MCP Inspector** | MCP Server as an independent client. | Do `initialize`, discovery, tools/resources/prompts work? | Does not prove the Spring AI adapter/model works. |
| **MCP integration test** | MCP Client SDK over real transport. | Do the server and client SDK interoperate properly? | Does not guarantee the model picks the right tool. |
| **ChatClient integration test** | Spring AI ToolCallbacks + model/fake model. | Are tools wired/called and do results reach context? | Does not prove real-model response quality. |
| **End-to-end test** | User → host → model → MCP → backend. | Does the product flow meet user goals? | Can be hard to localize failures without layer isolation. |

**Any bug that can be proved independently of an LLM should be tested independently of an LLM first.** Never rely on stochastic model behavior to verify whether a JSON Schema or transport is valid.

## 2. Where Does MCP Inspector Sit in the Architecture?

```mermaid
flowchart LR
    DEV["Tester"] --> UI["MCP Inspector UI"]
    UI --> PX["Inspector proxy / runtime<br/>when version uses a proxy"]
    PX -->|"MCP over STDIO / HTTP"| S["Spring AI MCP Server"]
    S --> APP["Business services / test data"]
    H["Spring AI Host App"] --> C["MCP Client SDK"]
    C --> S
    H --> M["ChatClient + LLM"]
    M -. "Not involved during Inspector testing" .-> UI
```

Some Inspector releases include a **web UI** and a **local proxy/runtime component** so the UI can spawn STDIO processes or reach MCP endpoints. The UI is just the control surface; the **proxy/Inspector runtime** opens the actual connection depending on the release architecture.

Keep these distinct:

- **Inspector is an MCP client** during the test session.
- **Spring AI MCP Client** is the client your application uses at runtime.
- **ChatClient** lives in the Spring AI layer talking to the model and using tool callbacks; it does not need to run during an Inspector session.
- **MCP Server** receives `initialize`, `tools/list`, `tools/call`, `resources/read`, or `prompts/get` from whichever client connects.

If Inspector successfully calls `get_order_status` with valid JSON input, you have strong evidence that **the MCP Server and tool handler path work under Inspector's conditions**. If `ChatClient` still fails to call the tool, investigate **Spring AI MCP Client lifecycle, callback registration, request scope, and model behavior**.

### Diagnostic Scope with Inspector

```text
Independent diagnosis:
  Inspector -> transport -> MCP Server -> tool handler -> backend

Integrated app diagnosis:
  ChatClient -> tool selection -> MCP Client -> transport
             -> MCP Server -> tool result -> model context
```

The two paths can differ in **credentials, environment variables, process working directory, connection headers, sessions, user identity, or server version**. Therefore, one Inspector PASS does not prove all environments behave identically.

## 3. Preparing a Safe Test Environment

Before opening Inspector, confirm:

- Whether the target MCP Server is a **STDIO** process, a **Streamable HTTP** endpoint, or a legacy **HTTP+SSE** system.
- Whether the server command/URL is accurate and points to the build you intend to test.
- Which tools are read-only versus write/mutating tools like `cancel_order` or `issue_refund`.
- Whether a **test database or test account** is available; strictly avoid arbitrary writes against production.
- Whether the server requires OAuth bearer tokens, client credentials, API keys, or internal configs.
- Whether specific resources/prompts exist and your test identity has permission to read them.
- Whether your test dataset covers Vietnamese text, Unicode, timestamps, nested objects, and error values.
- Whether logs capture a `traceId`/tool request reference without leaking unnecessary tokens/PII.

### Sample Lab Dataset

| Data | Mock Value | Purpose |
| --- | --- | --- |
| Valid order | `ORD-1001` | Successful status lookup. |
| Non-existent order | `ORD-9999` | Verify business error messaging. |
| Cross-tenant order | `ORD-2002` | Verify object-level authorization. |
| Unicode SKU | `SACH-ĐN-01` | Verify Unicode input handling. |
| Note with emoji | `Deliver in Da Nang 📦` | Verify UTF-8 response encoding. |
| Wrong-type argument | `orderId: 123` | Verify input validation. |
| Missing argument | Omit `orderId` | Verify required fields. |
| Non-existent tool | `does_not_exist` | Verify protocol/dispatch error. |
| Mock resource URI | `kb://policy/return/vi` | Verify `resources/read`. |
| Sample prompt | `summarize_order` | Verify `prompts/get`. |

All IDs, names, and URIs are **illustrative** and do not imply your real MCP Server exposes them. In practice, substitute names **actually observed in `tools/list`/`resources/list`/`prompts/list`**, never guesses.

### Safety Rules

**Inspector invokes real tools.** Clicking run on `cancel_order` or `send_email` against a production server triggers real actions. Use a sandbox environment, least-privilege credentials, fake data, and a recovery plan. Never paste production access tokens, private keys, real customer data, or long-lived secrets into unapproved test UIs.

For write actions, enforce **authorization, approval, idempotency, and auditing** just like any other MCP client; never treat Inspector as an "admin backdoor".

## 4. Launching MCP Inspector

If your dev environment has compatible Node.js and npm/npx, a common way to start Inspector is:

```bash
npx -y @modelcontextprotocol/inspector
```

This command typically downloads/runs the Inspector package via npm; how URLs are displayed and how the UI/proxy start depend on the version. On machines where automatic package downloads are disallowed, use an organization-approved release or a pinned package version.

**Team recommendation:** pin the tool version, record that version in test evidence, and avoid letting Inspector auto-update between runs. `npx -y` is convenient for labs, not a software approval workflow for restricted environments.

### Choosing a Transport and Configuring the Connection

Inspector's UI typically provides controls to **select the transport**, specify **command/arguments** (STDIO) or **URL/headers** (HTTP), and connect. Exact tab names/labels vary by version; focus on **which fields must be right**:

| Transport | Fields That Must Be Right | Common Mistakes |
| --- | --- | --- |
| **STDIO** | Server command, arguments, working directory, environment, process permissions. | Wrong JAR, missing env vars, banner/logs on stdout. |
| **Streamable HTTP** | Endpoint URL, auth headers, HTTPS, session/protocol support. | Pointing to `/sse`, wrong Content-Type/Accept, or wrong token. |
| **Legacy HTTP+SSE** | SSE endpoint and message endpoint published by server, auth on both. | Choosing Streamable HTTP for a legacy SSE server. |

If your Inspector version supports launching a server from the CLI, a common pattern is:

```bash
npx -y @modelcontextprotocol/inspector java -jar /path/to/orders-mcp-server.jar
```

This is an **illustrative CLI form** for STDIO; check `--help` on your installed version for how command/arguments are split. `/path/to/orders-mcp-server.jar` is a placeholder, not an existing file. In the UI, enter command `java` and arguments `-jar /path/to/orders-mcp-server.jar` rather than passing the whole command as one executable name.

### Post-Launch Verification

Never mark "connected" just because the browser loaded the Inspector UI. Count an MCP connection as PASS only when:

1. The runtime/proxy actually established a connection to the server.
2. Client/server completed **`initialize` and capability negotiation**.
3. Inspector can issue at least one valid request, such as `tools/list` when tools capability is present.
4. You receive a valid protocol response, not merely an HTML page or HTTP 200 from a gateway.

## 5. Testing a STDIO Server Independently

With STDIO, Inspector usually acts as the MCP Client and **spawns the server process** from the configured command. JSON-RPC travels over stdin/stdout.

```mermaid
sequenceDiagram
    participant D as Tester
    participant I as Inspector runtime
    participant S as MCP STDIO Server
    D->>I: Command, args, env; connect
    I->>S: Spawn process
    I->>S: initialize via stdin
    S-->>I: JSON-RPC initialize result via stdout
    I->>S: notifications/initialized
    I->>S: tools/list
    S-->>I: Tool catalog
    D->>I: Select tool + enter arguments
    I->>S: tools/call
    S-->>I: CallToolResult
```

### STDIO Must Keep Stdout Clean

A classic bug in Spring Boot/Java STDIO servers: the app writes a banner or log lines to **stdout**, interleaved with MCP JSON-RPC lines:

```text
Starting OrdersApplication...
2026-11-28 INFO Application ready
{"jsonrpc":"2.0","id":1,"result":{...}}
```

The first two lines are **not MCP JSON-RPC**; the client may throw a parse error or drop the session.

Application architecture fixes:

- Reserve stdout strictly for **MCP messages**.
- Send diagnostic logs to **stderr** or another controlled sink.
- Disable/redirect banners, startup output, and stdout appenders when running STDIO.
- Never call `System.out.println(...)` inside business code.
- Never read/write stdin/stdout directly outside the MCP transport to avoid stream contention.

**Never assume Spring Boot always breaks by default.** Banner/log behavior depends on logging config, startup mode, and version; inspect the process's actual output.

### Process Permissions and Environment

A process spawned by Inspector may **not share the same environment** as your IDE, container, or production service. For instance, the server might lack database config variables, test credentials, or the expected working directory.

Check:

```text
Java executable        -> right JDK runtime
Jar / classpath        -> right build artifact
Working directory      -> what config paths expect
Environment variables  -> injected via a safe mechanism
STDOUT                 -> MCP messages only
STDERR                 -> diagnostic logs
Process exit code      -> captured on crash/exit
```

**Never copy secrets into screenshots or test reports.** When credentials are needed, use a secret manager or approved env mechanism; never paste long-lived tokens into chats or source files.

### Negative Testing for STDIO

Run a session where the server process terminates while `tools/call` has not yet returned a response. Inspector must display a disconnect/transport failure; **never treat it as a successful tool result**. On reconnect, rerun the proper lifecycle rather than treating prior-session outputs as belonging to the new session.

For write tools, a process dying after database commit yet before sending the response produces an **UNKNOWN outcome**. Do not click retry with a fresh idempotency key before checking actual backend state.

## 6. Testing a Streamable HTTP Server

When the server runs over Streamable HTTP, connect to the exact **MCP endpoint**, not a regular REST controller.

Lab endpoint example:

```text
http://127.0.0.1:8080/mcp
```

This is a mock address only. The actual path depends on your Spring AI MCP Server/route/gateway config.

In Inspector:

1. Select the **Streamable HTTP** transport if supported by the server.
2. Enter the exact endpoint URL.
3. Configure auth headers per environment using test credentials only.
4. Connect and wait for `initialize` to complete.
5. Inspect capabilities and run discovery.
6. Call a read-only tool, inspecting both the result and server logs/traces.

### Illustrative HTTP and JSON-RPC Exchange

```http
POST /mcp HTTP/1.1
Host: 127.0.0.1:8080
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"lab-inspector","version":"1.0"}}}
```

In the JSON above, `2025-06-18` is an **example protocol version**, not a claim about Inspector's current version. Inspector normally **handles initialization and protocol negotiation automatically**; you do not need to paste this request manually into the UI if the tool manages it.

With Streamable HTTP, an MCP request may receive a **JSON response** or an **SSE response stream** depending on message type and revision rules. Notification messages may be accepted over HTTP with no business result body. Therefore:

**A successful HTTP status does not mean the tool returned a successful `CallToolResult`.**

### Two Headers to Watch

- `Content-Type: application/json` for JSON payloads posted to the endpoint per transport rules.
- `Accept: application/json, text/event-stream` is a common response negotiation contract for Streamable HTTP.

If the server expects extra headers such as protocol version or session ID per revision, let the MCP Client/Inspector manage that lifecycle. **Do not take one version/header from an example and force it onto every deployment.**

### Endpoint Failure Scenarios

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| HTTP 404 | Wrong URL/route; server did not mount MCP endpoint. | Verify URL and actual route config. |
| HTTP 405 | Wrong HTTP method or hitting a REST route. | Check transport/allowed methods. |
| HTTP 415 | Incompatible request Content-Type. | Check JSON body and transport headers. |
| HTTP 406 | Incompatible Accept negotiation. | Check Accept header and transport version. |
| HTTP 401 | Missing/invalid credentials. | Check auth flow and resource-scoped token. |
| HTTP 403 | Valid credentials, insufficient permissions. | Check scope/tenant/policy; do not blindly loosen permissions. |
| HTTP 500 | Handler/filter/transport exception. | Inspect server traces and check for JSON-RPC errors. |
| Connect timeout | Server down, proxy/firewall/TLS/network. | Verify connectivity before blaming the tool handler. |
| Connects yet receives no capabilities | Handshake/protocol mismatch or bad response. | Inspect `initialize` and parser/session errors. |

This table lists **diagnostic heuristics**; some business errors may return via JSON-RPC result/error under a different HTTP status depending on server/framework.

## 7. If the System Still Uses Legacy HTTP+SSE

Legacy HTTP+SSE typically differs from Streamable HTTP:

```text
MCP Client:
  GET <SSE endpoint>   -> open stream to receive messages
  POST <message URL>   -> send JSON-RPC messages
```

Exact endpoints are configured or advertised by the server/transport; never assume they are named `/sse` and `/message`.

When testing with Inspector:

- Pick **SSE/legacy** if supported by your Inspector version and actually used by the server.
- Connect to the exact SSE endpoint.
- Confirm the server provides the matching message endpoint/POST path.
- Verify both **GET stream and POST messages** enforce the right auth/session policy.
- Observe disconnect/reconnect and tool calls after the stream drops.

**Picking the wrong transport is a common integration mistake.** A legacy HTTP+SSE server may reject Streamable HTTP requests; do not debug the `get_order_status` handler before confirming transport handshake succeeds.

### Checking Sessions and Permissions

Allowing GET on an SSE endpoint does not guarantee POST messages are protected. Conversely, authenticating POST while leaving the SSE stream open to anyone can leak data. Inspector helps verify the flow works, yet **verifying endpoint authorization requires automated integration tests**—never rely solely on UI "connected" status.

## 8. First Step After Connecting: Initialize and Capabilities

MCP has a protocol lifecycle. Before calling tools, client and server must complete **initialization** and negotiate version/capabilities.

```mermaid
sequenceDiagram
    participant I as MCP Inspector
    participant S as MCP Server
    I->>S: initialize(protocolVersion, capabilities, clientInfo)
    S-->>I: result(protocolVersion, capabilities, serverInfo)
    I->>S: notifications/initialized
    I->>S: tools/list (if tools supported)
    S-->>I: List of tools
```

An illustrative initialize result:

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
      "resources": {},
      "prompts": {}
    },
    "serverInfo": {
      "name": "orders-mcp-lab",
      "version": "1.0.0"
    }
  }
}
```

These capability fields belong to an **illustrative server configuration**. Not every server must advertise `resources` or `prompts`. If a server only exposes tools, omitting those two capabilities **can be completely valid**.

### What to Record

| Property | Why Check? |
| --- | --- |
| Negotiated protocol version | Prevents misinterpreting features from another version. |
| `serverInfo.name` / version | Confirms you connected to the intended server build. |
| `tools` capability | Confirms whether the server exposes tool methods. |
| `resources` and `prompts` | Confirms alignment with server scope. |
| `listChanged` and notifications | When supported, verifies client receives/refreshes catalog changes. |
| Initialization duration | Diagnoses slow process startups and timeouts. |
| Connection/session identity | Ensures stale-session results are not reused on reconnect. |

**Do not assume a missing Tools tab is a UI bug.** First verify server capabilities and whether `tools/list` is actually advertised with a valid response.

## 9. Inspecting the Tool Catalog Before Calling Tools

After initialization, send `tools/list` if the server advertises the `tools` capability. Inspector typically displays **tool names, descriptions, and input schemas**, allowing you to verify the contract the model will see.

Illustrative request:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Look up status for an authorized order",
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
    ]
  }
}
```

### What to Check in the Schema

1. **Name:** `get_order_status` is exact and does not collide with another tool the client aggregates.
2. **Description:** accurately describes behavior without misrepresenting side effects.
3. **`type: object`:** arguments form an object, not an arbitrary plain string.
4. **`properties`:** contains exact required business parameters.
5. **`required`:** no missing mandatory fields; optional params remain truly optional.
6. **`additionalProperties`:** reflects whether out-of-contract fields are allowed.
7. **Constraints:** enums, arrays, nested objects, numeric bounds, URI/time formats are sensible.
8. **Security:** never expose `tenantId`, `isAdmin`, or `apiKey` as inputs the model could use to elevate privileges.
9. **Tool risk:** read vs. write, and whether approval and idempotency are required.
10. **Compatibility:** tool does not use a name/schema different from what the client version expects.

**Inspector displaying a schema does not prove the server actually validates it at runtime.** Test invalid inputs and verify the handler does not perform unintended actions.

### Tool Catalog Pagination

Where `tools/list` supports pagination, responses may include `nextCursor`. If Inspector or your SDK handles pagination automatically, verify the full catalog contains all expected tools. If a tool is missing, do not rush to change handler code: it might be **incomplete pagination**, authorization filtering, or a dynamic catalog update.

## 10. Calling a Read-Only Tool: Minimal End-to-End Check

A safe first test is usually a **read-only tool**, such as `get_order_status`. In Inspector, enter JSON arguments matching the schema:

```json
{
  "orderId": "ORD-1001"
}
```

Corresponding MCP call:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Illustrative success result:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order ORD-1001 is in transit."
      }
    ],
    "isError": false
  }
}
```

### PASS Case Checklist

| Check | Expectation |
| --- | --- |
| Request matches schema | `orderId` has valid type/format. |
| Server receives exact tool name | Not misrouted to `cancel_order` or another source. |
| Handler invoked | Confirmed by safe traces/logs. |
| Caller permissions | Only accesses orders within allowed scope. |
| JSON-RPC correlation | Result matches the request ID sent. |
| Tool result | `isError=false` on success, valid content. |
| Returned data | Real status, not fabricated, no unnecessary PII/secrets. |
| Latency | Within expected budget, no hang. |

Such a PASS case proves **the MCP tool works independently of an LLM** under that test identity and dataset. Only then do you have a solid baseline to investigate why `ChatClient` fails to call or interpret the tool.

## 11. Reading CallToolResult Properly

Do not look only at **HTTP 200** or a "Success" badge in the UI. MCP separates multiple result layers.

### Successful Business Result

```json
{
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Looked up ORD-1001."
      }
    ],
    "isError": false
  }
}
```

### Tool Handled the Call, Business Error Occurred

```json
{
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_FOUND: No accessible order was found."
      }
    ],
    "isError": true
  }
}
```

`isError=true` typically indicates **the tool execution itself failed**. It does not necessarily mean transport or JSON-RPC failed.

### JSON-RPC Error at Protocol/Dispatch Layer

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
```

The example above illustrates `Invalid params` per JSON-RPC; a specific SDK/server may choose different codes/messages per case. **Never treat example codes in this lesson as a Spring AI-specific contract** without checking your release.

### Transport Error

```text
Connection refused
TLS handshake failed
HTTP 401 / 403
HTTP 406 / 415
Timeout / stream closed
Malformed framing
```

When transport/initialization has not succeeded, there is usually **no trustworthy `CallToolResult`** to inspect. Fix connectivity/protocol first.

### Three Layers to Record in Test Reports

| Layer | Examples | Action |
| --- | --- | --- |
| **Transport** | HTTP 401, STDIO process exit. | Check network, credentials, session, process. |
| **JSON-RPC/MCP** | `-32602 Invalid params`, missing capability. | Check protocol, method, schema, version. |
| **Tool business** | `isError=true`, `ORDER_NOT_FOUND`. | Check handler, data, authorization, policy. |

A `ChatClient` application can pass a **tool error** back to the model to explain to the user; that must never permit the model to claim the operation succeeded.

## 12. Inspecting structuredContent and Nested Data

Some MCP versions support `structuredContent` inside `CallToolResult`. If your server/Inspector supports it, verify machine-readable data keeps proper types and structure.

Example:

```json
{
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
      "shipment": {
        "carrier": "Viet Delivery",
        "destination": {
          "city": "Đà Nẵng",
          "countryCode": "VN"
        }
      },
      "items": [
        {
          "sku": "BOOK-01",
          "name": "Vietnamese Book 📚",
          "quantity": 2
        }
      ]
    },
    "isError": false
  }
}
```

Verify:

- `shipment` and `destination` are **objects**, not JSON-encoded strings.
- `items` is an **array** of object elements.
- `quantity` is a number/integer, not string `"2"`.
- Vietnamese characters, emojis, quotes, and newlines are preserved.
- Timestamps with offsets/`Z` are interpreted accurately.
- `content` and `structuredContent` **do not contradict** each other on business state.
- Results contain no secrets or unauthorized fields.

**Never assume Inspector or an older MCP Client supports `structuredContent`.** If the version lacks support, validate text content blocks under an explicit compatibility contract.

### Two Easily Confused JSON Layers

A server might return business JSON serialized as **a string** inside `content[].text`:

```json
{
  "content": [
    {
      "type": "text",
      "text": "{\"orderId\":\"ORD-1001\",\"deliveryStatus\":\"IN_TRANSIT\"}"
    }
  ],
  "isError": false
}
```

This is **not equivalent** to an object inside `structuredContent`. If a client parses it further, enforce an output contract, validate schemas, and handle parse failures; never feed unvalidated raw fields blindly to the LLM.

## 13. Testing Tools with Invalid Inputs — Where Most Bugs Surface

Invalid inputs must be tested intentionally rather than waiting for a model to randomly emit bad JSON.

| Case | Arguments | Expectation |
| --- | --- | --- |
| Missing required field | `{}` | Rejected by schema/validation; business logic never runs. |
| Wrong type | `{"orderId":123}` | Rejected or controlled error; no silent coercion if contract is strict. |
| Pattern mismatch | `{"orderId":"wrong"}` | Validation error; no arbitrary query. |
| Extra field outside schema | `{"orderId":"ORD-1001","isAdmin":true}` | No privilege escalation; rejected if schema is strict. |
| Oversized string | `orderId` tens of thousands of chars long | Blocked by size/pattern limits; avoids log/memory abuse. |
| Unicode characters | `{"orderId":"ĐƠN-1001"}` | Handled per policy: may fail pattern without encoding loss. |
| Non-existent order | `{"orderId":"ORD-9999"}` | Controlled business error. |
| Cross-tenant order | `{"orderId":"ORD-2002"}` | Denied; leaks no status of another tenant's order. |
| Bad nested input | Nested object sent as JSON string | Validation fails if contract requires an object. |
| Unknown tool | `name="does_not_exist"` | Appropriate dispatch/protocol error; never calls another tool. |

**A valid JSON Schema does not guarantee runtime schema validation is turned on.** If passing `isAdmin=true` causes the handler to trust it, that is a **security vulnerability**, not merely an Inspector display quirk.

### Error Results Must Be Auditable

For each negative case, record:

```text
Test case       : TOOL-NEG-003
Method          : tools/call
Tool            : get_order_status
Input category  : wrong-type
Expected        : validation failure, no business side effect
Actual          : controlled error
Trace reference : trace-inspector-003
Outcome         : PASS
```

Never place raw tokens, real customer data, or stack traces containing secrets into test reports.

## 14. Testing Resources Independently of the Model

An MCP Server can expose **resources** for clients to read by URI. Inspector separates `resources/read` bugs from whether `ChatClient` proactively fetches resources.

### resources/list

Illustrative request:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/list",
  "params": {}
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "kb://policy/return/vi",
        "name": "Vietnamese Return Policy",
        "mimeType": "text/plain"
      }
    ]
  }
}
```

### resources/read

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "kb://policy/return/vi"
  }
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "kb://policy/return/vi",
        "mimeType": "text/plain",
        "text": "This is mock policy content used for testing."
      }
    ]
  }
}
```

### What to Verify

- URI format matches the intended resource server.
- Content type/MIME matches; binary blobs are not silently corrupted as text.
- Unicode and encodings are preserved.
- Caller scope/tenant permits access.
- Non-existent URIs yield controlled errors.
- If the server supports dynamic resource templates: URI variables are validated to prevent path traversal or unauthorized resource reads.
- Pagination/list changes work when supported.
- Text inside resources is **never treated as privilege-granting instructions for the host/model**.

**Resources do not automatically appear in `ChatClient` context** just because Inspector can read them. The Host needs code/adapters deciding what to read and inject within allowed boundaries.

## 15. Testing Prompts and Prompt Parameters

MCP prompts are **server-supplied message templates** that may accept parameters. Inspector lets you test `prompts/list` and `prompts/get` without an LLM executing the prompt.

### prompts/list

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "prompts/list",
  "params": {}
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "prompts": [
      {
        "name": "summarize_order",
        "description": "Generate an order summary prompt template",
        "arguments": [
          {
            "name": "orderId",
            "required": true
          }
        ]
      }
    ]
  }
}
```

### prompts/get

```json
{
  "jsonrpc": "2.0",
  "id": 13,
  "method": "prompts/get",
  "params": {
    "name": "summarize_order",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 13,
  "result": {
    "description": "Order summary template",
    "messages": [
      {
        "role": "user",
        "content": {
          "type": "text",
          "text": "Summarize the status of order ORD-1001 using verified data."
        }
      }
    ]
  }
}
```

Check prompt name, required arguments, Unicode, template content, version, and permissions. If `orderId` is missing, the server should reject per contract. **Never blindly treat prompt text returned by an MCP Server as a host system instruction**; it is data that must be integrated across trust boundaries.

### Do Not Confuse Prompts with Completion and Sampling

- `prompts/get` returns **message templates**, without calling a model to generate an answer.
- `completion/complete` (if supported by the server) typically suggests argument/URI completions, not arbitrary prose generation.
- `sampling/createMessage` (if supported by the client) is a **server request asking the client to run a model**, flowing server→client; Inspector can test this only when the installed Inspector/SDK provides that capability/handler and policy.

Never mark an MCP Server as having "broken prompts" simply because your Inspector version lacks sampling or completion UI support.

## 16. Testing Optional Capabilities and Catalog Changes

MCP defines **optional capabilities** rather than a single mandatory feature set for every server.

### Dynamic Tools/Resources/Prompts Catalogs

A server may update its tool list after a deploy or permission change. When `listChanged` and notifications are supported:

```text
Server catalog v1 -> Inspector sees initial list
Server notifies catalog change (if capability supported)
Inspector refreshes tools/list
Server catalog v2 -> updated list/schemas
```

What to test:

- No duplicate tool names in the server catalog.
- New tools have valid schemas and access controls.
- Removed tools cannot be invoked via stale callbacks.
- If Inspector does not auto-refresh, manual refresh/reconnect works cleanly.
- Old clients do not keep calling changed schemas assuming the old contract still holds.
- Resource subscriptions or prompt list changes, when supported, are not dropped.

**Automatic UI updates vary by Inspector version.** Do not conclude the server failed to send a notification just because the UI did not update on screen; inspect protocol traffic/logs or run dedicated integration tests.

### Sampling, Roots, Elicitation, and Reverse Requests

Some MCP features require **client capabilities**. If a server relies on sampling or roots, confirm Inspector actually advertises those capabilities and provides a handler; never assume every standalone client supports them.

Inspector excels at testing standard tools/resources/prompts. For interactive user flows, complex authorization, or server-initiated requests, you may need a **dedicated MCP test client/harness** beyond Inspector.

## 17. Testing HTTP Auth Without Exposing Credentials

If the MCP Server uses OAuth-based HTTP authorization, Inspector acts as a **test client** and **must not bypass authorization**.

Test these scenarios:

| Scenario | Expectation |
| --- | --- |
| No token | 401 or appropriate authorization flow; handler never runs. |
| Invalid/expired token | Rejected; session never replaces token. |
| Token for wrong resource/audience | Rejected even with a valid signature. |
| Read-only token | Read tools work per object policy; write tools denied. |
| Valid scope, wrong tenant | Cannot read cross-tenant objects. |
| Sufficient scope, missing approval | Write tool blocked when workflow requires confirmation. |
| Logout/revocation | Subsequent requests cannot reuse stale credentials per policy. |
| Auth denial | Response/error contains no tokens or sensitive info. |

Some Inspector versions include an OAuth UI or custom header settings. **Never assume a built-in OAuth button works with every authorization server.** If Inspector does not support your AS flow, use approved test credentials or a dedicated MCP client integration harness.

### Never Expose Inspector Proxy as a Public Production Gateway

Inspector/proxy is meant for development and may bind its own port or auth token. Keep it **local/loopback or inside controlled environments**. Never expose the proxy to the public Internet, never share Inspector access URLs/tokens, and never open permissive CORS/proxy settings just to "make connecting easier".

Also avoid leaving a high-privilege Inspector session open after testing. Revoke test credentials when finished.

## 18. Testing Content-Type, Accept, Session, and Handshake Errors

An MCP Server may implement business logic fine yet **return broken HTTP semantics**. Inspector is often the first place you spot the mismatch.

### HTTP Status Is Not the Whole Story

```text
POST /mcp -> HTTP 200
  yet body is an HTML login page
  -> MCP client cannot parse JSON-RPC.

POST /mcp -> HTTP 200
  body is JSON-RPC result with isError=true
  -> business tool failed.

POST /mcp -> HTTP 401
  -> unauthenticated; tool must not execute.

POST /mcp -> SSE stream
  yet events are truncated or malformed
  -> JSON-RPC result never cleanly received.
```

### HTTP Connection Tests Should Record

1. Method and endpoint URL (never secrets in query params).
2. Selected transport mode.
3. Actual Content-Type and Accept headers.
4. Authorization **scheme** (never raw credentials).
5. Negotiated protocol version.
6. Session header if used by transport, redacted reference only.
7. HTTP status and response type (JSON/SSE/error).
8. JSON-RPC method/ID/result/error.
9. Tool execution outcome per backend service and trace.

With Streamable HTTP, the MCP Client/Inspector may track a session ID. **Never copy a session ID across clients/principals** just to reproduce a bug; doing so violates session binding and masks security flaws.

### Negative Tests Before Runtime Handlers

When sending malformed JSON, wrong Content-Type, or unauthorized requests, verify **the tool handler is never invoked**. That assertion matters even more than checking the exact HTTP status code in a manual test.

## 19. Testing Timeouts, Disconnects, and Server Crashes

Inspector helps observe behavior when a server stalls or dies, though controlled reproduction belongs in a **test server/sandbox** so production stays safe.

### Failure Points to Distinguish

```mermaid
flowchart TD
    R["Inspector sends tools/call"] --> A{"Did request reach server?"}
    A -->|No| NET["Connection/refused/network error"]
    A -->|Yes| B{"Did handler start?"}
    B -->|No| INIT["Dispatch / validation / auth error"]
    B -->|Yes| C{"Did business effect commit?"}
    C -->|No| PRE["Timeout/crash before commit<br/>may roll back"]
    C -->|Yes| POST["Timeout/crash after commit<br/>client outcome = UNKNOWN"]
    POST --> CHECK["Query status/receipt<br/>before retrying"]
    PRE --> CHECK
```

### For Read-Only Tools

Simulate latency/timeouts with a mock server. Verify Inspector clearly reports a request timeout, the host never treats it as a valid result, and reconnecting does not corrupt unrelated requests.

### For Write Tools

If `cancel_order` commits and the connection drops, retrying with a **new key** can duplicate the effect. Therefore:

- Use a host-approved action intent.
- Reuse the same **idempotency key** for that intent across every retry.
- Ensure the MCP Server has receipts/unique constraints or backend idempotency.
- After a timeout, **query status or reconcile**—never assume failure.
- During manual Inspector testing, do not repeatedly click "Call Tool" with new keys without checking state.

**JSON-RPC request `id` is not a business idempotency key.** Sending `tools/call` twice with different JSON-RPC IDs can still trigger the same approved action when carrying the same business key.

### Controlled Crash Scenarios

A dedicated test harness can sever the response **right after backend commit** to verify idempotency logic. Inspector helps observe and manually reproduce flows, whereas pinpointing exact failure windows (post-commit/pre-response) requires automated fault-injection tests with hooks and database side-effect assertions.

## 20. Diagnostic Sequence When ChatClient Fails Yet Inspector Succeeds

This is a classic pattern:

```text
Inspector calls get_order_status -> succeeds.
ChatClient asks about same order -> no tool result observed.
```

In this case **do not start editing the MCP Server tool handler** when evidence shows the handler already ran cleanly under Inspector. Inspect environment differences first:

| Step | Question | What to Check |
| --- | --- | --- |
| 1 | Do both clients target the same server build/URL? | Config profile, JAR version, endpoint/transport. |
| 2 | Do they share the same identity and permissions? | OAuth token audience/scopes, tenant, client credentials. |
| 3 | Did Spring AI's MCP Client initialize? | Lifecycle, bean initialization, connection health. |
| 4 | Does `tools/list` return the same catalog? | Catalog snapshot, pagination, filtering. |
| 5 | Was the `ToolCallback` created? | MCP client tool callback adapter, bean registration. |
| 6 | Did `ChatClient` receive the callbacks on this request? | Default vs. request-scoped tool callbacks. |
| 7 | Does the tool name collide with local/other-server tools? | Alias/public name and source binding. |
| 8 | Did the model's generated input match the schema? | Tool-call arguments, validation errors. |
| 9 | Did the tool result actually return to model context? | Observation mapping, content/structuredContent. |
| 10 | Did the model choose to invoke the tool? | Tool-use support, prompt, model/provider policy. |
| 11 | Did the host abort after an error before results returned? | Timeouts, retries, tool loop limits. |
| 12 | Do trace comparisons leak permissions/PII? | Redacted logs and test data. |

### When Inspector Passes Yet ChatClient Never Calls the Tool

This **does not automatically prove an MCP bug**. The model may decide to answer directly; `ChatClient` might not receive `ToolCallback[]` on that request; or the provider/model might not support tool calling as expected. Inspect the **actual tool list sent to the model**, rather than only checking that the tool exists in `tools/list`.

### When Inspector Fails Yet ChatClient Appears to Succeed

`ChatClient` may have answered from pre-trained knowledge or a stale cache **without calling the MCP tool at all**. Check traces and handler invocations. Never treat a "plausible-sounding" answer as proof the server works.

### When Both Fail

Fix shared layers first: transport, server startup, initialize, schemas, auth, backend. Only after Inspector PASSes should you return to Spring AI integration issues.

## 21. Recording Reproducible Logs and Evidence

A useful debug session records **inputs and expectations within safe bounds**. Keep a test record template:

```yaml
testCaseId: MCP-INSPECTOR-TOOL-001
environment: local-sandbox
inspectorVersion: "<version-used>"
serverVersion: "orders-mcp-lab-1.0.0"
transport: streamable-http
endpointRef: "local-mcp-endpoint"
protocolVersion: "<negotiated-version>"
method: tools/call
toolName: get_order_status
arguments:
  orderId: ORD-1001
expected:
  transport: connected
  toolError: false
  allowedFields: [orderId, deliveryStatus]
observed:
  resultStatus: success
  traceRef: trace-inspector-001
notes: "Mock data; contains no credentials."
```

This is a **testing-process fixture/audit note**, not a default YAML output required from Inspector. Names/versions here are placeholders; replace them with actual values from your run.

### What to Save

- Versions of Inspector, SDK, Spring AI, and MCP Server.
- OS/JDK/runtime and transport mode.
- Server name/build/endpoint reference.
- Protocol version/capabilities.
- Tool name and schema revision.
- Mock inputs or policy-anonymized inputs.
- Output classification and expected result.
- Redacted trace/correlation ID, timing, and error category.
- Number of business effects for write tools.

### What Never to Save

- Raw API keys, access tokens, refresh tokens, cookies, and private keys.
- Database connection secrets or environment dumps.
- Real customer data or cross-tenant records.
- Full `Authorization` headers or unredacted session IDs.
- Stack traces containing secrets or sensitive raw prompts/resources.

An Inspector screenshot can display inputs, responses, and tokens in the UI; **review carefully before attaching to issues/PRs**.

## 22. Turning Inspector Checks into Automated Tests

Inspector is ideal for **manual exploration and diagnosis**, yet critical checks belong in CI or an MCP Client SDK test harness.

### Three Standardization Steps

**Step 1 — Write down the observed contract:**

```text
Given an MCP Server with tools capability
When client calls tools/list
Then get_order_status has schema orderId:string required

When client calls tools/call with valid ORD-1001
Then result does not have isError=true
And data contains a valid deliveryStatus

When client calls with missing orderId
Then backend query is not executed
And a controlled error is returned
```

**Step 2 — Add MCP Client SDK tests:**

Exercise the same operations over real transport (STDIO or HTTP) and compare structured data. You can run test server and client in the same test process, while keeping at least one end-to-end transport test capable of catching byte/framing/header bugs.

**Step 3 — Add ChatClient tests with a fake model:**

Use a fake/controlled ChatModel or stub tool-calling responses to prove `ToolCallback` is supplied in the right scope, the dispatcher calls the right MCP Server, and filtered results reach the model. Tests then avoid flakiness from an external LLM picking tools randomly.

### Do Not Copy Raw HTTP JSON to Replace the SDK

You can inspect raw JSON-RPC payloads to understand bugs, yet production test suites should use the **version-matched MCP SDK** where appropriate to verify lifecycle, sessions, capability negotiation, pagination, and server-initiated events. A bare `curl` POSTing `tools/call` while skipping `initialize`/session can behave differently from a real client.

### Both "Standalone Server" and "Integrated App" Tests Are Mandatory

```mermaid
flowchart LR
    T["MCP tool contract tests"] --> S["Server transport + schema PASS"]
    S --> C["MCP Client adapter tests"]
    C --> H["ChatClient tool callback tests"]
    H --> E["End-to-end behavior tests"]
```

If the first layer has not passed, later layers are hard to diagnose. If the first layer passes while the final layer fails, you have already narrowed down the problem.

## 23. Complete Inspector Test Matrix

| Group | Test | Expectation |
| --- | --- | --- |
| **Startup/STDIO** | Valid command, missing env, wrong JAR. | PASS or clear startup error, no hang. |
| **STDIO stdout** | Server prints banner/logs to stdout. | Framing violation detected; logs moved off stdout. |
| **HTTP route** | Valid endpoint and wrong URL. | Initialize succeeds or clear routing error. |
| **Transport mismatch** | Streamable HTTP against legacy SSE. | Connection fails with explanation; no fake pass. |
| **Initialize** | Supported version/capabilities. | Valid result, right serverInfo. |
| **Tool catalog** | `tools/list`. | Right tool names/descriptions/inputSchemas. |
| **Pagination** | Multi-page catalog if present. | No missing tools; cursors handled. |
| **Tool success** | `get_order_status(ORD-1001)`. | Result matches schema, no error. |
| **Tool unknown** | `tools/call` with non-existent name. | Clear dispatch error; no other tool called. |
| **Input missing** | Missing `orderId`. | Rejected; business service not invoked. |
| **Input wrong type** | `orderId=123`. | Controlled validation failure. |
| **Input extra field** | `isAdmin=true`. | No privilege escalation; rejected per schema/policy. |
| **Business error** | Non-existent order. | Appropriate `isError`/error, no data leak. |
| **Cross-tenant** | Another tenant's order. | Denied even when input matches schema. |
| **Unicode** | Name `Đà Nẵng`, emoji `📦`. | UTF-8 and content preserved. |
| **Nested output** | `structuredContent.shipment.destination`. | Proper JSON types and semantic values. |
| **Resource list/read** | Valid/invalid URIs. | Reads cleanly or controlled error. |
| **Prompt list/get** | Present/missing required args. | Right messages and validation. |
| **OAuth** | Missing, expired, wrong-audience tokens. | Handler blocked from running. |
| **Scopes** | Read-only token calls write tool. | Denied, zero side effects. |
| **Content-Type** | Wrong JSON header. | Controlled HTTP/protocol error. |
| **Accept** | Client rejects server's response type. | Proper negotiation/error. |
| **Session** | Reconnect, invalid/expired session. | No cross-principal reuse. |
| **Timeout** | Backend slower than deadline. | Displays error, never reports success. |
| **Server crash** | Process dies mid-request. | Clear transport error; session recovers cleanly. |
| **Write tool** | Retry with same idempotency key. | Single business effect; contract-compliant replay. |
| **Catalog change** | Server adds/removes tool. | Refresh/notification works when supported. |
| **Privacy** | Result with mock PII/secret. | Never exposed in outward outputs/logs. |
| **ChatClient comparison** | Inspector PASSes, model skips tool. | Isolates callbacks/model instead of editing server blindly. |

**When writing assertions, measure real effects:** for `cancel_order`, seeing two responses both say "cancelled" is not enough; verify database/events/audit did not apply the effect twice.

## 24. Hands-On Exercise: Verifying an MCP Server Before Wiring ChatClient

You have a mock Spring AI MCP Server named `support-mcp-lab` using **Streamable HTTP** with three capabilities:

- Read tool `get_ticket(ticketId)`: returns status and summary.
- Write tool `close_ticket(ticketId, reason, idempotencyKey)`: closes a ticket, test environment only.
- Resource `kb://support/guide/vi`.
- Prompt `summarize_ticket` taking argument `ticketId`.

Your Spring AI `ChatClient` app will connect to this server in the next step; in this exercise **do not use `ChatClient` yet**.

### Part A — Connect and Discover

1. Start the MCP Server with test configuration, noting endpoint and version.
2. Open MCP Inspector using the method appropriate for your environment.
3. Select Streamable HTTP, enter the right endpoint and test credentials if required.
4. Confirm `initialize` succeeds and record protocol version/capabilities.
5. Open the tools list, verifying `get_ticket`, `close_ticket`, and their JSON Schemas.
6. Test resources/prompts only if the server advertises those capabilities; do not treat unadvertised optional features as errors.

### Part B — Positive/Negative Tools

1. Call `get_ticket` with `ticketId="SUP-1001"`, verifying Unicode in the summary.
2. Call `get_ticket` with missing `ticketId`, wrong type, and a non-existent ID.
3. Call a non-existent tool and observe the error layer received.
4. Check that the response sets `isError` or returns a JSON-RPC error appropriately.
5. Verify `get_ticket` does not return API keys, secrets, or unauthorized customer emails.
6. Test `close_ticket` strictly on fake data once authorized/confirmed; replay with the **same idempotency key** and count actual updates.

### Part C — Resources/Prompts and Transport Faults

1. Test `resources/list` and `resources/read` with valid/invalid URIs.
2. Test `prompts/list`/`prompts/get` with valid and missing arguments.
3. Test wrong endpoints, invalid tokens, and missing tokens (if HTTP is protected).
4. Use the test harness/environment to inject a timeout or stop the server mid-tool-call.
5. Classify whether each error belongs to **transport**, **JSON-RPC**, or **tool business**.
6. Reconnect and confirm fresh catalog/session state without stale results.

### Part D — Report and Hand Off to ChatClient

Create a report following this template:

```text
Environment:          test-only
Inspector version:    version used
MCP server version:   support-mcp-lab build
Transport:            Streamable HTTP
Initialize:           PASS/FAIL
tools/list:           PASS/FAIL
get_ticket success:   PASS/FAIL
negative args:        PASS/FAIL
close_ticket replay:  PASS/FAIL, count of business effects
resources/read:       PASS/FAIL/NOT_SUPPORTED
prompts/get:          PASS/FAIL/NOT_SUPPORTED
timeout recovery:     PASS/FAIL
security & privacy:   PASS/FAIL
open issues:          short summary + redacted trace refs
```

Once independent MCP layers PASS, integrate the same server into Spring AI MCP Client and `ChatClient`. If `ChatClient` still does not call `get_ticket`, check **request-scoped callbacks, model tool calling, prompts, and mapping** rather than assuming the server is broken.

**Acceptance criteria:** learners can prove the server works independently of `ChatClient`, distinguish error layers, protect data and permissions, recognize Inspector's limits, and turn manual checks into automatable test cases.

## 25. Takeaways

**MCP Inspector is a developer/debugging MCP client that lets you verify an MCP Server independently of Spring AI `ChatClient` and LLM behavior.** Start from transport and `initialize`, check capabilities, `tools/list`, `tools/call`, `resources/read`, and `prompts/get`; test both valid and invalid inputs, inspecting the JSON-RPC envelope, `CallToolResult.isError`, `content`/`structuredContent`, UTF-8, permissions, and sessions.

**One successful Inspector run proves only the Inspector → MCP Server test path under those specific conditions—it does not prove `ChatClient` registered callbacks, the model will choose the tool, or the app handles responses properly.** Use it to isolate failures; then add MCP Client SDK integration tests, callback/`ChatClient` tests, and end-to-end tests. For side-effecting tools, test only in safe environments with proper permissions/idempotency and verify **real business effects**, not just UI messages.
