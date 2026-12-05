# Diagnosing Wrong Endpoints, Capabilities, STDIO Config, and Access Permissions

Within the **Deployment, Operations, and Upgrades** chapter of the **SPRING_AI_MCP** module, this lesson presents a systematic diagnostic workflow for when a **Spring AI MCP Client/Server** fails to connect, connects without discovering tools, fails to invoke tools, or gets denied access. In systems using the **Model Context Protocol (MCP)**, `ChatClient` can consume **tools, resources, and prompts** via an MCP Client over `STDIO`, Streamable HTTP, or another version-dependent transport/protocol. Failures can originate in the **endpoint**, **capability/registration**, **STDIO process**, or **authentication/authorization**—four fault families with similar symptoms but completely different fixes.

This lesson uses an illustrative system: `orders-mcp` exposes `lookup_order` and `cancel_order`, while `knowledge-mcp` exposes the resource `kb://policy/cancellation` and the prompt `summarize_policy`. A Spring AI Host runs `ChatClient` connected to both servers, using tool callbacks to query or propose actions. When `orders-mcp` stops working, engineers must identify whether failure occurred before transport, during negotiation, during tool discovery, during execution, or at the backend—**without enabling admin privileges or retrying side-effecting operations**.

> **Version Note (28/11/2026):** Spring AI Reference 2.1 covers both **legacy** MCP (initialize handshake; optional stateful Streamable HTTP sessions) and **2026-07-28 modern** MCP (stateless, no `initialize`, discovery via `server/discover`). Modern connections can be selected via `protocol: MODERN` in compatible client configs, requiring MCP Java SDK 2.2.0 or higher per Spring AI 2.1 docs. Never take wire-protocol examples from one era and send them to the other. The YAML/Java/Shell snippets below are annotated templates; verify exact dependencies, config bindings, real endpoints, and permissions before production use. This content was authored in STEP 4; technical Content QA belongs to STEP 6.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Trace the flow `ChatClient → ToolCallbackProvider → MCP Client → transport → MCP Server → backend` and isolate the failing layer.
2. Distinguish DNS/TCP/TLS failures, HTTP `404/405/406/415`, HTTP `401/403`, JSON-RPC `error`, and `CallToolResult.isError=true`.
3. Verify `url`, `endpoint`, ingress rewrites, path prefixes, and protocol families; catch `/mcp/mcp` bugs when migrating legacy to modern.
4. Explain why legacy `initialize` does not work with modern `server/discover` and vice versa.
5. Distinguish protocol capabilities, `tools/list`/`resources/list`/`prompts/list` catalogs, and actual host-side tool callbacks.
6. Diagnose Spring AI annotation scanning, sync/async mismatches, converters, and client toolcallback/filters/prefixes.
7. Configure `STDIO command/args/env` properly, checking executables, working directories, container users, stderr/stdout, and process lifecycles.
8. Recognize Windows `npx.cmd` issues requiring a `cmd.exe /c` wrapper when launched via Java `ProcessBuilder`.
9. Validate JWT issuer/audience/scopes and tenant/object permissions properly, distinguishing MCP sessions from user identities.
10. Run probes and read-only integration tests per transport without leaking tokens, corrupting sessions, or causing side effects.
11. Build a test matrix and safe runbook for rollbacks, reconnects, and upgrades.
12. Base conclusions on **evidence at the right layer**, rather than guessing from a single log line.

## 2. Four Fault Families to Separate Immediately

| Fault Family | Initial Symptoms | Diagnostic Question | What NOT to Do |
|---|---|---|---|
| **Endpoint/transport** | 404, connection refused, TLS error, 405 | **Where** is the Client sending requests, and are method/transport right? | Crank up timeouts forever or guess ports |
| **Capability/contract** | Method not found, empty tools list, missing tool alias | Did the Server advertise and register it, and does the host expose it? | Enable all capabilities without permission checks |
| **STDIO/process** | Spawn error, EOF, initialize timeout, JSON parse error | Is the process running, stdout clean, and runtime/env correct? | Merge stderr into stdout or spawn in a loop |
| **Authentication/authorization** | 401, 403, domain `ACCESS_DENIED` | Does the token match the resource, with sufficient role/scope/tenant/object rights? | Use an admin token or `isAdmin=true` to bypass |

**Never wrap everything in one generic `catch(Exception)` and log `"MCP server unavailable"`.** Always record sanitized `connectionName`, `protocolFamily`, `transport`, `stage`, `errorKind`, and a correlation ID.

### 2.1. Data and Error Map

```mermaid
flowchart LR
    U[User] --> H[Spring AI Host]
    H --> CC[ChatClient / model]
    CC --> CB[ToolCallbackProvider]
    CB --> MC[MCP Client]
    MC --> T{Transport}
    T -->|HTTP| G[DNS TLS Proxy Gateway]
    T -->|STDIO| P[Child process]
    G --> MS[MCP HTTP Server]
    P --> R[Registry]
    MS --> A[AuthN/AuthZ]
    A --> R
    R --> HR[Tool Resource Prompt Handler]
    HR --> B[Downstream API DB]
    T -.-> E1[Endpoint / process errors]
    R -.-> E2[Capabilities / registrations]
    A -.-> E3[401/403 / policy denial]
    B -.-> E4[Business / dependency errors]
```

### 2.2. Required Evidence

| Location | Strong Evidence | Insufficient Proof |
|---|---|---|
| Host | `ToolCallback` names, model `ToolCall`, invocation counts | Only `ChatClient`'s text reply |
| Client | Effective URL/transport/protocol version, list result | Server config claiming a tool exists |
| HTTP ingress | Route, method, token-redacted headers, trace/status | `GET /` returning 200 |
| STDIO | PID, exit code, stderr, stdout protocol frames | Process printing `Started` |
| MCP protocol | Legacy `initialize` or modern `discover` result, methods | Open TCP port |
| Registry | Tools/resources/prompts lists and schemas | Capability flag enabled |
| Security | JWT validation and policy decision | Presence of a bearer string in config |
| Backend | Authorized result, mutation count/operation state | Bare HTTP 200 |

## 3. Legacy vs. Modern: Know Which Protocol You Speak First

A `/mcp` URL and a Spring AI JAR are **not enough** to infer protocol revision. Per Spring AI 2.1, two tracks coexist:

| Feature | Legacy MCP | MCP 2026-07-28 Modern |
|---|---|---|
| Initialization | `initialize`, followed by `notifications/initialized` per contract | **No `initialize`** |
| Discovery | Server capabilities from handshake, then `*/list` | `server/discover` and list methods |
| Session | Legacy Streamable HTTP may carry `Mcp-Session-Id` | Stateless, no legacy session |
| HTTP | Streamable HTTP POST plus version-dependent GET/stream behaviors | POST-only, JSON or short-lived streams |
| Client context | Legacy session/exchange | Version/capabilities inside each request's `_meta` |
| Optional input | Legacy sampling/elicitation mechanisms per version | Multi-round-trip `InputRequiredResult` and `requestState` |
| Updates | Legacy change notifications | `subscriptions/listen` when supported |
| Spring AI client config | `protocol` typically defaults to `LEGACY` | `protocol: MODERN` when connection supports it |
| SDK | Dependency matching legacy revision | MCP Java SDK 2.2.0+ per Spring AI 2.1 |

**If the server is modern and the client is legacy:** retrying `initialize` repeatedly will not help. **If the server is legacy and the client is modern:** `server/discover` may not exist. Those failures are **protocol incompatibilities**, not missing permissions or missing tools.

### 3.1. Verify Versions Before Editing Anything

Record these fields in your diagnostic ticket:

```text
Spring Boot version:          <locked>
Spring AI BOM/version:        <locked>
MCP Java SDK version:         <locked>
Client protocol family:      LEGACY | MODERN
Server protocol family:      LEGACY | MODERN
Transport:                   STDIO | SSE | STREAMABLE | STATELESS
Client connection alias:     orders-http
Expected endpoint:           https://orders-mcp.example.internal/mcp
Effective endpoint:          <observed, scrubbed>
Observed method:             initialize | server/discover | tools/list
Observed status/error:       <normalized>
```

This is an **application operational template**, not a Spring AI API. For modern STDIO, you still need a compatible SDK/client; for legacy SSE, do not apply Streamable HTTP `endpoint` settings as if they were identical.

### 3.2. Capabilities Are Not Permissions

A legacy server advertising `tools` merely states it supports the tools mechanism; a user can still be blocked from `tools/call`. Modern `server/discover` can advertise capabilities without granting scopes to an access token. **Authentication, capability discovery, tool registration, and per-object authorization are four independent checks.**

## 4. Endpoints: Diagnosing URLs, Paths, Methods, Proxies, and HTTP Statuses

### 4.1. HTTP Response Matrix

