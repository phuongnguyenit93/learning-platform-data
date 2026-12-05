# Reading the Support Matrix Across Spring AI, MCP Java SDK, and the MCP Specification

> **Chapter:** Protocol Contract and Version Compatibility  
> **Scope:** SPRING_AI_MCP — how a Spring AI application uses the Model Context Protocol (MCP) to work with tools, resources, and prompts via MCP Server/Client, wire into `ChatClient`, choose a transport, enforce authorization, and handle errors.  
> **Reference date:** November 28, 2026. The named versions below are milestones confirmed in public documentation as of this date; when deploying, always inspect the BOM and documentation for the **exact version you are running**.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **Spring AI version**, **MCP Java SDK version**, and **MCP specification version**; never conflate them.
- Read a support matrix and recognize the meaning of its statuses: supported, conditionally supported, unsupported, and unverified.
- Determine whether an MCP Client and MCP Server speak the same **protocol generation (legacy/modern)**, use a compatible transport, and provide the desired features.
- Explain the difference between version negotiation in legacy MCP and the per-request versioning mechanism in modern MCP.
- Verify resolved dependencies, Spring AI configuration, tool discovery, `ChatClient`, authorization, and MCP upgrade failures.

## 1. Why Checking a Single Version Number Is Not Enough

A team builds a Spring AI application with a customer support assistant. They have an MCP Server exposing three capabilities:

- `tools/list`, `tools/call` to look up orders;
- `resources/list`, `resources/read` to retrieve the return policy;
- `prompts/list`, `prompts/get` to fetch consultation prompt templates.

The team wants to upgrade Spring AI because they saw an announcement about new MCP support. They may run into one of these situations:

1. The application builds cleanly, yet the client runs in **legacy** mode while the server only speaks the **modern** protocol.
2. Both the specification and Java SDK support a feature, yet the Spring AI starter in use **does not expose** that feature over the selected transport.
3. The client connects and fetches tools, yet does not support how the server requests **elicitation** or list-change notifications.
4. The Spring AI BOM manages the SDK version, yet a manually declared dependency pulls in a **different SDK line**, causing runtime class/method errors.
5. The tool works, yet is neither registered nor exposed to `ChatClient`, so the model cannot request it.

That is why you must read the matrix across multiple dimensions; a label saying "MCP supported" is only the starting point.

## 2. Three Version Axes You Must Distinguish

| Axis | Example | Released By | Question to Answer |
|---|---|---|---|
| **Spring AI release** | `1.1.8`, `2.0.x`, `2.1.0` | Spring AI | Which starters, integration classes, and auto-configurations are present? |
| **MCP Java SDK release** | `0.18.3`, `1.0.x`, `2.2.0` | MCP Java SDK project | Which protocol revisions, APIs, and transports does the Java library know? |
| **MCP protocol revision** | `2025-06-18`, `2025-11-25`, `2026-07-28` | Model Context Protocol specification | Which messages, metadata, lifecycle, and methods do client and server exchange? |

**Rule:** `2.2.0` is the SemVer of the **Java SDK**, whereas `2026-07-28` is the date identifier of a **protocol specification revision**. These two numbers do not increment together. Likewise, Spring AI `2.1.0` does not mean "MCP protocol 2.1".

Two additional factors commonly appear alongside the matrix:

- **Spring Boot / Java runtime:** the baseline version required for Spring AI starters to load and operate. For example, Spring AI 2.1.0 shipped alongside the Spring Boot 4.2 baseline; modern Java SDKs require a Java runtime matching the SDK line.
- **Transport and capabilities:** a single SDK version can still have multiple connection paths (stdio, SSE, Streamable HTTP, stateless HTTP), while each path does not necessarily support every protocol mode and feature.

A useful matrix records **release line, resolved dependency, protocol revision, transport, API/client type, capabilities, and limitation notes**.

## 3. Reading a Real Version Matrix (as of November 28, 2026)