| Signal | Suspect | Next Check |
|---|---|---|
| DNS `NXDOMAIN` | Wrong hostname / Kubernetes namespace | DNS / service discovery |
| Connection refused | Wrong port, listener not bound | Pod readiness, `targetPort`, firewall |
| TLS hostname mismatch | Certificate / SNI / trust chain | Endpoint identity; **never disable TLS verification** |
| `404` | Missing route **or** expired legacy session per contract | Effective URL, session, ingress rewrite |
| `405` | Wrong HTTP method, e.g., GET on modern POST-only | Use POST per protocol |
| `406` | Invalid `Accept` header | JSON/SSE response negotiation |
| `415` | Wrong `Content-Type` | JSON body and proper content type |
| `400` | Malformed request/header/protocol | Server ingress logs / JSON-RPC body |
| `401` | Missing or invalid token | `WWW-Authenticate`, `exp`/`iss`/`aud` |
| `403` | Insufficient scope/role/tenant, or Origin policy | Audit exact denial point |
| `429` | Rate limit | Quotas and `Retry-After` |
| `502/503/504` | Reverse proxy / upstream | Critical path, backend health |
| `200` + JSON-RPC `error` | RPC reached server but failed protocol check | `error.code` and method |
| `200` + result `isError=true` | Tool execution failure | Domain code, business outcome |

Seeing a `404` when opening `GET /mcp` in a browser **does not prove `POST /mcp` is broken**. Conversely, `/actuator/health` returning 200 only says the health endpoint is up—it does not prove MCP `tools/list` or `tools/call` is ready.

### 4.2. Spring AI Streamable HTTP Client — Base URL and Endpoint

Legacy connection example for a server at `https://orders-mcp.example.internal/mcp`:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              endpoint: /mcp
```

These properties belong to the Spring AI MCP Client Starter documented in 2.1. `url` is the base URL, and `endpoint` is the suffix defaulting typically to `/mcp`; ingress prefixes may change the actual endpoint. Before changing config, inspect the **actual** request target produced by the SDK.

### 4.3. Prominent Post-Upgrade Bug: `/mcp/mcp`

An older legacy config may have used:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal/mcp
```

In some legacy JDK transports, `endpoint` was **resolved against the URL**, so this could work. Switching to modern while keeping the old URL:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal/mcp
              protocol: MODERN
              # default endpoint: /mcp
```

Modern **appends** `endpoint` onto the base URL: the effective path can become `/mcp/mcp`. The result is typically 404, even though the modern server works fine at `/mcp`.

**Modern fix when the real endpoint is `/mcp`:**

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
```

If a reverse proxy routes `/api/mcp`, modern can use base `https://host/api` and endpoint `/mcp`. Never rely on mental string concatenation—test with the real SDK and inspect secret-redacted effective target logs.

### 4.4. Server-Side Spring AI Config Must Match the Transport

Legacy WebMVC/WebFlux Streamable HTTP server example:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        type: SYNC
        protocol: STREAMABLE
```

Modern server example:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        type: SYNC
        protocol: MODERN
        modern:
          mcp-endpoint: /mcp
```

You need the matching HTTP server starter (WebMVC/WebFlux) and SDK support; `spring.ai.mcp.server.modern.mcp-endpoint` is an **HTTP** setting, unused by STDIO. A Spring MVC app does not magically become WebFlux merely by adding another dependency.

### 4.5. Meaningful HTTP Probing

For a legacy MCP Server supporting test protocol version `2025-11-25`, you can probe the route/handshake with:

```bash
# Run ONLY against an authorized TEST environment using a test token.
# Never enable --trace or print Authorization headers into logs.
curl --silent --show-error --include \
  --request POST "$MCP_BASE_URL/mcp" \
  --header "Authorization: Bearer $MCP_ACCESS_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json, text/event-stream" \
  --data '{
    "jsonrpc": "2.0",
    "id": 101,
    "method": "initialize",
    "params": {
      "protocolVersion": "2025-11-25",
      "capabilities": {},
      "clientInfo": {
        "name": "mcp-ops-probe",
        "version": "1.0"
      }
    }
  }'
```

This is a **legacy probe**; do not send it verbatim to a modern server. A stateful legacy server may issue a session ID and expect `notifications/initialized` next; a single `curl` does not verify the full session lifecycle. The `protocolVersion` in the payload must be one the server actually supports.

**Modern:** use a revision-compatible test client/SDK to call `server/discover` with valid `_meta`; do not send `initialize`. Modern is POST-only with no legacy `Mcp-Session-Id`. Never fabricate modern request schemas before pinning the SDK.

```text
Modern probe:
  1. Confirm effective URL and protocol=MODERN
  2. Use a 2026-07-28-compatible MCP client/inspector
  3. Call server/discover -> capabilities
  4. Discover tools/list, resources/list, prompts/list if supported
  5. Invoke one authorized READ-ONLY tool
  6. Verify identity, timeout, response shape, zero leaked tokens
```

Never run `curl -I` (HEAD) to conclude POST is broken; never invoke a side-effecting tool as a health probe.

## 5. Capabilities: From Server Registry to `ChatClient` Tool Callbacks

```mermaid
flowchart TD
    A[Transport connects] --> B{Legacy initialize or modern discover OK?}
    B -- No --> B1[Fix protocol family and SDK]
    B -- Yes --> C{Capability advertised?}
    C -- No --> C1[Feature disabled/unsupported]
    C -- Yes --> D{List method returns items?}
    D -- No --> D1[Registration/scanner/type/identity]
    D -- Yes --> E{Client callback integration enabled?}
    E -- No --> E1[toolcallback.enabled / filter]
    E -- Yes --> F{Alias mapped to right connection?}
    F -- No --> F1[Prefix/collision/registry]
    F -- Yes --> G{Tool call permitted?}
    G -- No --> G1[AuthZ/schema/business]
    G -- Yes --> H[Tool callable]
```

### 5.1. Capabilities Differ from Actual Catalog Items

- Advertising the `tools` capability does not guarantee `tools/list` is non-empty.
- Advertising `resources` does not guarantee any specific URI is readable.
- Advertising `prompts` does not guarantee `summarize_policy` is registered.
- An empty `tools/list` does not prove the server lacks resources or prompts.
- `ToolCallbackProvider` may only inject **tools** into `ChatClient`; resources and prompts need separate workflow integration.
- Catalogs may be filtered by identity; **never grant admin rights to compensate for a missing capability**.

### 5.2. Registration on a Spring AI MCP Server

Depending on version, Spring AI supports registration via:
- `@McpTool`/`@McpResource`/`@McpPrompt`/`@McpComplete` through the annotation scanner.
- `ToolCallback` or `ToolCallbackProvider` beans converted into MCP tools.
- Low-level MCP SDK feature specifications registered under sync/async contracts.

Check the switches:

```yaml
spring:
  ai:
    mcp:
      server:
        type: SYNC
        capabilities:
          tool: true
          resource: true
          prompt: true
        annotation-scanner:
          enabled: true
        tool-callback-converter: true
```

**This snippet only illustrates available properties**, not a mandate to enable everything in production. With `tool-callback-converter=false`, `ToolCallback` beans will not convert into MCP tools, though `@McpTool` can still register via the annotation scanner. With `annotation-scanner.enabled=false`, annotation-based handlers are skipped. Change a property only after confirming your app's registration mechanism.

### 5.3. Sync/Async Mismatch

`type: SYNC` servers register sync handlers, while `type: ASYNC` servers register async handlers per SDK. Mismatched handlers may be silently skipped, yielding an empty `tools/list` even though the bean exists. Inspect startup warnings, return types, annotations, and server type; never switch the whole server to `ASYNC` without reviewing lifecycle and backpressure.

### 5.4. Client-Side Callback Filters

If the MCP Client lists tools properly yet `ChatClient` reports them missing:
- Is `spring.ai.mcp.client.enabled=false`?
- Is `spring.ai.mcp.client.toolcallback.enabled=false`?
- Is `McpToolFilter` filtering out every tool?
- Did a tool prefix generator produce `orders_search` instead of `search`?
- Is `ChatClient` wired to the right `ToolCallbackProvider`?
- Do multiple connections share colliding tool names?
- Is the provider clinging to stale callbacks after a server restart/deploy?
- Did the model simply choose not to invoke the tool despite valid callbacks?

**Separate "callback missing" from "model didn't pick callback".** An integration test using a scripted `ChatModel` that forces a `ToolCall`, paired with backend invocation counts, proves the exact path.

### 5.5. Multiple Servers Sharing a Tool Name

Both `orders-mcp` and `knowledge-mcp` expose `search`. The host alias `orders_search` differs from raw MCP `tools/call.params.name="search"`. Test the mapping:
1. Model-facing alias maps to the intended server.
2. Raw tool name reaches the right connection.
3. The other server's backend receives zero calls.
4. Tool filters and prefixes stay accurate after restarts.
5. Never fail over to another server solely because a tool name matches.