The table below summarizes milestones **directly grounded in documentation or release notes**, not a guarantee that every patch within the same release line shares identical dependencies.

| Spring AI Line / Milestone | Relationship to MCP Java SDK | Confirmed MCP Protocol and Scope | What to Understand Accurately |
|---|---|---|---|
| **Spring AI 1.1.8** | Release notes state upgrade to **MCP Java SDK 0.18.3** | Pre-Spring AI 2.x MCP integration line | Do not infer support for MCP `2026-07-28`; cross-check the specific SDK and transport. |
| **Spring AI 2.0.x** | Per the 2.0 migration guide, requires SDK **1.0.0 RC1 or higher**; actual resolved version depends on BOM and patch | Legacy MCP line, with HTTP/stdio options and starters | Moved Spring transport packages from the SDK to Spring AI; a minimum number **does not mean** any higher SDK is safe to override. |
| **Spring AI 2.1.0 GA** | Release announcement confirms **MCP Java SDK 2.2.0** integration | Supports **MCP 2026-07-28 (modern)** on both client and server, alongside legacy integrations | Modern mode requires **explicit configuration** and does not auto-enable for legacy connections; transport capabilities differ between client and server. |

Primary sources to cross-check:

- [Spring AI 2.1.0 GA Announcement (Nov 20, 2026)](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/) — confirms Spring AI 2.1, MCP Java SDK 2.2.0, MCP `2026-07-28`.
- [Spring AI MCP reference](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html) — list of starters, transports, and SDK requirements/migration in the 2.x line.
- [Spring AI GitHub releases](https://github.com/spring-projects/spring-ai/releases) — inspect release notes for your exact patch; e.g., the 1.1.8 line notes upgrading MCP SDK to 0.18.3.
- [MCP Java SDK releases](https://github.com/modelcontextprotocol/java-sdk/releases) — track SDK changes, including the addition of the modern protocol in `2.2.0`.

### A Library Version Matrix Is Not a Connection Matrix

Even when Spring AI 2.1.0 + MCP SDK 2.2.0 is a released combination, you must still evaluate the **client/server pair** you intend to connect:

| Spring AI Client | Peer MCP Server | Operability | Conditions / Limitations |
|---|---|---|---|
| 2.1.0, Streamable HTTP, `protocol=MODERN` | Modern server `2026-07-28` | **Yes, per docs** | Correct endpoint, authentication, capabilities, and methods; modern Java SDK compatible. |
| 2.1.0, Streamable HTTP, `protocol` unset | **Modern-only** server | **Not with default config** | Client defaults to legacy; modern must be explicitly selected. |
| 2.1.0, legacy client | Legacy server with common revision | **Conditional** | Legacy client/server negotiate a revision; transport and permissions valid. |
| 2.1.0, modern client | **Legacy-only** server | **Not with fixed modern config** | Does not auto-switch protocol generations; configure an appropriate legacy connection. |
| 2.0.x, legacy | **Modern-only** server | **Not guaranteed** | Do not infer modern support merely from the name "Streamable HTTP"; requires Spring AI/SDK modern capability. |

**Do not treat "both speak HTTP" or "same tool name" as proof of protocol compatibility.** An endpoint returning HTTP 200 with JSON outside the MCP contract does not count as a successful connection.

## 4. Protocol Axis: Legacy and Modern Are Two Different Generations

MCP specifications from `2025-11-25` and earlier belong to the **legacy/handshake** group. Revision `2026-07-28` substantially changes the interaction model, commonly called **modern/stateless**.

| Characteristic | Legacy: `2025-11-25` and Earlier | Modern: `2026-07-28` |
|---|---|---|
| Opening exchange | `initialize`, then `notifications/initialized` | No `initialize` handshake |
| Revision selection | Negotiated once during initialization for the connection | Declared **per request** |
| Capabilities | Exchanged during initialization | Client capability metadata travels with the request |
| Discovering server info | `initialize` result and `*/list` methods | `server/discover` advertises server info and versions |
| Session state | May maintain sessions; HTTP has specific session rules | Sessionless; each request processed independently |
| Server needing reverse interaction | Server→client mechanism within the session | Multi-Request Turn / Multi-Response (MRTR) mechanism for eligible features |
| Change notifications | Legacy notification/subscription methods | `subscriptions/listen` for subscription streams |
| HTTP contract | Depends on legacy transport, including SSE or Streamable HTTP | Modern HTTP POST model; separate process/transport handling where supported |
| Spring AI 2.1 client default if modern not set | Legacy | **Must specify** `MODERN` in Streamable HTTP config |

### 4.1. Legacy: Negotiating Revision in `initialize`

Legacy releases use an initialization step to align on version/capabilities before running business operations such as `tools/list` or `tools/call`. A simplified example showing the typical initialization shape:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-assistant",
      "version": "1.0.0"
    }
  }
}
```

The server returns its selected `protocolVersion` along with `capabilities` and `serverInfo`. The client must confirm the returned revision is supported and follow the handshake rules. **Do not assume** both sides will automatically pick the latest date or downgrade arbitrary extensions.

MCP Java SDK documentation shows how a legacy client retrieves the negotiated version after initialization:

```java
// Illustrative API for legacy MCP Java SDK; transport must be created first.
McpSyncClient client = McpClient.sync(transport).build();
InitializeResult initialized = client.initialize();

String negotiatedProtocolRevision = initialized.protocolVersion();
System.out.println("Negotiated MCP revision: " + negotiatedProtocolRevision);
```

The snippet uses legacy classes per the SDK documentation; in real code, verify imports, the `InitializeResult` type, and builders against your pinned version. The SDK docs currently list legacy revisions `2024-11-05`, `2025-03-26`, `2025-06-18`, and `2025-11-25` in the corresponding legacy transport suite. **Specific protocol capabilities belong to that SDK release** and do not retroactively apply to older SDKs.

### 4.2. Modern: Per-Request Versioning, No Handshake

In revision `2026-07-28`, requests carry metadata indicating the protocol revision and client capabilities; in HTTP, there is also the `MCP-Protocol-Version` header. A client can use `server/discover` to see what the server supports or receive a version error when sending an unsupported request.

```mermaid
sequenceDiagram
    participant C as MCP Client (modern)
    participant S as MCP Server (modern)
    C->>S: server/discover (find revision and capabilities)
    S-->>C: Server capabilities and supported revisions
    C->>S: tools/list + _meta(protocolVersion, capabilities)
    S-->>C: Valid tools
    C->>S: tools/call + _meta(protocolVersion, capabilities)
    S-->>C: Tool result or contract error
```

For an unsupported revision, the modern specification defines `UnsupportedProtocolVersionError` containing the list of versions the server accepts. A client can choose an intersecting version and retry **if the mechanism and SDK version allow**. Switching from legacy to modern is a major wire-model shift, so **do not expect automatic fallback across both protocol generations** unless an implementation explicitly guarantees it.

Specification source: [MCP 2026-07-28 — Versioning and Compatibility](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/versioning.mdx).

### 4.3. Terms That Look Similar but Mean Different Things

- **Legacy "Stateless Streamable HTTP"** is a sessionless mode within the legacy line; **not identical** to the modern `2026-07-28` specification.
- **"Streamable HTTP"** is the name of a transport type; supporting that transport **does not prove** an SDK supports the modern wire format.
- **"Protocol revision"** differs from the **"MCP Server application version"** in `serverInfo.version`; a server can have software version `4.5.1` and still speak `2025-11-25`.
- **"Supported capabilities"** differs from **"capabilities currently permitted for the active user"**; access control must be enforced on the server/backend.

## 5. Reading the Matrix at the Spring AI Starter and Transport Layer

From the Spring AI 2.1.0 documentation, read at least two dimensions: **client vs. server** and **which transport**.

### 5.1. MCP Server Starters

| Where the MCP Server Runs | Spring AI Starter | Mode Selection |
|---|---|---|
| Stdio process | `spring-ai-starter-mcp-server` | `spring.ai.mcp.server.stdio=true`; add `spring.ai.mcp.server.protocol=MODERN` if running modern |
| WebMVC | `spring-ai-starter-mcp-server-webmvc` | `spring.ai.mcp.server.protocol=SSE`, `STREAMABLE`, `STATELESS`, or `MODERN` depending on target |
| WebFlux | `spring-ai-starter-mcp-server-webflux` | Same: `SSE`, `STREAMABLE`, `STATELESS`, or `MODERN` |

Minimal modern server configuration:

```yaml
spring:
  ai:
    mcp:
      server:
        name: order-mcp-server
        version: 1.0.0
        protocol: MODERN