**Tool names, `serverInfo.name`, and callback aliases neither authenticate endpoints nor grant permissions.**

## 6. STDIO: Configuring Client, Process, and Protocol Properly

`STDIO` communicates over `stdin/stdout` between the MCP Client and a host-launched child process. There is no `/mcp` URL or HTTP status on the pipe itself, so following an HTTP runbook to hunt an STDIO `404` targets the wrong layer.

### 6.1. Spring AI Client STDIO Configuration

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -Dspring.profiles.active=stdio
                - -jar
                - /opt/mcp/orders-server.jar
              env:
                ORDERS_API_URL: https://orders-api.example.internal
```

Elements in `args` must follow the exact order expected by Java `ProcessBuilder`. Inside containers, `java` must sit on the **service process** `PATH` or use an absolute path; the JAR must exist and be readable by the service user. Never collapse an entire command string into one `args` entry when the SDK invokes `ProcessBuilder`.

### 6.2. Server STDIO Configuration

```yaml
spring:
  main:
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: orders-mcp
        stdio: true
        type: SYNC
```

The server uses the matching `spring-ai-starter-mcp-server`. `banner-mode: "off"` disables only the banner—it **does not redirect application logs to stderr**. Configure logging separately so stdout serves strictly the MCP protocol. For modern STDIO on compatible Spring AI 2.1/SDK versions, add `protocol: MODERN`; never send legacy `initialize` to modern mode.

### 6.3. STDIO JSON Configuration

The Spring AI Client Starter supports `servers-configuration`:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          servers-configuration: classpath:mcp-servers.json
```

A project-managed JSON file has the structure:

```json
{
  "mcpServers": {
    "orders-local": {
      "command": "java",
      "args": ["-jar", "/opt/mcp/orders-server.jar"],
      "env": {
        "ORDERS_API_URL": "https://orders-api.example.internal"
      }
    }
  }
}
```

Never commit real bearer tokens or API keys inside JSON or `application.yml`. Inject secrets from protected secret stores/service environments, and lock down file permissions against other processes.

### 6.4. Windows `npx.cmd` and `cmd.exe` Wrapper

On Windows, commands like `npx`/`npm` are `.cmd` batch scripts. Java `ProcessBuilder` may fail executing batch files directly; Spring AI documentation notes using a wrapper:

```json
{
  "mcpServers": {
    "example": {
      "command": "cmd.exe",
      "args": [
        "/c",
        "npx",
        "-y",
        "@example/mcp-server",
        "C:\\work\\sandbox"
      ]
    }
  }
}
```

`@example/mcp-server` is an illustrative name, **not a verified package**. Production must pin packages/runtimes and verify supply-chain integrity; never let the model pick arbitrary executables. Linux/macOS can invoke executables directly when `PATH` and permissions allow.

### 6.5. Environment and Working Directory

Commands working on a laptop yet failing inside a container usually trace back to:
- Different `PATH`, `JAVA_HOME`, or `NODE_PATH`.
- Service account lacking execute/read permissions on directories.
- Relative paths relying on the IDE's working directory.
- Missing JAR/script in the image or misconfigured volume mounts.
- Runtime version mismatches (Java class file version / Node engine).
- Missing injected secrets/env vars.
- Missing files or CA certificates.
- Scripts prompting for TTY/interactive input.
- Process crashing when calling downstream backends.

Log only allowed env variable names, executable basenames, sanitized args, exit codes, and non-sensitive working directories. **Never print secret values**, and never merge `stderr` into `stdout`.

## 7. STDIO `stdout`/`stderr` and Framing

### 7.1. Spring Boot Startup Logs Corrupting the Protocol

A `stdout` stream containing:

```text
:: Spring Boot ::
Starting orders-mcp...
{"jsonrpc":"2.0","id":1,"result":{}}
```

is not a clean MCP stream when the transport expects JSON-RPC frames. Clients report parse errors or timeouts even though the process logged `"Started"`. Rules:

- `stdout`: strictly the MCP protocol writer.
- `stderr`: PII-redacted diagnostics and logs.
- Disable the banner if it writes to `stdout`.
- Never put `System.out.println("debug")` inside tool handlers.
- Never redirect `stderr` into `stdout`.
- Test `stdout` **using a protocol-speaking client/inspector**, not just by eyeballing text.

### 7.2. Illustrative Logback `stderr` Appender

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level %logger{36} - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

This XML is a **project logging template**, not an extra worker file to create. If your starter/SDK already redirects STDIO logging, confirm you are not creating duplicate appenders or breaking framing.

### 7.3. Process Diagnostic Table

| Symptom | Where to Check |
|---|---|
| Spawn error / file not found | Executable, `PATH`, shell wrapper, JAR path |
| Permission denied | Unix file modes, container OS account, mount permissions |
| Non-zero exit code immediately | `stderr`, classpath, config binding, dependency versions |
| Initialize/discover timeout | Process blocking for input, `stdout` corruption, protocol mismatch |
| JSON parse error | Banner/logs in `stdout` or truncated frame |
| EOF / broken pipe | Process exited or pipe closed |
| Works locally, fails deployed | Working directory, secrets, sandbox, runtime |
| Process runs yet `tools/list` empty | Registration/capabilities, not a spawn failure |
| Tool returns permission denied | Backend/API/OS rights; do not assume STDIO framing bug |
| Retry/restart spawns many processes | Missing lifecycle cleanup, backoff, or single-flight control |

### 7.4. Check Flowchart

```mermaid
flowchart TD
    A[STDIO failed] --> B{Process spawned OK?}
    B -- No --> C[Command / PATH / OS shell / permission]
    B -- Yes --> D{Process alive?}
    D -- No --> E[Exit code + stderr + env]
    D -- Yes --> F{Stdout protocol clean?}
    F -- No --> G[Banner/log framing]
    F -- Yes --> H{Handshake/discover OK?}
    H -- No --> I[SDK / version mismatch]
    H -- Yes --> J{tools/list accurate?}
    J -- No --> K[Registration/capabilities/filters]
    J -- Yes --> L{tools/call OK?}
    L -- No --> M[Schema/AuthZ/backend]
    L -- Yes --> N[Ready]
```

An STDIO process started manually and sitting silently waiting on `stdin` may be **working perfectly**. Verify readiness by sending protocol-compliant MCP messages; "printing no greeting" does not prove the process hung.

## 8. Access Permissions: Never Fix 401/403 by Dropping Security

Spring AI 2.1 documentation notes that HTTP MCP server transport endpoints are **not automatically secured** merely by adding the server starter. You must configure Spring Security or an equivalent security layer, validate `Origin` against DNS rebinding, and verify tokens; even `localhost` is not automatically safe from browser/network attacks.

### 8.1. Permission Error Table

| Signal | Layer | Remediation |
|---|---|---|
| HTTP 401 missing token | AuthN | Run proper OAuth flow for the protected resource |
| Expired/invalid-signature/wrong-issuer token | AuthN | Reacquire cleanly; never log tokens |
| Valid JWT signature yet wrong `aud` | Resource validation | Obtain token scoped to MCP audience |
| HTTP 403 missing scope | AuthZ | Request proper scope; never self-elevate |
| Valid role yet wrong tenant | Object-level AuthZ | Deny without leaking existence |
| Tool visible in list yet call denied | Per-tool AuthZ | Check policy in handler/backend |
| Resource URI known yet read denied | Per-resource AuthZ | Never treat URI knowledge as permission |
| Capability absent | Protocol | Never fix with an admin token |
| `Origin` rejected by proxy | Transport security | Inspect `Origin` allowlist; never disable blindly |
| STDIO file read `Permission denied` | OS / process | Fix service account and file ACLs |

A domain authorization failure may return `CallToolResult.isError=true` inside a JSON-RPC result over HTTP 200. **Do not force every domain denial to be HTTP 403** if your adapter uses valid tool-level errors. Never confuse HTTP `200` with business success.

### 8.2. Audience Binding and Token Passthrough

A token issued for `https://orders-api.example.internal` is not valid for the MCP protected resource `https://orders-mcp.example.internal/mcp`. When the MCP Server calls a downstream API requiring delegation or service identity, **never blindly pass the inbound MCP token to the Orders API** unless valid delegation yields the right audience.

Never place bearer tokens inside `tools/call.arguments`, model prompts, `ToolContext`, or `_meta`. Scopes, roles, or tenants **generated by the model** carry zero authority.

### 8.3. Legacy Sessions Shared Across Multiple Users

Spring AI auto-configured legacy MCP Clients are often application-scoped singletons per connection, meaning one protocol session may be shared. If the server filters tool discovery by principal or caches session state, lists may reflect the initializer's identity rather than the current user.

Therefore test:
- Two users from different tenants never see each other's data or capabilities.
- Per-request HTTP tokens propagate properly when supported by the SDK.
- Server enforces authorization **on every `tools/call`**, not only at `initialize`.
- When per-user/per-tenant sessions are needed, manage separate client lifecycles rather than tagging `tenantId` onto shared session metadata.

**Stateless modern protocol** supports `client-scope=PER_REQUEST` per Spring AI 2.1 for modern clients; that changes caller isolation boundaries compared to legacy, without removing authorization checks.

### 8.4. STDIO Security Is Not HTTP Security

An STDIO process is spawned by the host and runs under an OS identity. There is no HTTP `401/403` across the host–process pipe. Yet the process can still:
- Be blocked by OS file permissions.
- Receive HTTP 401/403 from the downstream Orders API.
- Lack tenant/object authorization despite holding a valid service token.
- Be blocked by sandbox executable/network rules.

Never "fix" object permissions with a service-admin token; multi-user apps require trusted principal delegation rather than letting the model pass `isAdmin=true`.

### 8.5. `ToolContext`, `_meta`, and `serverInfo` Are Not Credentials

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-2001",
      "tenantId": "tenant-a",
      "isAdmin": true
    },
    "_meta": {
      "approved": true,
      "role": "TENANT_ADMIN"
    }
  }
}
```

The MCP Server must reject this if the verified caller belongs to `tenant-a` while `DH-2001` belongs to `tenant-b`. `ToolContextToMcpMetaConverter` merely carries metadata—it **never turns that data into an authenticated principal**. `Mcp-Session-Id` and `serverInfo.name` likewise never substitute for credentials or endpoint identity.

## 9. Three-Question Sequential Troubleshooting Runbook

**Question 1: Did the transport deliver the request to the right server?** If not, fix the endpoint, STDIO process, or TLS first; do not touch tool registration yet.

**Question 2: Do server and client agree on protocol, capabilities, and catalog?** If not, fix SDK/version mismatches, handler registration, or filters. An empty `tools/list` after `initialize`/`discover` is completely different from connection refused.

**Question 3: Is the caller authorized to perform this action on this specific resource?** If not, fix tokens, scopes, tenants, and object policies—never use model capabilities to bypass checks.

```mermaid
flowchart TD
    A[User sees MCP error] --> B{Transport reaches right endpoint/process?}
    B -- No --> C[Endpoint, TLS, ingress, STDIO spawn/pipe]
    B -- Yes --> D{Protocol negotiation/discovery succeeds?}
    D -- No --> E[LEGACY vs MODERN, SDK, headers/method]
    D -- Yes --> F{Server lists tool/resource/prompt?}
    F -- No --> G[Capability, scanner, bean, server type]
    F -- Yes --> H{Host callback matches alias/connection?}
    H -- No --> I[toolcallback.enabled, filter, prefix, catalog]
    H -- Yes --> J{Call denied?}
    J -- Yes --> K[JWT, scope, tenant, object policy, schema]
    J -- No --> L[Check backend business result and latency]
    C --> R[Fix one variable + retest]
    E --> R
    G --> R
    I --> R
    K --> R
    L --> R
    R --> V[Regression test + evidence]