```

With WebMVC/WebFlux, exposing the HTTP endpoint also depends on the starter, security, and network config. With stdio, besides `protocol=MODERN`, you also need `spring.ai.mcp.server.stdio=true`. This example does not provide business tools by itself: the application still needs to declare tools, resources, or prompts.

### 5.2. MCP Client Starters and Modern Configuration

| Client Starter | Legacy Channels | Modern `2026-07-28` Confirmed in 2.1.0 Docs |
|---|---|---|
| `spring-ai-starter-mcp-client` | stdio, SSE, Streamable HTTP | Streamable HTTP configured via JDK `HttpClient` with `protocol=MODERN` |
| `spring-ai-starter-mcp-client-webflux` | SSE and Streamable HTTP via WebFlux | Modern connection config still uses **JDK `HttpClient`**; do not assume a modern WebFlux transport exists |
| Custom client transport | Depends on `McpClientTransport` | Can integrate modern stdio via `NamedModernClientMcpTransport` per docs, requiring programmatic config |

Example placing **one modern connection** alongside **one legacy connection** in Spring AI 2.1.0:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders-modern:
              url: http://localhost:8081
              protocol: MODERN
            billing-legacy:
              url: http://localhost:8082
              # protocol not set: defaults to LEGACY
```

For modern, `url` is the base URL and `endpoint` (default `/mcp`) is appended at the end. For example, `http://localhost:8081` resolves to `http://localhost:8081/mcp`. For legacy, endpoint appending rules can differ; copying a legacy URL config directly to modern may produce an invalid path such as `/mcp/mcp`. Therefore, verify the **actual target URL sent on the wire**, not just the YAML `url` value.

In Spring AI 2.1.0 docs, modern connections declare `protocol=MODERN`; connections without it default to legacy. This choice is **per connection**. Having both connection types in one application does not magically make a legacy-only server understand modern.

Sources: [MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html) and [MCP Modern Server](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html).

## 6. Reading Deeper into the Capability Matrix: "Connected" Still Does Not Mean "Usable"

Matching protocol and transport is only the baseline condition. Spring AI supports MCP so AI applications can use **tools, resources, and prompts**, yet you must verify each capability in your real configuration.

| Business Capability | How to Verify in MCP | What Is Commonly Missed |
|---|---|---|
| Calling an order lookup tool | Tool appears in `tools/list`, valid input schema; `tools/call` returns accurate result | Tool callback must be registered with `ChatClient`; model might still not pick the tool |
| Reading return policy | Server exposes resource; `resources/list` and `resources/read` work | Not every resource is automatically injected into the prompt |
| Fetching prompt templates | `prompts/list` and `prompts/get` with valid parameters | MCP prompts are a separate capability, not tool calling by default |
| Tool/resource change notifications | Notification/listen method matches protocol; client handles cache | Legacy and modern use different mechanisms; one method cannot replace a similarly named one |
| Requesting extra user input | Server/client and host support elicitation flow for the right revision | Modern uses a multi-turn mechanism; server cannot arbitrarily invoke legacy APIs inside a modern interaction |
| Using multiple MCP Servers in `ChatClient` | Client connects to each server; tool provider returns proper list | Tool name collisions, missing permissions, or routing to the wrong server |

**Do not infer every feature from the specification's capabilities.** A feature may be defined in the spec yet unimplemented in the current SDK, unexposed by the Spring AI adapter, unpublished by the server, or restricted by configuration/user policy.

For example, in Spring AI 2.1.0, the modern client docs distinguish supported handlers (such as elicitation and progress) from certain legacy handlers (such as sampling/logging) that are not yet used the same way in the modern client. Never check a box as "fully supported" solely because the SDK contains a feature name.

### MCP Client → `ChatClient` Tool Calling

An MCP Client can discover tools, yet **registering tools with the model is a separate step**. In Spring AI, an MCP tool provider supplies `ToolCallback`/`ToolCallbackProvider` instances that can be attached to `ChatClient`. Spring AI 2.1.0 docs explicitly note that MCP providers are not automatically registered into every `ChatClient` by default.

```java
// Simplified wiring diagram: MCP client config has created the provider bean.
@Bean
ChatClient assistant(ChatClient.Builder builder,
                     SyncMcpToolCallbackProvider mcpTools) {
    return builder
            .defaultToolCallbacks(mcpTools)
            .build();
}
```

When the tool interface matches, Spring AI orchestrates model requests and dispatches execution commands to the MCP Client. If `tools/list` succeeds yet the model cannot see the tool, check the **provider and when tool callbacks are resolved** before blaming the protocol revision. Bean names, classes, and `SYNC/ASYNC` configuration must be verified against the API of your running Spring AI release.

## 7. BOM, Dependencies, and Package Moves: Where the Wire Protocol Cannot Help

At least three kinds of "compatibility" must be separated:

1. **Binary/API:** Does the Spring AI starter run cleanly against the actual MCP Java SDK classes/methods on the classpath?
2. **Protocol/wire:** Do MCP Client and Server speak the same revision and serialization?
3. **Feature/business:** Do transport, capabilities, schemas, and access permissions allow the required operation?

A library does not automatically preserve binary compatibility simply because client and server can still speak an older MCP revision.

### 7.1. Prefer a Verified BOM

When using Spring AI starters, let the Spring AI BOM manage related dependencies:

```xml
<!-- Illustrative example for Spring AI 2.1.0; matches the Spring Boot baseline of this line. -->
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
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
</dependencies>
```

This is a **dependency declaration snippet**, not a complete `pom.xml`. Spring Boot parent/BOM, plugins, and Java version must be configured consistently. Do not override `mcp-core`, `mcp-bom`, or `mcp-spring-webflux` based on an older guide without checking the actual resolved versions.

### 7.2. Spring AI 2.0 Changed Ownership of Spring Transports

Starting with Spring AI 2.0, Spring-specific transport modules such as `mcp-spring-webflux` and `mcp-spring-webmvc` moved from the MCP Java SDK group to the Spring AI group. Consequently, Maven/Gradle guides and Java imports from older projects may no longer be valid.

| Component | Before Move (Older Line) | After Move (Spring AI 2.0+) |
|---|---|---|
| Maven group for Spring MCP WebFlux transport | `io.modelcontextprotocol.sdk` | `org.springframework.ai` |
| Maven group for Spring MCP WebMVC transport | `io.modelcontextprotocol.sdk` | `org.springframework.ai` |
| WebFlux transport class package | `io.modelcontextprotocol.*` | `org.springframework.ai.mcp.*` |
| How to prevent conflicts | Manual control / matching old BOM | Use the right Spring AI BOM and starters |