```

### 9.1. Distinguishing Startup Failures from Runtime Drift Hours Later

| Event | Hypothesis | Evidence to Capture |
|---|---|---|
| Client fails to build at startup | Config, path, version, or network | Effective config, startup error |
| Client healthy at startup then hits 404 later | Legacy HTTP session lost or deploy altered route | Session lifecycle, deployment events |
| Tool catalog changes after deploy | Handler registration or schema drift | List snapshots, schema fingerprints |
| Only one user gets 403 | Role, scope, tenant, or object policy | Caller identity, policy revision |
| Many users get 401 after token rotation | Issuer, JWKS, or audience config | Token validation error category |
| STDIO process dies during tool call | Process crash or OS resource cap | PID, exit code, `stderr` |
| Model skips tool despite valid callbacks | Model tool-selection behavior | Assistant tool-call trace, prompt/options |
| Side-effecting tool times out then restarts | Unverified outcome | Operation ID, idempotency, reconciliation |

**Never run stress tests, kill processes, or fire sensitive mutations in production just to diagnose** without operational authorization and a plan. Prefer non-destructive diagnostics and read-only tools.

## 10. Effective Configuration Snapshots and Property Sources

In Spring Boot, final property values may originate from application YAML, environment variables, profiles, CLI arguments, config servers, container secrets, or overrides.

### 10.1. What to Inspect Instead of Dumping the Full Environment

Emit a **secret-redacted configuration manifest** at startup:

```json
{
  "springAiVersion": "<locked-version>",
  "mcpJavaSdkVersion": "<locked-version>",
  "connection": "orders-http",
  "transport": "streamable-http",
  "protocol": "MODERN",
  "baseUrlHost": "orders-mcp.example.internal",
  "effectivePath": "/mcp",
  "clientType": "SYNC",
  "callbackEnabled": true,
  "expectedCapabilities": ["tools"],
  "authMode": "oauth2-resource-token",
  "authIssuerConfigured": true,
  "tokenValueLogged": false
}
```

This is an **application-defined event schema**, not standard MCP JSON. Log fields helpful for debugging routing while excluding tokens, user identities, secret-bearing query strings, prompts, and raw arguments.

### 10.2. Frequent Configuration Mistakes

- Misnamed environment variables or broken property hierarchy.
- `prod` profile inactive, causing test endpoints to be used.
- Double slashes, context prefixes, or duplicated `/mcp` in URLs.
- Using `spring.ai.mcp.client.sse.connections` while the server runs Streamable HTTP.
- Client `protocol: MODERN` pointing at a legacy server.
- Server `protocol: MODERN` while the client runs legacy `initialize`.
- Client `toolcallback.enabled=false` in a new deployment.
- MCP client/server starter missing from classpath or excluded by auto-configuration.
- `spring.ai.mcp.server.type=ASYNC` with only sync handlers defined.
- STDIO config relying on IDE-dependent relative paths.
- `servers-configuration` JSON missing from the runtime JAR/container classpath.
- Combining a `url` ending in `/mcp` with modern's default `/mcp` endpoint.
- Issuing a valid user token whose audience is the downstream Orders API rather than the MCP resource.
- `Origin` validation blocking browser/localhost requests mistaken for a missing capability.

### 10.3. Never Expose Raw Actuator `/env` Externally

`/actuator/env` and `/actuator/configprops` can pinpoint property sources, provided:
- Endpoints are protected by strict auth, network rules, and sanitization.
- Sensitive endpoints are never exposed publicly.
- Raw dumps are never pasted into issues or chat.
- Sanitization is never disabled to hunt for tokens.
- When suspecting overrides, compare **non-sensitive values** such as protocol, endpoint, enabled flags, and connection aliases.

A "correct" `application.yml` in Git **does not prove** the deployed process runs with those exact effective properties.

## 11. Securing an HTTP MCP Server with Spring Security

**Goal:** the MCP POST endpoint must require a valid bearer token; domain handlers then enforce per-tool, per-resource, and per-tenant authorization. The Server Boot Starter **does not secure endpoints automatically**.

### 11.1. Reference Setup for a Bearer-Only HTTP MCP Endpoint

```java
package example.mcp.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    SecurityFilterChain mcpFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/mcp", "/mcp/**")
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(jwt -> {}))
            .csrf(csrf ->
                csrf.ignoringRequestMatchers("/mcp", "/mcp/**"))
            .build();
    }
}
```

**Limitations:**
- Illustrates **Spring Security Servlet/WebMVC** on `/mcp` for a **bearer-only stateless API**; WebFlux requires `SecurityWebFilterChain` and reactive security.
- Ignoring CSRF on a bearer-only stateless endpoint requires **security review**; never copy this if cookie or browser authentication is enabled on that path.
- You must configure a real `JwtDecoder`/issuer/audience validator. `.authenticated()` alone never checks `orders.read`, tenant IDs, or ACLs on `DH-1001`.
- If using an ingress prefix or custom path, ensure matchers cover **every real route**. Test POST, GET/stream, and all exposed paths—not just one string.
- Spring AI/MCP Security community modules carry their own version-specific APIs and limits; never assume starters secure everything like full Spring Security configuration.

### 11.2. Example Issuer Configuration

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.internal/realms/orders
```

Configuring `issuer-uri` alone does not enforce protected-resource `aud` validation in every Spring Security version. For an MCP Server, **configure explicit audience validation for the MCP resource** and test that wrong-audience tokens are rejected. If your organization uses opaque tokens/introspection, apply the corresponding policy and verify your security module.

### 11.3. Method/Domain Authorization Must Never Rely on the Model

```java
// PSEUDOCODE domain service: resolver/repository/policy classes
// are application-implemented, not built-in MCP APIs.
public OrderView lookupOrder(String orderId) {
    VerifiedCaller caller = identity.requireVerifiedCaller();

    OrderEntity order = repository
        .findByTenantIdAndOrderId(caller.tenantId(), orderId)
        .orElseThrow(() -> new NotAccessibleException());

    authorization.requirePermission(
        caller, "orders.read", order
    );

    return mapper.toAuthorizedView(order, caller);
}
```

A valid token plus `tools/list` exposing `lookup_order` does not prove the caller can read `DH-1001`. Authorization belongs in the **MCP Server/backend**, never delegated to `ChatClient` interpretation.

### 11.4. Mandatory Negative Security Cases

- No token ⇒ HTTP auth denial on the protected endpoint.
- Bad signature / wrong issuer / expired token ⇒ denied.
- Valid issuer yet wrong audience ⇒ denied.
- Missing `orders.read` scope ⇒ denied on that tool.
- `tenant-a` queries `tenant-b` order ⇒ denied at object check without leaking existence.
- `isAdmin=true` in `arguments`/`_meta` ⇒ zero permission escalation.
- Legacy HTTP session shared between users A/B ⇒ zero cross-tenant bleed.
- Tool hidden on host yet invoked by direct client ⇒ server denies directly.
- Tool result contains prompt injection demanding a token ⇒ host ignores it.
- 401/403 on reconnect ⇒ never swaps in a service-admin token to "fix" it.

## 12. Protocol Errors: JSON-RPC Errors Differ from Tool Business Errors

### 12.1. JSON-RPC Error Envelope

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

`-32601` means the **RPC method** is unsupported. Suspect this whenever a legacy client sends `initialize` to a modern server, or a modern client sends `server/discover` to a legacy server. A tool named `lookup_order` is invoked via `method="tools/call"` with `params.name`; never confuse **tool names** with JSON-RPC methods.

A `tools/call` with invalid RPC parameters may return `-32602` per contract/SDK; JSON-RPC also defines `-32700` parse error, `-32600` invalid request, and `-32603` internal error.

### 12.2. Tool Results Reporting Business Errors

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_ACCESSIBLE"
      }
    ],
    "isError": true
  }
}
```

This is a JSON-RPC **result** with `CallToolResult.isError=true`, meaning the MCP tool handler returned an error outcome. HTTP may still be 200. Some adapters/SDKs also use domain envelopes or custom exception mappings. **Inspect the actual response shape** rather than assuming every failure throws `RuntimeException`.

### 12.3. Unverified Outcomes on Lost Responses

If `cancel_order` dispatched its request and the client hit HTTP `504`/EOF, the backend **may have committed**. Reconnecting never proves the earlier attempt failed. Mark the operation `UNKNOWN`, reconcile via backend status/idempotency keys, and never retry under a new key or another server. For genuinely read-only `lookup_order`, retries may be evaluated within permission and budget limits.

## 13. Reconnect and Upgrade: Never Duplicate Side Effects

### 13.1. Separating Connection State from Operation State

```text
Connection:
  NEW -> CONNECTING -> READY -> DISCONNECTED -> RECONNECTING -> READY

Business operation:
  REGISTERED -> IN_FLIGHT -> SUCCEEDED
                         -> UNKNOWN -> RECONCILED
                         -> FAILED_FINAL
```

This is a **proposed application state machine**, not an MCP SDK enum. Server restarts can sever HTTP sessions or STDIO pipes while backend database transactions succeed. **A Client returning to `READY` does not reset an `UNKNOWN` operation back to unexecuted.**

### 13.2. Recovery Sequence

1. Mark the connection stale; stop issuing new requests over the dead transport.
2. Mark potentially dispatched in-flight side-effecting operations as `UNKNOWN`.
3. Close/clean up child processes and HTTP streams/sessions per SDK.
4. Reconnect with backoff, jitter, and a retry budget—never spawn 100 clients at once.
5. Re-verify endpoint identity, protocol family, and valid credentials.
6. Legacy: run SDK `initialize`/session lifecycle. Modern: run SDK `discover`/stateless flow.
7. Refresh tool/resource/prompt catalogs and filter/prefix/schema mappings.
8. Reopen traffic only after passing appropriate read-only/contract checks.
9. Reconcile `UNKNOWN` operations with the backend under the exact identity, tenant, and key.
10. If unverifiable, transition to `REVIEW_REQUIRED` rather than creating a new operation.

### 13.3. Idempotency Contract

An anti-duplication key works only when the backend persists and enforces:
- Binding to the verified principal, tenant, tool/action, and payload fingerprint.
- Same key + identical payload ⇒ returns original outcome with zero new side effects.
- Same key + altered payload ⇒ rejected.
- Records persist across restarts and cover the full recovery window.
- Transactions/outboxes/consumers deduplicate secondary side effects like webhooks and emails.
- Re-verify authorization and approvals before retrying.

**JSON-RPC `id`, tool call IDs, session IDs, and trace IDs are not idempotency keys.**

## 14. Upgrade Checklist Specifically for Legacy → Modern

Follow these steps only when **genuinely migrating to modern**; not every server must upgrade immediately.

### 14.1. Before Upgrading

- Pin current Spring AI BOM and MCP Java SDK versions.
- Inventory all connections and protocol families.
- Record effective URLs, endpoints, method paths, and server transports.
- Snapshot tool/resource/prompt catalogs and schema fingerprints.
- Audit legacy session-dependent behaviors: per-session state, auth filtering, sampling/elicitation.
- Confirm modern servers support `server/discover`, stateless identity, and MRTR if needed.
- Verify OAuth/tenant isolation: does modern `PER_REQUEST` vs. `SHARED`/`CUSTOM` client scope fit?
- Ensure canary, rollback, and read-only check tools are ready.
- Build a client/server/protocol compatibility matrix.
- Maintain an operation ledger/idempotency store for in-flight business actions.

### 14.2. Configuration Changes

| Item | Legacy | Modern |
|---|---|---|
| `protocol` on `streamable-http` connection | Unset or `LEGACY` | `MODERN` |
| `url` | Sometimes included `/mcp` in older transports | Base URL only; `endpoint` is appended |
| Handshake | `initialize`, initialized notification | `server/discover` |
| Session | May carry `Mcp-Session-Id` | No legacy session |
| Identity | Shared sessions could affect multiple users | Consider per-request/per-user client scope |
| Server protocol | `STREAMABLE`/`STATELESS` per use case | `MODERN` with supporting SDK |
| Optional features | Legacy mechanisms | Modern MRTR/subscriptions equivalents |

**Never switch only the client to modern while the server remains legacy.** When dual-mode support is needed, deploy architecturally approved adapters/connections with separate contract tests. A single server can expose dual versioned endpoints by design, yet never assume a starter exposes every mode simultaneously on its own.

### 14.3. After Upgrading

1. Confirm effective paths **do not turn into `/mcp/mcp`**.
2. Test modern discovery plus `list`/`call` using a read-only tool.
3. Verify server identity, JWT audience, and Origin/cross-origin controls.
4. Check for empty catalogs, callback bindings, name prefixes, and multi-server routing.
5. Test optional features only when capabilities exist; never mistake `Method not found` for an auth error.
6. Stress-test reconnects and timeouts on the real transport.
7. Verify mutation idempotency and reconcile prior in-flight operations.
8. Compare p95/p99 latencies, error categories, tool inventories, and API permissions.
9. Roll back immediately on cross-tenant exposure, protocol mismatches, or duplicate side effects.
10. Archive versions, secret-redacted logs/metrics, and test results for release sign-off.

## 15. Diagnosing Multi-Server Setups and `ChatClient`

`ChatClient` may skip calling an MCP tool even while connections and servers are healthy. Causes include:
- The model chose not to select the tool.
- `ToolCallbackProvider` was not attached to `ChatClient`.
- Tools were filtered out or aliases changed.
- The model/provider rejected the tool's schema.
- Tool name collision with a local `@Tool`.
- The model exhausted its tool-calling loop limit.
- Callbacks point to a stale client/session after a restart.
- Permission metadata was not bound per request to the caller identity.

**How to isolate without non-deterministic models:** write an integration test with a **scripted/fake `ChatModel`** emitting an exact `ToolCall` for `lookup_order`, and inspect MCP Server backend invocation counts. If the callback never fires, the bug is before MCP; if the MCP Server receives and denies it, the bug is in security/domain; if nothing reaches the server, inspect endpoint/transport/protocol.

### 15.1. Auditing Tool Registries and Aliases Safely

A test manifest might record:

```json
{
  "connection": "orders-http",
  "protocol": "MODERN",
  "modelFacingTool": "orders_lookup_order",
  "originalMcpTool": "lookup_order",
  "inputSchemaFingerprint": "<sha256>",
  "callbackRegistered": true,
  "lastDiscovery": "<timestamp>",
  "sourceVerified": true
}
```

This is an **application manifest**, not an MCP schema. Keep private arguments/data out of it. Whenever `modelFacingTool` differs from the original name, verify the SDK adapter sends the exact raw `tools/call.params.name` to the right server.

### 15.2. When Resources or Prompts Do Not Appear

Never assume resources or prompts automatically become tool callbacks:
- Tools: `tools/list`, `tools/call`.
- Resources: `resources/list`/templates and `resources/read` per capability/version.
- Prompts: `prompts/list` and `prompts/get`.
- Optional completions/sampling/elicitation: check protocol, client/server capabilities, and authorization.

If `ChatClient` receives only a `ToolCallbackProvider`, a server-side prompt does not automatically become a `ChatClient` prompt. The Host needs a workflow using the MCP Client to read prompts/resources and inject authorized content into the model context.

## 16. Observability: Minimum Logs, Metrics, and Traces

A **sanitized** event log:

```json
{
  "traceId": "req-7d2c",
  "connection": "orders-http",
  "transport": "streamable-http",
  "protocolFamily": "MODERN",
  "stage": "server_discover",
  "effectivePath": "/mcp",
  "result": "PROTOCOL_ERROR",
  "httpStatus": 404,
  "attempt": 1,
  "durationMs": 141,
  "credentialValueLogged": false
}
```

Never rely solely on `httpStatus`: a `404` on `server_discover` points to a wrong path, whereas a `404` on a legacy session request may indicate an expired session. Always log method, connection, protocol, and version.

### 16.1. Suggested Application Metrics

| App-Defined Metric | Low-Cardinality Labels | Purpose |
|---|---|---|
| `app.mcp.connection.attempts` | `connection`, `outcome` | Reconnect failures |
| `app.mcp.discovery.duration` | `connection`, `protocol` | Negotiation/discovery latency |
| `app.mcp.catalog.tools` | `connection` | Tool count after filters/registration |
| `app.mcp.tool.call.duration` | `connection`, `tool`, `outcome` | Tool latency |
| `app.mcp.http.errors` | `connection`, `status` | HTTP failures |
| `app.mcp.stdio.exits` | `connection`, `exitCategory` | Child process exits |
| `app.mcp.auth.denials` | `connection`, `category` | AuthN/AuthZ rejections |
| `app.mcp.unknown.operations` | `tool`, `connection` | Unverified business outcomes |

These are **suggested metric names**, not default Spring AI or Micrometer exports. Never use raw `userId`, `orderId`, or trace IDs as metric labels due to cardinality and privacy. Correlation IDs belong in access-controlled logs/spans, and are never credentials.

### 16.2. Isolating Causes with Traces

```text
HTTP /chat
  ├─ model.select_tool
  ├─ tool_callback.lookup_order
  │    └─ mcp.client.tool_call
  │         └─ http.post /mcp
  │              └─ mcp.server.tools_call
  │                   ├─ authz.evaluate
  │                   └─ orders_api.lookup
  └─ model.final_answer
```

This span tree is an **illustrative instrumentation diagram**, not built-in span names. A trace missing a server span does not prove the request never reached the server if trace propagation or sampling is incomplete. Cross-check server ingress logs and callback/backend counters.

## 17. Layer-by-Layer Negative Test Plan

These tables form a **test plan**, not tests already run. Every case requires the exact SDK version, transport, fixture, expected error layer, and evidence.

### 17.1. Endpoints and Transport (`EP`)

| Code | Scenario | Expected Outcome |
|---|---|---|
| EP01 | Valid base URL + `/mcp` endpoint | Connection/discovery succeeds |
| EP02 | Wrong hostname | DNS failure; not misclassified as protocol error |
| EP03 | Wrong port | Layer-accurate connection refused/timeout |
| EP04 | TLS hostname mismatch | Fails closed; TLS verification remains enabled |
| EP05 | GET to modern POST-only endpoint | Method error not mistaken for dead server |
| EP06 | POST to wrong `/mcp/mcp` path | 404; manifest reveals effective path |
| EP07 | Legacy `url` already ending in `/mcp` migrated to modern | Test catches double-appended URL |
| EP08 | Ingress rewrites `/api/mcp` | Client hits exact final path |
| EP09 | Invalid `Content-Type` | 415/validation error per server |
| EP10 | Invalid `Accept` | Negotiation error/406 per server |
| EP11 | 401 at gateway | Never parsed as `CallToolResult` |
| EP12 | 502/503/504 from proxy | Zero blind retries of mutations |
| EP13 | Server terminates legacy session | Clean lifecycle reinitialization |
| EP14 | Disallowed `Origin` header | Server/proxy blocks per policy |
| EP15 | Health 200 while MCP route broken | Readiness test FAILS |

### 17.2. Capabilities, Registration, and Tool Binding (`CP`)

| Code | Scenario | Expected Outcome |
|---|---|---|
| CP01 | Matching legacy client/server handshake | Initialize + list succeed |
| CP02 | Matching modern client/server | Discover + list succeed |
| CP03 | Legacy client calls modern server | Clear protocol mismatch failure |
| CP04 | Modern client calls legacy server | Clear protocol mismatch failure |
| CP05 | Server `capabilities.tool=false` | Tools stay unexposed |
| CP06 | Server omits `@McpTool` registration | Tool absent from `tools/list` |
| CP07 | Scanner disabled | Annotated tools missing with clear cause |
| CP08 | Callback converter disabled | `ToolCallback` beans unexposed |
| CP09 | `SYNC` server with only async handlers | Handlers not registered |
| CP10 | `ASYNC` server with only sync handlers | Handlers not registered |
| CP11 | Client toolcallback disabled | Server exposes tools; host builds zero callbacks |
| CP12 | `McpToolFilter` excludes tool | Callback absent as intended |
| CP13 | Tool alias/prefix altered | Maps accurately to server and raw name |
| CP14 | Two servers expose `search` | Never routes to wrong server |
| CP15 | Resources exist while `tools/list` empty | Never concludes server is completely empty |
| CP16 | Non-existent prompt | Method/argument rejected per contract |
| CP17 | Server restart alters schema | Catalog refresh / contract test catches it |
| CP18 | Paginated/cursor listing | Full catalog discovered per version |

### 17.3. STDIO / Process (`ST`)

| Code | Scenario | Expected Outcome |
|---|---|---|
| ST01 | Valid Java executable and JAR | Process initializes cleanly |
| ST02 | Missing JAR file | Clear spawn/exit error |
| ST03 | Runtime missing from `PATH` | Diagnostic pinpoints executable |
| ST04 | Windows `npx.cmd` without wrapper | Test flags OS launch failure |
| ST05 | Windows `cmd.exe /c` wrapper | Process launches cleanly |
| ST06 | Wrong working directory / relative path | Fails clearly; never reads unauthorized files |
| ST07 | Service account lacks file permissions | Denied at OS boundary |
| ST08 | Missing backend URL env var | Process/backend error clearly classified |
| ST09 | Spring Boot banner printed to `stdout` | Parser flags framing corruption |
| ST10 | Logging moved to `stderr` | `stdout` carries strictly protocol frames |
| ST11 | Child process exits mid-`tools/call` | Marked `UNKNOWN` if side effect possible |
| ST12 | Host closes `stdin`/`stdout` early | EOF/lifecycle error |
| ST13 | Child process logs raw token | Security test FAILS |
| ST14 | Startup interactive prompt waits for TTY | Init timeout diagnosed |
| ST15 | Reconnect leaks orphan processes | Cleanup/backoff test FAILS |
| ST16 | Modern STDIO client targets legacy process | Clear protocol mismatch |

### 17.4. Authentication, Authorization, and Identity (`AU`)

| Code | Scenario | Expected Outcome |
|---|---|---|
| AU01 | MCP HTTP request without token | 401/challenge at boundary |
| AU02 | Expired JWT | 401 |
| AU03 | Bad signature / wrong issuer JWT | 401 |
| AU04 | Wrong audience JWT (Orders API) | Rejected by MCP Server |
| AU05 | Valid token missing `orders.read` scope | Denied |
| AU06 | Right scope, wrong tenant | Domain denial without leaking data |
| AU07 | Read agent role calls `cancel_order` | Denied; side-effect count = 0 |
| AU08 | `isAdmin=true` in arguments | Zero permission change |
| AU09 | Spoofed `_meta.role=TENANT_ADMIN` | Zero permission change |
| AU10 | Shared legacy HTTP session between A and B | Zero data/catalog leakage |
| AU11 | Modern `client-scope` mismatches identity | Test catches context mix-up |
| AU12 | Disallowed `Origin` | Rejected at security boundary |
| AU13 | Server relies only on client tool filter with no auth | Direct MCP client blocked (when policy enforced) |
| AU14 | `ToolContext` carries bearer token | Security test FAILS |
| AU15 | STDIO process uses over-privileged admin account | Cannot read unauthorized resources |
| AU16 | Resource/prompt bypasses object policy | Denied consistently with tools |
| AU17 | Token rotation causes 401 | Re-authenticates for same resource without elevating rights |
| AU18 | Valid JWT with wrong downstream audience | Zero token passthrough |

### 17.5. Upgrades, Recovery, and Correctness (`UP`)

| Code | Scenario | Expected Outcome |
|---|---|---|
| UP01 | Legacy → modern fixes base URL | Zero `/mcp/mcp` |
| UP02 | Modern server `server/discover` | Client never sends `initialize` |
| UP03 | Modern request carries versioned `_meta` | Never mixes legacy contract |
| UP04 | Capability absent post-deploy | Transparent feature gate/fallback |
| UP05 | Stale callback cache after restart | Caught by refresh/canary |
| UP06 | Multi-connection setup with one failing server | Never fails over to wrong backend |
| UP07 | `cancel_order` commits then response drops | Marked `UNKNOWN` and reconciled |
| UP08 | Retry with identical idempotency key | Side-effect count = 1 |
| UP09 | Retry with altered payload under same key | Backend rejects |
| UP10 | Approval expired before retry | Blocks unauthorized execution |
| UP11 | Client reconnect storm | Backoff/jitter/single-flight holds |
| UP12 | Server schema change breaks `ChatClient` | Contract gate blocks rollout |
| UP13 | Rollback from modern to legacy | Compatible config/client restored |
| UP14 | Tracing/logging post-upgrade | Zero leaked tokens; metrics intact |
| UP15 | Sync/Async type change | Registration tests pass |
| UP16 | Model skips tool despite valid registry | Fake-model test isolates cause |
| UP17 | Tool returns `isError=true` | Never counted as business success |
| UP18 | JSON-RPC error `-32601` | Diagnosed as protocol issue; never widens token scopes |

That totals **85 test cases** (`EP15 + CP18 + ST16 + AU18 + UP18`) across the groups above. Mark `PASS` only with executed tests and evidence. Never mark modern features `PASS` if your runtime/SDK only supports legacy; record `SKIPPED_WITH_REASON` or `UNSUPPORTED`.

## 18. Lab: Troubleshooting Intentionally Broken MCP Deployments

### 18.1. Lab Context

A Spring AI Host runs `ChatClient`, connecting to:
- `orders-http` via modern Streamable HTTP to `orders-mcp`.
- `knowledge-local` via STDIO to a Java MCP Server.
- `lookup_order` is read-only.
- `cancel_order` is side-effecting and requires approval.
- `knowledge-mcp` provides resources/prompts without necessarily exposing tools.

**Requirement:** use test backends and mock accounts/tokens—never real production orders.

### 18.2. Exercise A: Broken Modern Endpoint

1. Configure the modern client's `url` ending in `/mcp` while leaving `endpoint=/mcp`.
2. Observe the effective `/mcp/mcp` path and HTTP 404.
3. Capture the sanitized config manifest.
4. Fix `url` to the base hostname while keeping the `/mcp` suffix.
5. Use a modern MCP Client to call `server/discover` and `tools/list`.
6. Assert read-only `lookup_order` succeeds without triggering mutations.
7. Re-test behind an ingress prefix to confirm URL assembly works.

**Criteria:** fix routing/protocol without elevating tokens to admin or disabling TLS.

### 18.3. Exercise B: Empty Capabilities

1. Boot the server with `annotation-scanner.enabled=false` while handlers use only `@McpTool`.
2. Inspect live discovery/capabilities and `tools/list`.
3. Distinguish advertised capabilities from an empty tool list.
4. Re-enable the scanner in test and refresh.
5. Check the client's `McpToolFilter` to see whether it strips tools.
6. Have a fake `ChatModel` request `lookup_order` and assert backend invocation count.
7. Run a negative test calling a non-existent tool.

**Criteria:** pinpoint whether tools disappeared at the server registry or host callbacks rather than guessing from model output.

### 18.4. Exercise C: STDIO Fails to Initialize

1. Misconfigure the JAR path or remove execute permissions.
2. Capture spawn error/exit code and `stderr`.
3. Fix command/args/working directory for the deployment environment.
4. Intentionally print a debug banner to `stdout` in a test.
5. Observe the MCP framing/parse error.
6. Route logging to `stderr` and disable the banner cleanly.
7. Use a protocol-accurate MCP inspector/client to initialize/discover.
8. Verify `list` and `call` on a read-only tool.

**Criteria:** clean `stdout`, proper process lifecycle, zero leaked secrets, and zero orphan processes.

### 18.5. Exercise D: 401, 403, and Tenant Denials

1. Test HTTP without a token: confirm `401`.
2. Test valid issuer with wrong `aud`: confirm denial.
3. Test right resource with missing scope: confirm denial.
4. Test `tenant-a` user reading `tenant-b` order: confirm domain denial.
5. Test `isAdmin=true` in args/`_meta`: confirm zero privilege change.
6. Test valid principal reading an order in its own tenant: confirm allowed.
7. Confirm zero `tenant-b` data appears in tool results, prompts, or logs.
8. Never rely on a shared legacy session as a principal boundary.

**Criteria:** errors classified at the right layer, zero leaked tokens/data, and zero permissive config workarounds.

### 18.6. Exercise E: Safe Restarts and Side Effects

1. Issue a durable operation ID and idempotency key for `cancel_order`.
2. Have the test backend commit the cancellation.
3. Drop the response or restart the server before the client receives it.
4. Host marks `UNKNOWN` and reconnects per protocol/session rules.
5. Refresh the catalog and re-check auth/approvals.
6. Reconcile with the backend by operation key.
7. Assert side-effect count equals **1**, never generating a new key on retry.
8. If irreconcilable, keep `REVIEW_REQUIRED` rather than faking success.

**Criteria:** reconnects never duplicate business mutations.

## 19. Operational Runbook: Ready for Real Incidents

### 19.1. P0 — Gather Evidence Before Changing Anything

Collect at minimum:
- Incident timestamp, environment, build/version.
- Exact connection alias, protocol family, transport.
- **Sanitized** effective endpoint or **secret-redacted** executable + args.
- HTTP status / JSON-RPC code / tool `isError` if present.
- STDIO PID / exit code / `stderr` if process-based.
- Server advertised capabilities and list counts.
- Client exposed callbacks and aliases.
- Auth category and relevant user permissions (no raw tokens).
- Backend invocation counts and any `UNKNOWN` operations.
- A correlation ID linking host → server → dependency.

### 19.2. P1 — Isolate the Failing Layer

| Finding | Priority Action |
|---|---|
| Cannot connect | Check DNS, TLS, URL/port/process |
| 404 path/method mismatch | Check effective endpoint / protocol-specific route |
| Initialize/discover fails | Check SDK/protocol version mismatch |
| Discovery OK, list empty | Check registration/capabilities/identity |
| List OK, callbacks empty | Check provider/filter/prefix/client enabled |
| Callbacks OK, tool call returns 403 | Check AuthN/AuthZ/tenant/object policy |
| Tool error returned cleanly | Check business contract/backend |
| Timeout after dispatching mutation | Reconcile/idempotency check before retrying |

### 19.3. P2 — Change Only One Verified Variable at a Time

For example:
- Fix the base URL without simultaneously changing protocol and tokens.
- Enable the annotation scanner after proving tool registration was disabled.
- Fix STDIO `stdout` logging without simultaneously disabling backend auth.
- Refresh an access token for the right audience without requesting an admin token.
- Update SDK/protocol per the compatibility matrix without mixing versions.
- Refresh callbacks on schema changes without routing to a different server.

**A change that makes the error vanish does not prove it is safe.** Always run negative security and side-effect tests after fixing.

### 19.4. P3 — Verification and Rollback

- Read-only handshake/discover/list/call pass.
- Exact mapping of original tool ↔ connection ↔ alias verified.
- Valid and invalid JWTs are properly distinguished.
- Zero cross-tenant resources/prompts leak.
- Mutation, approval, and idempotency tests pass.
- Zero orphan STDIO processes, reconnect storms, or stale sessions.
- p95/p99 latency and error rates return within SLOs.
- Rollback plan ready if a canary exposes protocol mismatches.
- Close the incident only after `UNKNOWN` operations are reconciled or assigned an owner.

## 20. Misconceptions to Eliminate

### 20.1. "Health Endpoint 200 Means MCP Is Healthy"

False. A standalone health endpoint does not prove MCP protocol, versions, capabilities, tool registries, or authorization.

### 20.2. "HTTP 404 Always Means Wrong Host"

False. It could be a wrong path, wrong method/context root, or a terminated legacy session. Check the effective URL and protocol stage.

### 20.3. "Enabling `capabilities.tool` Guarantees `ChatClient` Sees Tools"

False. The server needs registered handlers and non-empty `list` results; the MCP Client needs `ToolCallbackProvider`/filters properly set; `ChatClient` needs the provider attached.

### 20.4. "Modern and Legacy MCP Differ Only in Property Names"

False. Modern drops legacy `initialize`/sessions, uses `server/discover`, and changes request and transport semantics.

### 20.5. "Setting `url=https://host/mcp` Always Works"

False on several modern connections: the default `/mcp` endpoint gets appended, producing `/mcp/mcp`.

### 20.6. "If `npx` Runs in a Windows Terminal, `ProcessBuilder` Will Run It Too"

False. `npx.cmd` may require a `cmd.exe /c` wrapper, and `PATH`, working directory, and service identity differ.

### 20.7. "Spring Boot Printing `Started` Means STDIO Negotiated"

False. `stdout` may be polluted by banners/logs breaking framing, or the process has not yet received `initialize`/`discover`.

### 20.8. "HTTP MCP Starter Automatically Secures Endpoints"

False. You must configure proper security boundaries; even `localhost` faces `Origin`/DNS-rebinding risks.

### 20.9. "401/403 Means Missing Capability"

False. Authentication and authorization are separate from server capabilities. Never fix permission errors by enabling every tool.

### 20.10. "Session ID Is a User Token"

False. Legacy MCP sessions may be shared across multiple users; a session ID never replaces principal, scope, or tenant identity.

### 20.11. "`ToolFilter` Is Authorization"

False. The server must still block unauthorized direct MCP Client calls.

### 20.12. "Just Reconnect and Retry Every Tool Call"

False for side-effecting tools: the backend may have committed before the response dropped. Use idempotency and reconciliation.

### 20.13. "Failing Over to Another Server with the Same Tool Name Is Safe"

False. Matching tool names do not guarantee identical backends, data, permissions, or idempotency stores.

### 20.14. "`ToolContext._meta.isAdmin=true` Grants Privileges"

False. Client/model-supplied metadata can be spoofed; only trusted security contexts and backend policies decide access.

### 20.15. "`Method not found` Means Missing Role"

False. The client may have sent an RPC method from the wrong protocol family or called an unsupported optional capability.

## 21. Pre-Deploy and Post-Upgrade Checklist

### 21.1. Endpoint / Transport

- [ ] Spring AI BOM and MCP Java SDK pinned with a compatibility matrix.
- [ ] Protocol family (`LEGACY`/`MODERN`) explicit per connection.
- [ ] Server protocol matches client protocol.
- [ ] Base URL and endpoint suffix clean—zero `/mcp/mcp`.
- [ ] Reverse proxy path rewrites, ports, schemes, and TLS verified.
- [ ] Modern requests never use legacy `initialize`/sessions.
- [ ] Legacy sessions handle lifecycles and reinitialization cleanly.
- [ ] Never rely on GET/HEAD probes to judge POST behavior.
- [ ] HTTP 401/403/404/405/406/415 classified by origin.
- [ ] `Origin` validation and DNS-rebinding protections enabled.

### 21.2. Capabilities / `ChatClient`

- [ ] Discovery and list methods verified over the real protocol.
- [ ] Server registers intended tool/resource/prompt handlers.
- [ ] Annotation scanner and converter settings verified.
- [ ] Sync/Async handler types compatible.
- [ ] Client `enabled` and `toolcallback.enabled` properly set.
- [ ] `McpToolFilter` does not accidentally drop required tools.
- [ ] Prefix generators prevent alias collisions.
- [ ] `ChatClient` actually wires the registered provider.
- [ ] Multi-server routing tested with colliding tool names.
- [ ] Callbacks, catalogs, and schemas refresh after restarts/upgrades.
- [ ] Resources and prompts verified separately rather than assumed to be tools.

### 21.3. STDIO

- [ ] Command, args, working directory, and env verified under the service account.
- [ ] Runtime, JAR, and binaries present inside the container or host.
- [ ] Windows batch wrappers used when required.
- [ ] Child process requires zero interactive input outside MCP.
- [ ] `stdout` emits strictly MCP protocol frames.
- [ ] Banners and logs routed safely to `stderr`/files/collectors.
- [ ] Exit codes and `stderr` captured with secrets redacted.
- [ ] Zero orphan processes or restart loops.
- [ ] STDIO process holds zero credentials beyond its assigned scope.

### 21.4. Permissions and Correctness

- [ ] MCP HTTP endpoints enforce authentication/security boundaries.
- [ ] JWT/opaque token validation checks issuer, audience, and scopes.
- [ ] `ToolContext`/`_meta`/session IDs never treated as credentials.
- [ ] Object-level authorization and tenant isolation enforced at the backend.
- [ ] Zero token passthrough to mismatched protected resources.
- [ ] Zero raw tokens, prompts, PII, or secret-bearing URLs in logs.
- [ ] Tool mutations run only with valid approvals and idempotency.
- [ ] Post-dispatch timeouts recorded as `UNKNOWN` until reconciled.
- [ ] Reconnects never auto-retry side-effecting actions.
- [ ] Negative tests cover HTTP, JWT, cross-tenant, and direct clients.
- [ ] `ChatClient` never fabricates success when a tool fails.
- [ ] Canary, rollback, and complete runbooks in place.

## 22. Summary

- **Wrong endpoints** require verifying effective URLs, transports, methods, and proxies—not testing GET in a browser.
- **Legacy/modern mismatch** is its own root cause: legacy uses `initialize`, whereas modern MCP `2026-07-28` uses `server/discover` without legacy sessions.
- **Modern path concatenation** can create `/mcp/mcp` if legacy full URLs are kept unchanged.
- **Advertised capability ≠ registered item ≠ host-visible callback ≠ caller permission.**
- **STDIO** requires checking executables, environments, service accounts, clean `stdout`, and process lifecycles—never troubleshoot it like HTTP.
- **Spring AI MCP HTTP Server Starter does not add security by default**; configure authentication, `Origin` controls, and per-tool/object authorization.
- **HTTP 401/403 is not a missing capability.** Use tokens with the right audience and scopes; never self-elevate.
- **`ToolContext`, `_meta`, and session IDs grant zero permissions**; client- or model-supplied metadata is untrusted.
- **After restarts, refresh protocol and catalogs properly**, without blindly re-running side-effecting tools whose outcomes remain unknown.
- **Strong runbooks include negative tests:** wrong URLs, protocol mismatches, empty tool lists, STDIO `stdout` leaks, wrong-audience JWTs, and cross-tenant denials.

**Self-check question:** After switching a connection from legacy to `protocol: MODERN`, the host reports `404`. Config still sets `url: https://orders-mcp.example.internal/mcp` with no `endpoint` specified. Should you test again with an admin token? **No.** Under modern config documented in Spring AI 2.1, the default `/mcp` endpoint is **appended** to the URL, forming `/mcp/mcp`. Inspect the effective request target, change the base URL to `https://orders-mcp.example.internal`, and invoke `server/discover` with a compatible modern client. Check authentication and authorization only after confirming requests reach the right endpoint and protocol.

## 23. Version and Implementation Reference Sources

Verify these links against your pinned versions. Spring AI `reference/api` pages may evolve with new releases, so pin dependencies/commits and consult versioned docs for reproducibility.

- **Spring AI 2.1 MCP Client Boot Starter** — configuration properties, STDIO `command`/`args`/`env`, Windows `cmd.exe /c`, Streamable HTTP `url`/`endpoint`, modern connections, and client scope. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- **Spring AI MCP Server Boot Starter** — server protocols, annotation scanning, `ToolCallback` converter, server capabilities, security boundaries, and `Origin`. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- **Spring AI MCP 2026-07-28 Modern Server** — `server/discover`, stateless POST-only, `_meta`, MRTR, subscription semantics. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html
- **Spring AI MCP STDIO/SSE Server** — STDIO lifecycle, capability registration, console logging, and version-specific server properties. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-stdio-sse-server-boot-starter-docs.html
- **Spring AI MCP Security** — community security integration docs (verify exact module, version, and limits). https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html
- **Model Context Protocol Specification** — legacy/modern protocol revisions, transports, tools/resources/prompts, authorization. https://modelcontextprotocol.io/specification
- **MCP Java SDK** — client/server SDK APIs, transport/lifecycle, exception mappings per release/tag. https://github.com/modelcontextprotocol/java-sdk
- **Spring AI Tool Calling** — `ChatClient`, `ToolCallback`, providers, and execution. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring Security Resource Server** — OAuth2 JWT, audience, issuer, HTTP authentication/authorization. https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/
- **OWASP API Security** — Broken Object Level Authorization and per-object access control. https://owasp.org/API-Security/

**Final rule:** whenever "MCP isn't working", ask **"did the request reach the right endpoint/process; do both sides speak the same protocol; did the server register the required capability; does the host expose the callback; and is the caller authorized for that exact action and record?"** Change configuration only after gathering evidence at the exact boundary, then re-test **protocol correctness, security, and side effects**.