**Failures at this layer** typically surface as `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, or failing bean/auto-configuration loading; this differs from an `UnsupportedProtocolVersion` error sent by an MCP Server when peers lack a shared revision.

### 7.3. Gather Evidence from Resolved Dependencies

In a real project, your matrix must record the versions **actually resolved by the build tool**, not only the desired versions from docs:

- Maven: `mvn dependency:tree`, then filter for `spring-ai-*` and `io.modelcontextprotocol.sdk:*` artifacts.
- Gradle: `./gradlew dependencyInsight --dependency mcp-core --configuration runtimeClasspath`, or inspect `dependencies` on the relevant runtime configuration.
- Compare `spring-ai-bom`, the resolved `mcp-core` version, and transport modules; verify whether any dependency overrides versions.
- Cross-check the release notes of the **exact patch** you run rather than inferring a Maven coordinate solely from a release line.

These commands are for when you work on an actual project; this lesson does not require running a build to understand how to read a matrix.

## 8. Compatibility Verification Workflow for a Spring AI MCP Connection

```mermaid
flowchart TD
    A["Define goal: tool/resource/prompt"] --> B["Pin Spring AI + Spring Boot"]
    B --> C["Get actual MCP Java SDK version from BOM/dependency tree"]
    C --> D{"Legacy or modern?"}
    D -->|"Legacy"| E["Check initialize / shared revision"]
    D -->|"Modern"| F["Check 2026-07-28, server/discover, per-request metadata"]
    E --> G["Check transport + endpoint + auth"]
    F --> G
    G --> H["Check capabilities, schema, tool names"]
    H --> I["Wire MCP tool provider into ChatClient when needed"]
    I --> J["Run error and business tests"]
```

A **connection verification record** should include the following fields:

| Field to Record | Example Entry |
|---|---|
| Application / role | `support-assistant` / MCP Client |
| Spring AI, Spring Boot | `2.1.0` / `4.2` |
| MCP Java SDK resolved | `2.2.0` (verified from dependency tree) |
| MCP Server | `order-mcp-server`, software `1.0.0` |
| Protocol revision / mode | `2026-07-28` / `MODERN` |
| Transport | Streamable HTTP (modern), `/mcp` |
| Auth | Per-request Bearer token, user-scoped authorization |
| Capabilities needed | `tools/list` and `tools/call`, specifically `getOrder` |
| Testing | Discovery succeeded; tool call succeeded; invalid params/unauthorized calls rejected |
| Notes | If switching to modern stdio client, configure dedicated adapter per 2.1.0 guide |

The release matrix tells you which combinations *can* work; the record above captures *how a specific connection was verified to work*.

## 9. Five Compatibility Diagnostic Scenarios

### Scenario A — SDK Is New Enough, Yet Client Still Sends Legacy

- **Symptom:** Spring AI `2.1.0`, SDK `2.2.0`, server only supports modern; client connection fails.
- **Probable cause:** Streamable HTTP connection is missing `protocol: MODERN`; default is `LEGACY`.
- **Resolution:** Check client/server configuration, transport, and endpoint URL; enable modern on the **specific connection**; re-test discovery and tool calls.

### Scenario B — Both Are Legacy, Yet Lack a Common Revision

- **Symptom:** Server rejects `initialize` immediately.
- **Probable cause:** Client and server have no overlapping revision (or the SDK/transport version no longer supports the revision required by the peer).
- **Resolution:** Record the revisions declared/supported by both sides, inspect the error message, and perform a controlled upgrade on one side; do not try tweaking tool payloads since tools were never reached.

### Scenario C — Build Succeeds, Yet Transport Class Fails at Runtime

- **Symptom:** `ClassNotFoundException` when upgrading from Spring AI 1.x to 2.x.
- **Probable cause:** Dependencies/imports point to `mcp-spring-webflux` or `mcp-spring-webmvc` under the old group/package.
- **Resolution:** Use the right BOM/starter line, update package imports, and inspect resolved dependencies before debugging the protocol.

### Scenario D — Connection Succeeds, Yet `getOrder` Is Missing in the Chatbot

- **Symptom:** MCP Client lists the tool, yet the model never calls it.
- **Probable cause:** `SyncMcpToolCallbackProvider` is not wired into `ChatClient`; tool name is filtered, collided, or restricted by permissions.
- **Resolution:** Compare `tools/list` output against the tool definitions sent to the model; verify wiring and access policy.

### Scenario E — Tool Discovery Works, Elicitation or Change Notifications Break

- **Symptom:** Tools are callable, yet interactive prompts or list updates fail.
- **Probable cause:** Host/SDK supports only a subset of capabilities, or legacy mechanisms are used against a modern server.
- **Resolution:** Compare capability entries for both server and client, verify registered handlers, and use methods matching the active revision.

Across all five scenarios, log correlation IDs, request timestamps, protocol mode, transport, and error codes; **never write access tokens or sensitive data** to debug logs.

## 10. Minimum Test Suite for a Support Matrix

Never mark "PASS" solely because Spring Boot booted. A client/server pair can pass startup and still fail on the very first request.

| Test Case | What to Verify | PASS Criterion |
|---|---|---|
| Build and class loading | BOM + Spring Boot + MCP SDK + transport | No class/bean/API conflicts |
| Legacy connection | `initialize`, negotiated protocol revision | Both agree on revision and complete init |
| Modern connection | `server/discover` or request with version metadata | Server accepts revision and replies with valid schema |
| Wrong revision | Send an unsupported revision (in test environment) | Standard error returned; tool does not execute |
| Wrong transport/endpoint | Change `/mcp` to a nonexistent endpoint | Error detected clearly; not mistaken for a tool result |
| Tool discovery | `tools/list` | Required tools present with exact names and schemas |
| Tool calling | Invoke `getOrder` with valid parameters | Correct business result; authorization enforced |
| Invalid schema | Missing `orderId` or wrong type | Clear validation error; business logic does not run |
| Authorization | User unauthorized to read another order | Access error returned; no data leaked |
| MCP Server disconnect | Timeout/network failure | Application reports missing result; does not fabricate order status |
| Tool in `ChatClient` | Prompt requiring `getOrder` | Tool callback observed; result enters model turn |
| Change notifications | Add/remove tool on server; test cache/stream | Client handles per revision mechanism and configuration |

For advanced features (resources, prompts, roots, sampling, elicitation, completion, progress), add dedicated test cases for each feature actually used. Never assume a single `tools/call` test covers all of MCP.

## 11. Upgrade Strategy When Specification or SDK Changes

### Keep Known State Recorded

Maintain a version and matrix record per environment (dev/staging/prod). Capture Spring Boot, Spring AI BOM, resolved MCP SDK, server version, protocol mode, transport, schemas, and active capabilities. This lets you compare before/after upgrades and isolate regressions.

### Upgrade in Layers

1. Confirm the Spring Boot/Java baseline fits the target Spring AI release.
2. Update the Spring AI BOM/starters; inspect package and dependency changes.
3. Read the corresponding MCP Java SDK release notes; identify new/retired protocol revisions and breaking changes.
4. Configure mode/transport/endpoints for each MCP connection and required feature.
5. Run the client/server pair against happy-path and failure tests; measure latency and observe the tool-calling flow.
6. When serving both old and new clients is required, use endpoints/servers or compatibility strategies confirmed by the docs of the **exact version**. Do not assume a single server automatically answers both protocol generations.

When migrating **legacy → modern**, do not just change the `protocolVersion` string. Check the removal of handshake/session, per-request metadata, authentication and user isolation rules, list-change detection, multi-turn interactions, and how tools wire into `ChatClient`.

### Preserve Access Control Across Every Upgrade

MCP defines the interaction contract, **not authorization**. When a legacy Spring AI MCP Client uses a shared bean, one session may be reused across multiple user requests; do not equate a session with a user identity. Modern is sessionless; identity and permissions must still be propagated and verified per request and in the backend. In particular, `tools/list` returning a tool does not mean a user is authorized to read every order that tool can access.

## 12. Common Mistakes When Reading a Support Matrix

**"Spring AI supports MCP, so it supports every revision."** False. MCP support is a general integration capability; each revision requires the matching SDK, adapter, transport, and mode.

**"SDK 2.2.0 means protocol 2.2.0."** False. The SDK uses SemVer; the MCP spec uses date labels like `2026-07-28`.

**"Every MCP HTTP connection is modern."** False. Legacy has SSE, Streamable HTTP, and separate stateless configs. `MODERN` is a protocol choice, not merely changing a URL from SSE to HTTP.

**"Matching protocol revision means every operation works."** False. You must verify capabilities, policies, schemas, and whether the host application integrates the feature.

**"Once tools are fetched from MCP, `ChatClient` uses them automatically."** Not guaranteed. Ensure `ToolCallbackProvider` is attached to `ChatClient` and tool-call execution is enabled at runtime.

**"Every Spring AI 2.0.x release definitely uses the exact same SDK."** False. Patch releases/BOMs can manage different dependency versions; inspect the dependency tree of your concrete build.

**"Testing only the happy path is enough."** False. Version, endpoint, permission, schema, and network issues surface when client/server evolve independently or deploy across environments.

## 13. Self-Assessment Exercise

Given the following system:

- Application `support-assistant` runs Spring AI `2.1.0`, Spring Boot `4.2`, resolved MCP SDK `2.2.0`.
- The MCP Server accepts only protocol `2026-07-28` at `http://orders:8080/mcp` and exposes `getOrder(orderId)`.
- The application configures `spring.ai.mcp.client.streamable-http.connections.orders.url=http://orders:8080` **without** a `protocol` field.
- Spring Boot logs show the application started; the chatbot replies "I do not have order data".

**Question 1:** Can you conclude the SDK does not support `2026-07-28`?  
**Suggested answer:** No. SDK `2.2.0` includes modern support, but the connection defaults to legacy.

**Question 2:** What configuration change is needed first?  
**Suggested answer:** Add `protocol: MODERN` under the `orders` connection; verify the resulting endpoint resolves to `http://orders:8080/mcp`.

**Question 3:** After the modern connection succeeds, the chatbot still does not call `getOrder`. What should you check?  
**Suggested answer:** `tools/list` output, tool name/schema, `ToolCallbackProvider` attached to `ChatClient`, model tool selection, and user permissions.

**Question 4:** Can you change to `protocolVersion: 2025-11-25` as a temporary workaround for the modern server?  
**Suggested answer:** Not reliably. The server is modern-only and the two generations use different contracts. You need to connect in the right mode or use a documented adapter/dual-era implementation.

## 14. Checklist for Reading a Matrix in a Real Project

- [ ] I recorded **Spring AI version**, **MCP Java SDK version**, and **MCP protocol revision** separately.
- [ ] I verified dependencies resolved by the BOM/build rather than guessing from guides.
- [ ] I know whether client/server uses **legacy or modern** and configured the right mode per connection.
- [ ] I verified transport, endpoint, authentication, and network constraints.
- [ ] I verified the **actually required** MCP capabilities: tools, resources, prompts, and additional features.
- [ ] I verified tool discovery, wiring into `ChatClient`, and execution authorization.
- [ ] I tested valid requests, wrong revisions, invalid schemas, missing permissions, timeouts, and capability changes.
- [ ] I recorded the documentation sources for the exact release and test results for future upgrades to reference.

## Official References

1. [Spring AI 2.1.0 GA — announcement, Nov 20, 2026](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/).
2. [Spring AI — Model Context Protocol overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html).
3. [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html).
4. [Spring AI — Modern MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html).
5. [MCP Java SDK — client protocol negotiation (legacy)](https://java.sdk.modelcontextprotocol.io/latest/client/).
6. [MCP Java SDK — v2.2.0 quickstart](https://java.sdk.modelcontextprotocol.io/2.2.0/quickstart/).
7. [MCP specification `2026-07-28` — versioning and compatibility](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/versioning.mdx).
8. [MCP Java SDK — versioning policy](https://github.com/modelcontextprotocol/java-sdk/blob/main/VERSIONING.md).

External documentation may be updated after the reference date. When compiling an operational matrix, record the **verification date, documentation version, and actual binary versions** so support conclusions can be re-verified.
