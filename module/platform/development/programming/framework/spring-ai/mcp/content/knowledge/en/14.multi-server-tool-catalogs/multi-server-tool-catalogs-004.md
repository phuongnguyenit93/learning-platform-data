# Resolving Name Collisions via McpToolNamePrefixGenerator

In the **Connecting Multiple Servers and Managing Tool Catalogs** chapter of the **SPRING_AI_MCP** module, this lesson focuses on a very common scenario: **multiple MCP Servers exposing a tool with the same name**, such as `search`. When Spring AI aggregates tools from multiple MCP Clients to provide them to `ChatClient`, the model needs to see **unambiguous** identifiers in order to select the right tool. `McpToolNamePrefixGenerator` is the Spring AI extension point that resolves name conflicts in the MCP tool catalog.

Spring AI integrates the **Model Context Protocol (MCP)** so AI applications can use **tools, resources, and prompts** under a shared contract, regardless of whether an MCP Server runs over `stdio` or Streamable HTTP. Yet precisely because multiple servers can offer similar capabilities, the host must address **tool naming, server selection, schema provenance, access permissions, and routing to the right tool**. Name collisions do not just confuse the model; in custom tool-calling flows, they can lead to **invoking the wrong tool on a different server**.

This lesson explains the default behavior of `DefaultMcpToolNamePrefixGenerator`, how to customize `McpToolNamePrefixGenerator`, the semantics of prefixes, how it works alongside `McpToolFilter` and `ChatClient`, and the cases where prefixing alone **is not enough to guarantee safety**.

> **Version scope:** The APIs `org.springframework.ai.mcp.McpToolNamePrefixGenerator`, `DefaultMcpToolNamePrefixGenerator`, `McpConnectionInfo`, and `McpToolFilter` are illustrated based on Spring AI **1.1.x/2.x documentation for traditional (legacy) MCP Clients**. For connections using the **MCP 2026-07-28 (modern)** protocol in newer Spring AI lines, the extension point is **`McpModernToolNamePrefixGenerator`**, not the legacy interface. Always verify your Spring AI BOM, MCP Java SDK, and connection type before applying. Server IDs, URIs, and tool payloads used in this lesson are mock data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why different MCP Servers can both expose `search` or `get_status` without violating each server's individual contract.
2. Distinguish **the original tool name on the MCP Server** from **the callback name the host exposes to the model**.
3. Describe the default deduplication behavior of `DefaultMcpToolNamePrefixGenerator`: name normalization, collision detection, and assigning aliases like `alt_1_search`.
4. Understand the `prefixedToolName(McpConnectionInfo, Tool)` signature and which metadata can be used during customization.
5. Register an `McpToolNamePrefixGenerator` bean to enforce readable, stable prefixes aligned with application policy.
6. Assess the risks of `McpToolNamePrefixGenerator.noPrefix()` and name collisions between **MCP tools** and **local `@Tool` methods**.
7. Use `McpToolFilter` to control which tools are exported, without treating prefixes as an authorization mechanism.
8. Wire a multi-server catalog into `ChatClient` and verify the mapping path **alias → callback → original MCP Server**.
9. Design tests for long names, special characters, server restarts, discovery ordering changes, new tools, and cross-version conflicts.
10. Distinguish **legacy** and **modern MCP connection** naming interfaces when upgrading Spring AI.

## 2. Scenario: Two Servers Both Expose a `search` Tool

Suppose an enterprise assistant system connects to two MCP Servers:

- **`orders-mcp`:** business domain server with tools `search` (find orders) and `lookup_order` (check order status).
- **`knowledge-mcp`:** documentation server with tools `search` (find support guides) and `read_article` (open a document).

Each MCP Server owns its own catalog. When an MCP Client calls `tools/list`, both servers are completely within their rights to use the name `search` **within their own scope**.

```json
{
  "tools": [
    {
      "name": "search",
      "description": "Search orders by keyword",
      "inputSchema": {
        "type": "object",
        "properties": {
          "query": {"type": "string"}
        },
        "required": ["query"]
      }
    }
  ]
}
```

The documentation server also returns:

```json
{
  "tools": [
    {
      "name": "search",
      "description": "Search support documentation by keyword",
      "inputSchema": {
        "type": "object",
        "properties": {
          "query": {"type": "string"}
        },
        "required": ["query"]
      }
    }
  ]
}
```

The two snippets above are **abbreviated `result` payloads** of a `tools/list` response, not complete JSON-RPC responses.

The issue arises when the host uses a `ChatClient` and wants to put **both** tools into the same catalog for the model. If the catalog contains two definitions both named `search`, the model and tool-calling system cannot reliably tell which callback to execute.

```mermaid
flowchart LR
    A[Orders MCP Server] -->|search| C[Spring AI MCP Client A]
    B[Knowledge MCP Server] -->|search| D[Spring AI MCP Client B]
    C --> P[Tool Callback Provider]
    D --> P
    P -->|Rename, filter, merge catalog| H[ChatClient / ChatModel]
    H -->|Unique alias name| P
```

An easy-to-understand naming strategy is:

| Origin | Original Tool Name | Name Seen by Model |
|---|---|---|
| orders-mcp | `search` | `orders_search` |
| knowledge-mcp | `search` | `knowledge_search` |
| orders-mcp | `lookup_order` | `orders_lookup_order` |
| knowledge-mcp | `read_article` | `knowledge_read_article` |

This is a **custom prefixing proposal**. Spring AI's **default** behavior may produce names like `search` and `alt_1_search`, rather than **automatically using `orders_` or `knowledge_`**.

## 3. Three Naming Layers Not to Confuse

In a multi-server application, the following values serve distinct roles:

| Naming Layer | Example | Determined By | Used For |
|---|---|---|---|
| Connection name | `orders-http` | Spring Boot MCP Client configuration | Managing connections, transport, timeouts |
| MCP server name | `orders-mcp` | Server sent in `serverInfo` during initialization | Descriptive server metadata |
| MCP tool name | `search` | Server advertised via `tools/list` | Name sent in `tools/call` to that server |
| Host tool callback name | `orders_search` | Spring AI prefix generator / tool adapter | Name seen and invoked by `ChatModel` |
| Local Java tool name | `search` or `audit_search` | `@Tool` / `ToolDefinition` on the host | Host-local tool, not part of the MCP catalog |

**The MCP Server does not need to change `tools/list` for the host to add prefixes.** Prefixes are typically applied when the MCP Client integration constructs **host-side `ToolCallback` instances**. Calls sent to the underlying server must still use the `search` name that the server advertised.

### 3.1. An Alias Name Is Not a Security Identity

A malicious endpoint could report `serverInfo.name = "orders-mcp"`. Therefore, never use a self-reported server name to **grant permissions**. Real identity must be verified via transport, TLS, identity, endpoint allowlists, and infrastructure policy.

Prefixing helps **disambiguate tool identifiers on the host**; it does not prove a server is trustworthy, does not restrict access, and does not replace catalog filtering.

### 3.2. Same Name, Different Semantics

Two `search` tools may have identical schemas while returning data from completely different domains. Renaming must be paired with clear descriptions, for example:

- `orders_search`: "Search orders within the caller's authorized scope."
- `knowledge_search`: "Search approved support guide documents."

If you only change the names while keeping vague `description`s, the model can still pick the wrong one. **Names and descriptions reinforce each other**; business authorization is still enforced by the server.

## 4. Where Does McpToolNamePrefixGenerator Operate?

In the Spring AI MCP Client integration, clients are auto-created from multi-connection configuration. Once the tool catalog is discovered, a provider can generate the corresponding `ToolCallback`s. `McpToolNamePrefixGenerator` participates in the step that **determines the exported callback names**.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant P as MCP ToolCallbackProvider
    participant A as orders-mcp
    participant B as knowledge-mcp
    participant N as McpToolNamePrefixGenerator
    participant M as ChatModel

    H->>P: Request tool callbacks
    P->>A: tools/list
    A-->>P: search, lookup_order
    P->>B: tools/list
    B-->>P: search, read_article
    P->>N: prefixedToolName(connectionInfo, tool)
    N-->>P: Unique alias for host
    P-->>H: ToolCallbacks with processed names
    H->>M: Prompt and tool definitions
    M-->>H: Invoke orders_search(query)
    H->>P: Execute callback by alias
    P->>A: tools/call(name=search, arguments=query)
    A-->>P: Tool result
    P-->>H: Tool output
```

The diagram illustrates a **custom prefix** implementation. Discovery order and caching behavior may vary across starter versions.

**Important boundary:** `McpToolNamePrefixGenerator` **does not directly alter the contract on the MCP Server**. It renames the callback used inside the host, while the adapter retains client/server/tool metadata to send `tools/call` to the right origin with the right original name.

If an application builds its own tool router outside the Spring AI adapter, the application must ensure both mappings itself:

1. Model-facing alias → permitted callback/connection.
2. Callback/connection → original tool name and `arguments` conforming to `inputSchema`.

## 5. Default Behavior of DefaultMcpToolNamePrefixGenerator

According to the Spring AI MCP Client Boot Starter documentation, if **no custom `McpToolNamePrefixGenerator` bean is provided**, the starter uses `DefaultMcpToolNamePrefixGenerator` to prevent collisions across MCP client connections.

### 5.1. What the Default Generator Does

1. Tracks tool names already assigned across the connections managed by the provider.
2. Normalizes invalid characters according to the version's rules, e.g., `my-special-tool` becomes `my_special_tool`.
3. If the name has no conflict yet, keeps the clean name, e.g., `search`.
4. If the same name appears from another connection, applies a numbered prefix such as `alt_1_search`, `alt_2_search`.
5. Guarantees thread-safety and repeatability for **the same `(client, server, tool)` tuple** over the generator's lifetime.
6. Keeps the resulting name within the **64-character** limit via the implementation's normalization/truncation rules.

Illustrative behavior table:

| Scenario | Original Name | Possible Host-Visible Name |
|---|---|---|
| First non-colliding tool | `search` | `search` |
| Second `search` tool | `search` | `alt_1_search` |
| Third `search` tool | `search` | `alt_2_search` |
| Hyphenated tool name | `my-special-tool` | `my_special_tool` |
| Very long tool name | String over 64 characters | Processed to fit the SDK version's limit |

The values `alt_1`/`alt_2` are examples of **default deduplication behavior**, not stable business labels meaning "orders" or "knowledge".

### 5.2. Idempotency Does Not Guarantee Name Stability Across Deployments

The default generator ensures the same connection/server/tool combination receives its assigned name within its scope. However, when **server initialization/discovery order changes** or the catalog changes after a restart, which server gets the unprefixed `search` may flip.

For example:

- Run A: `orders-mcp` is discovered first → `search`; `knowledge-mcp` → `alt_1_search`.
- Run B: `knowledge-mcp` is discovered first → `search`; `orders-mcp` → `alt_1_search`.

This is a **discovery-order-dependent alias risk**, not a claim about deterministic auto-configuration ordering in any specific version.

If stored prompts, automated workflows, or tests rely on a name **staying stable across deployments**, consider a custom generator with meaningful prefixes and run compatibility tests.

### 5.3. Normalization Can Also Create Collisions

Two originally distinct names can become identical after normalization:

```text
my-special-tool  -> my_special_tool
my_special_tool  -> my_special_tool
```

The generator must resolve conflicts **after** normalization, rather than comparing raw names alone. For custom generators, write unit tests for this exact case as well as cases where two distinct URIs/servers yield the same prefix.

### 5.4. The 64-Character Limit

Many model providers enforce length and character-set limits on tool names. Spring AI's default generator keeps names within 64 characters as documented; exact truncation details may vary by release.

When writing a custom generator, never assume the framework will fix arbitrary strings for you. Make sure to:

- Account for prefix length, separators, and tool name combined.
- Verify the normalized name **is not blank**.
- Ensure truncation never produces two identical names.
- Use a stable hash or fail-fast validation when needed.
- Maintain regression tests for length and character rules against **your actual model provider**.

**Never blindly slice the start or end of a string**, because two long tool names could collapse into the same name.

## 6. McpToolNamePrefixGenerator: Interface and Input Data

In Spring AI's legacy API, the interface lives in:

```java
import org.springframework.ai.mcp.McpToolNamePrefixGenerator;
```

The primary method signature is:

```java
String prefixedToolName(
    McpConnectionInfo connectionInfo,
    io.modelcontextprotocol.spec.McpSchema.Tool tool
);
```

`McpConnectionInfo` carries connection-related metadata, typically including:

| Property | Contents | Usage Notes |
|---|---|---|
| `clientCapabilities` | Capabilities declared by the MCP Client | Not a server identity |
| `clientInfo` | Client name and version | Not necessarily the YAML connection name |
| `initializeResult` | Initialization result containing `serverInfo` | Can read server name/version |
| `serverInfo().name()` | Name reported by the server | Do not use as authentication proof |
| `serverInfo().version()` | Version reported by the server | Does not guarantee permission changes match version changes |
| `tool.name()` | Original tool name from `tools/list` | Used to construct the alias; must preserve mapping to call the server |

**Important:** the signature above **has no standalone `connectionName` parameter**. Do not write examples calling `connectionInfo.connectionName()` without verifying whether your version provides such a property. The YAML connection name, client info, and server info are three objects that can differ.

### 6.1. Three Common Prefix Strategies

| Strategy | Example Output | When Appropriate | Limitations |
|---|---|---|---|
| **Default deduplication** | `search`, `alt_1_search` | Small apps not relying on fixed aliases | Numbered aliases can be hard to read |
| **By business domain** | `orders_search`, `knowledge_search` | Multiple servers needing stable, readable names | Must manage mapping and avoid collisions |
| **By server name + version** | `orders_v1_2_search` | Running multiple API generations side by side | Long names; version bumps break workflows |

For production applications with prompts, caches, or workflows referencing tool names, **governed domain prefixes** are usually easier to control than sequential counters. Still, remember that server-supplied names are not inherently trustworthy or unique.

## 7. Preparing a Spring AI Host with Multiple MCP Connections

This section builds a Spring Boot application acting as an **MCP Client** and hosting `ChatClient`. The MCP Servers do not necessarily run a model.

### 7.1. Maven Dependencies

Example POM excerpt using a version-compatible Spring AI BOM:

```xml
<properties>
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_VERSION</spring-ai.version>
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
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

- `spring-ai-starter-mcp-client` creates MCP Clients and supports tool callback integration in compatible versions.
- `spring-ai-starter-model-openai` is just **one example model provider** so `ChatClient` can perform tool calling.
- For WebFlux transport, you may choose `spring-ai-starter-mcp-client-webflux` instead of the standard client starter when required.
- Never mix incompatible Spring AI, Spring Boot, and MCP Java SDK versions.

### 7.2. `application.yml`: HTTP + stdio

```yaml
spring:
  application:
    name: support-host
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL}
    mcp:
      client:
        type: SYNC
        toolcallback:
          enabled: true
        streamable-http:
          connections:
            orders-http:
              url: ${ORDERS_MCP_BASE_URL}
              endpoint: /mcp
        stdio:
          connections:
            knowledge-local:
              command: java
              args:
                - -jar
                - ${KNOWLEDGE_MCP_JAR}
```

In Spring AI 1.1.x/2.1 configuration:

- `orders-http` and `knowledge-local` are **connection names** defined by the host.
- For Streamable HTTP, `url` is the **base URL** and `endpoint` is the path suffix, typically defaulting to `/mcp`. Avoid appending `/mcp` twice.
- `stdio` launches an executable on the host's machine or container.
- `type: SYNC` selects synchronous MCP Clients; do not mix sync and async in the same auto-config unless your starter version supports it.
- `toolcallback.enabled` enables callback integration, but does not automatically grant all tools to every `ChatClient`.

Example environment variables:

```text
ORDERS_MCP_BASE_URL=https://orders-mcp.example.internal
KNOWLEDGE_MCP_JAR=/opt/mcp/knowledge-server.jar
AI_CHAT_MODEL=<tool-calling-capable model ID>
OPENAI_API_KEY=<secret from secret manager>
```

**Never place MCP access tokens in prompts or tool names.** Configure HTTP auth/mTLS and `stdio` process permissions at the appropriate transport/security layer.

### 7.3. Discovery and Catalog Aggregation Flow

The application can initialize multiple MCP Clients, each connecting to one server. When the provider is used, it discovers tools on each connection, applies filters/prefixes, and builds callbacks.

```mermaid
flowchart TB
    C1[Client orders-http] --> L1[tools/list: search, lookup_order]
    C2[Client knowledge-local] --> L2[tools/list: search, read_article]
    L1 --> F[McpToolFilter]
    L2 --> F
    F --> N[McpToolNamePrefixGenerator]
    N --> P[SyncMcpToolCallbackProvider]
    P --> H[ChatClient]
    H --> M[ChatModel]
```

The diagram shows the **logical flow**. The exact order in which filtering and prefixing execute depends on the implementation, but the end result must be a callback set with unique names containing only approved tools.

## 8. The Simplest Approach: Keeping the Default Generator

If two servers only expose a handful of tools and the application does not depend on fixed aliases, **do not declare a custom generator bean**. The starter will use `DefaultMcpToolNamePrefixGenerator` with its default behavior.

Pros:
- Minimal custom code to maintain.
- Built-in deduplication across MCP connections.
- Built-in normalization and SDK-compliant length limits.
- Integrated into both sync and async providers where supported by the starter.

Cons:
- `alt_1_search` does not indicate whether it searches orders or documents.
- Sequential aliases are awkward in prompt templates, workflows, or audits.
- If a new server is added, discovery order can affect which alias gets assigned.
- This mechanism **is unaware of local Java `@Tool` methods** on the host.

An application should never hardcode "`alt_1_search` is always the knowledge server" unless verified and pinned by configuration, tests, and SDK behavior. When stable names are required, choose explicit prefixes.

## 9. Creating a Custom McpToolNamePrefixGenerator

The example below uses **a mapping between application-approved server names and business prefixes**. When an unlisted server is encountered, the generator **rejects it** instead of generating an arbitrary name.

### 9.1. Implementation with `@Bean`

```java
package example.support;

import org.springframework.ai.mcp.McpToolNamePrefixGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpNamingConfiguration {

    @Bean
    McpToolNamePrefixGenerator stableBusinessToolNames() {
        return (connectionInfo, tool) -> {
            String reportedServerName = connectionInfo
                .initializeResult()
                .serverInfo()
                .name();

            String prefix = switch (reportedServerName) {
                case "orders-mcp" -> "orders";
                case "knowledge-mcp" -> "knowledge";
                default -> throw new IllegalStateException(
                    "MCP server not configured for tool naming: "
                    + reportedServerName
                );
            };

            String originalName = tool.name();

            if (!originalName.matches("[A-Za-z][A-Za-z0-9_]{0,39}")) {
                throw new IllegalArgumentException(
                    "Tool name does not match policy: "
                    + originalName
                );
            }

            String exposedName = prefix + "_" + originalName;

            if (exposedName.length() > 64) {
                throw new IllegalArgumentException(
                    "Tool name exceeds limit: " + exposedName
                );
            }

            return exposedName;
        };
    }
}
```

**This example targets the legacy API** with `prefixedToolName(McpConnectionInfo, Tool)`. It uses a Java switch expression and regex to constrain the tool catalog for the demo system.

Result:

| `serverInfo.name` | MCP Tool Name | Callback Name |
|---|---|---|
| `orders-mcp` | `search` | `orders_search` |
| `knowledge-mcp` | `search` | `knowledge_search` |
| `orders-mcp` | `lookup_order` | `orders_lookup_order` |
| `knowledge-mcp` | `read_article` | `knowledge_read_article` |

Several **intentional** design choices here:

1. **Short, domain-based prefix:** helps both the model and operators identify origin.
2. **Stable names:** independent of `alt_1` counters.
3. **Reject unknown servers:** unlisted servers raise an error so the team must review new sources.
4. **Character and length bounds:** avoids invalid identifiers for model providers.
5. **Do not turn metadata into permissions:** server name is used solely to **build aliases**, never to grant access.
6. **No blind truncation:** the demo rejects invalid names rather than risking post-truncation collisions.

### 9.2. Crucial Limitation: `serverInfo.name` Can Collide or Be Spoofed

`serverInfo.name` is **reported by the MCP Server**. If two connections point to two servers that both report `orders-mcp` and both expose `search`, the generator above produces **the same alias `orders_search`**; you must validate uniqueness across the whole catalog and fail fast.

Therefore:
- Pin endpoints, certificates/identities, and the allowlist of approved servers.
- Verify final alias uniqueness after all tools are discovered.
- Never use self-reported server names as an authorization mechanism.
- When two valid connections share the same `serverInfo.name`, use an application-managed connection-identity mapping or version-appropriate alias/adapter selection rather than trying to infer connection name from `McpConnectionInfo` if the API does not expose it.

### 9.3. Do Not Turn Version Names into Permissions

Spring AI docs show combining server name and version, such as `serverName + "_v" + serverVersion + "_" + toolName`. That helps when running multiple tool versions concurrently, provided you still:
- Normalize dots, hyphens, and invalid characters.
- Enforce the 64-character max length.
- Verify whether the server-reported version is trustworthy in your deployment.
- Manage **breaking changes** when a server bumps its version, changing tool names and invalidating old prompts/tool caches.

Never mistake server version for the MCP protocol version.

## 10. Registering `noPrefix`: Use Only When Truly Needed

Spring AI provides the factory:

```java
McpToolNamePrefixGenerator.noPrefix()
```

To disable prefixes completely in starter versions that support this bean:

```java
package example.support;

import org.springframework.ai.mcp.McpToolNamePrefixGenerator;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class NoPrefixMcpConfiguration {

    @Bean
    McpToolNamePrefixGenerator mcpToolNamePrefixGenerator() {
        return McpToolNamePrefixGenerator.noPrefix();
    }
}
```

**Do not register both this bean and `stableBusinessToolNames()` from the previous section simultaneously.** Choose **one** naming strategy per application/context. Providing multiple beans of the same type without an explicit selection rule can confuse auto-configuration.

### 10.1. Why Is `noPrefix` Risky?

When two MCP Servers both expose `search`, `noPrefix` leaves the host with **two callbacks of the same name**. Per Spring AI documentation, this combination can throw `IllegalStateException` during catalog/callback resolution; never rely on the framework silently picking the right one.

```text
orders-mcp:     search
knowledge-mcp:  search
                 ↓
noPrefix() → duplicate callback name "search"
                 ↓
conflict, tool resolution failure
```

Therefore:
- Only consider `noPrefix()` when **guaranteed there are no duplicate names** and backed by regression tests.
- Never disable prefixes merely to keep legacy prompts shorter.
- If one legacy name must be preserved uniquely, filter out or rename the conflicting tools.
- Never use `noPrefix` as a way to "preserve priority" for a trusted server.

**Security note:** name collisions must be caught before the model is invoked, rather than letting the system silently resolve one and risk running the wrong tool.

## 11. Distinguishing Collisions Between MCP Servers vs. Local `@Tool`s

This is a critical distinction. `DefaultMcpToolNamePrefixGenerator` **only sees tools being aggregated by the MCP callback provider**; it has no visibility into local `@Tool` methods registered separately on the host.

Suppose:

- MCP Server `orders-mcp` has a tool `search`.
- The Java host has a local `@Tool(name = "search")` to search local data.

The MCP generator may keep the MCP tool name as `search`, because within the **MCP** set there is no conflict. Yet when the host passes both local and remote tools to `ChatClient`, the two still collide.

| Scenario | Handled by `DefaultMcpToolNamePrefixGenerator`? | Additional Action Needed |
|---|---|---|
| Two MCP Servers both have `search` | **Yes**, within the MCP provider scope | Verify aliases and permissions |
| MCP Server `search`, local `@Tool(name="search")` | **Not handled automatically in full** | Rename local/remote tool or filter |
| Two local `@Tool`s with the same name | Not the MCP generator's job | Manage names in the local tool registry |
| One MCP server emits two tools with duplicate raw names | Invalid/ambiguous server catalog | Fix server or fail fast |
| Legacy MCP and modern MCP collide on an alias | Depends on the two connection mechanisms | Validate the full merged callback set |
| Names collide after normalizing `-` → `_` | Must check after normalization | Test final aliases |

### 11.1. Protective Behavior of `ChatClient`

In current Spring AI releases, when `ChatClient` uses `.tools(...)` or `.defaultTools(...)`, it validates the assembled callback set and can **throw `IllegalStateException` on duplicate names**, preventing accidental misrouting.

However, if the application calls `ChatModel.call()` directly or builds a **custom tool-calling loop** attaching `ToolCallingChatOptions` manually, the same check **does not necessarily run**. On some execution paths, when two callbacks share a name, resolution by name may **silently pick the first matching callback**.

**Practical conclusion:** when mixing local + MCP tools outside `ChatClient`, the application must **verify name uniqueness itself** or call official validation APIs such as `ToolCallingChatOptions.validateToolCallbacks(...)` if available in your version.

### 11.2. How to Avoid Local/Remote Conflicts

- Use clear namespaces for local tools: `local_search_docs`.
- Configure a custom MCP generator to consistently produce `orders_search`, `knowledge_search`.
- Use `McpToolFilter` to drop an MCP tool if the host does not need it.
- Maintain **a unified final catalog table** covering local, legacy MCP, modern MCP, and other adapters.
- Fail fast if any duplicate names remain after merging.

Never use a `SystemMessage` telling the model to "prefer this tool" as a technical disambiguation mechanism. The model cannot guarantee which callback executes when the registry contains ambiguous names.

## 12. Combining McpToolFilter with Prefixing

**Prefixing resolves names; filtering decides which tools enter the catalog.** Both steps serve distinct purposes.

### 12.1. Why Is Filtering Needed?

A server might advertise:
- `search`: read-only, suitable for the assistant.
- `lookup_order`: read-only, requires authorization checks.
- `delete_order`: mutating operation with side effects.
- `admin_dump`: administrative function the model must never see.

Even if a custom generator renames it to `orders_admin_dump`, it is still **a sensitive tool**. Prefixing does not remove it automatically. Policy filtering and server-side authorization are required.

### 12.2. Example `McpToolFilter`

```java
package example.support;

import java.util.Set;
import org.springframework.ai.mcp.McpToolFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolFilterConfiguration {

    @Bean
    McpToolFilter approvedMcpTools() {
        Set<String> orderTools =
            Set.of("search", "lookup_order");
        Set<String> knowledgeTools =
            Set.of("search", "read_article");

        return (connectionInfo, tool) -> {
            String serverName = connectionInfo
                .initializeResult()
                .serverInfo()
                .name();

            return switch (serverName) {
                case "orders-mcp" ->
                    orderTools.contains(tool.name());
                case "knowledge-mcp" ->
                    knowledgeTools.contains(tool.name());
                default -> false;
            };
        };
    }
}
```

This is a **catalog allowlist**, not authorization. Because `serverName` comes from server-reported metadata, verify endpoint identity separately at the transport/security layer. Also validate approved connection/endpoint names in your application architecture.

Never treat server-advertised descriptions as proof a tool is read-only. `description` and tool hints may not reflect all side effects. Mutating operations require backend confirmation, authorization, and idempotency policies.

### 12.3. Policy Order and Uniqueness

A sound pipeline:

1. Connect only to approved servers/endpoints.
2. Discover each server's `tools/list` catalog.
3. Filter by the appropriate tool allowlist.
4. Generate aliases via `McpToolNamePrefixGenerator`.
5. Check for duplicates after normalization/truncation.
6. Merge with local `@Tool`s, other adapters, and modern MCP tools.
7. Validate the final tool set before passing it to the model.
8. Enforce execution permissions on the server when real calls arrive.

Do not assume the framework's internal step order always matches this verbatim; treat this as **the output invariant** your application must enforce. Once verified against the real API, log filtered-out counts and duplicate alias counts by origin without logging sensitive payloads.

## 13. Using Tool Callbacks in ChatClient

Once the callback provider has applied filtering and prefixing, the host must **supply the approved callback set to `ChatClient`**, rather than letting the model pick freely from every server.

### 13.1. Spring AI 2.x Example

In Spring AI releases featuring `SyncMcpToolCallbackProvider` and `ChatClient.Builder.defaultTools(...)`:

```java
package example.support;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportChatConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            SyncMcpToolCallbackProvider mcpTools) {

        return builder
            .defaultSystem(
                "Only use tools present in the approved catalog. "
                + "If a tool fails, state clearly that it could not be verified."
            )
            .defaultTools(mcpTools)
            .build();
    }
}
```

In some Spring AI 1.x lines, the equivalent method is `.defaultToolCallbacks(provider)`. **Do not mix APIs across versions**; check `ChatClient.Builder` signatures for your locked version.

Understand that:
- `SyncMcpToolCallbackProvider` builds **host-side** callbacks from the MCP catalog.
- `McpToolNamePrefixGenerator` sets **the host-visible name** when callbacks are created.
- When the model invokes `orders_search`, the callback must send `tools/call` with `name="search"` to the orders MCP Server.
- `ChatClient` does not automatically load MCP resources or prompts simply because tools were attached.

### 13.2. Supplying Tools Per Call

When user permissions differ, it may be better to select tools **per request** instead of attaching every tool as defaults. The exact API depends on your version, such as `.tools(mcpTools)` in Spring AI 2.x.

However, **an `McpToolFilter` bean is usually a provider/application-level policy** and does not automatically read each request's principal. For multi-user applications, build a dedicated per-user tool selection layer, and ensure the server still checks authorization on every `tools/call`.

### 13.3. Alias Quality Affects Tool Selection

A name like `orders_search` conveys far clearer semantics than `alt_1_search`. Still, a model only selects the right tool if:
- The description clearly explains data scope.
- The input schema is straightforward and required parameters are accurate.
- Overly similar tools do not create ambiguity.
- The host does not exceed the provider's tool count or token limits.
- Prompts do not tell the model to call an alias name that changed after a deploy.

**Prefixing is a catalog design decision**, not merely a workaround for a technical exception.

## 14. Verifying the Call Flow: Aliases Differ from Wire Names

A common bug is renaming the host callback and accidentally sending that alias straight to the MCP Server.

### 14.1. Original Definition

MCP Server `orders-mcp` advertises:

```json
{
  "name": "search",
  "description": "Search orders by keyword",
  "inputSchema": {
    "type": "object",
    "properties": {
      "query": {"type": "string"}
    },
    "required": ["query"]
  }
}
```

On the host, the generator assigns alias `orders_search`. `ChatModel` may return:

```json
{
  "name": "orders_search",
  "arguments": {
    "query": "DH-1001"
  }
}
```

This is a **tool call at the model/host boundary**, not the JSON-RPC `tools/call` over the wire to the MCP Server.

### 14.2. Request Sent to the MCP Server

The callback must translate the alias back to **the original name `search`** and send:

```json
{
  "jsonrpc": "2.0",
  "id": 27,
  "method": "tools/call",
  "params": {
    "name": "search",
    "arguments": {
      "query": "DH-1001"
    }
  }
}
```

If `"name": "orders_search"` is sent in `tools/call` to a server that only has `search`, the server may reject it as an unknown tool. Restoring alias → original name is the adapter/registry's responsibility—never try to solve it by telling the LLM to "strip the prefix" itself.

### 14.3. What to Verify in Integration Tests

- Real `tools/list` from `orders-mcp` still returns `search`.
- The host-side `ToolCallback` is named `orders_search`.
- The model receives `orders_search` with the matching schema.
- When that callback runs, **`orders-mcp` receives `tools/call(name="search")`.**
- When `knowledge_search` runs, **`knowledge-mcp` receives `tools/call(name="search")`.**
- Neither server receives `orders_search`/`knowledge_search` as a raw name unless it actually advertised that name.
- Both servers enforce business authorization for the caller.

## 15. Harder Scenarios Beyond Simple Name Collisions

### 15.1. Two Servers Reporting the Same `serverInfo` Name

If two servers both report `serverInfo.name = "orders-mcp"`, a generator prefixing by server name will produce colliding aliases. Maintain a registry mapping **verified connection identity → alias** rather than trusting self-reported names, or fail fast so operators fix the configuration.

### 15.2. A Server Renames a Tool After an Upgrade

If a server renames `search` to `search_orders`, a prefixing generator turns `orders_search` into `orders_search_orders`. Prompts or workflows referencing the old alias will break even though the transport stays healthy. Use versioning, migrations, and pre/post-deploy catalog diff tests.

### 15.3. Multiple Servers with Similarly Named Tools but Different Schemas

One `search` expects `{"query":"..."}`, while another expects `{"customerId":"..."}`. Both callbacks must preserve **their respective origin's `inputSchema`**. Renaming must never attach one server's schema to another server's handler.

### 15.4. New Tools Appearing While the Client Is Running

If a server emits `notifications/tools/list_changed` in a supporting version, the MCP Client may refresh its catalog. After refreshing:
- A new tool might collide with an existing alias.
- Model/tool caches might still hold stale schemas.
- The prefix generator may need stable mapping state or a controlled rebuild procedure.

Do not assume `McpToolNamePrefixGenerator` emits notifications or hot-swaps a live `ChatClient`'s catalog by itself. That belongs to the lifecycle/discovery layer.

### 15.5. Tool Names from Untrusted Sources

Names like `"admin-delete-all"` or unusually long strings can violate model provider rules. Apply filtering/normalization and tests. **Never infer safety from a descriptive tool name.** Verify behavior and permissions through independent policy.

### 15.6. Large Tool Counts

If each server exposes hundreds of tools, loading all of them into `ChatClient` bloats prompts/catalogs, degrades selection accuracy, and can exceed model API limits. Filter by use case, pass only the tools needed for a turn, and avoid unpredictable dynamic renames.

## 16. Modern MCP: `McpModernToolNamePrefixGenerator` Differs from Legacy

Newer Spring AI lines support connections using the **MCP 2026-07-28** protocol (commonly called **modern**). Prefixing for modern connections **does not use the same interface** as legacy.

| Aspect | Legacy Connections | Modern Connections |
|---|---|---|
| Extension point | `McpToolNamePrefixGenerator` | `McpModernToolNamePrefixGenerator` |
| Typical default | Keep first name, `alt_1_...` on collision | `<connection>_<tool>` |
| Example | `search`, `alt_1_search` | `orders_search`, `knowledge_search` |
| Related filter | `McpToolFilter` | `McpModernToolFilter` |
| Prefixed name | Check constraints per implementation | Preserves connection prefix; length/truncation per modern rules |
| When using both | Check callback names across sources | Do not reuse a legacy bean to configure modern |

Spring AI 2.1.0 documentation notes that **modern default tool names** combine `connection name` and `tool name`, e.g., `tickets_search`. For long names, the implementation applies stable truncation with a disambiguating suffix to reduce collisions. Customizers can be registered via an `McpModernToolNamePrefixGenerator` bean.

### 16.1. Do Not Confuse the Two Interfaces

```java
// Illustrating the two distinct types only.
// Legacy:
McpToolNamePrefixGenerator legacyNames;

// Modern:
McpModernToolNamePrefixGenerator modernNames;
```

These are **illustrative type declarations**, not runnable configuration. When a host has modern connections, a custom `McpToolNamePrefixGenerator` bean **does not automatically apply** to them. Use `McpModernToolNamePrefixGenerator` per your installed version's API.

Similarly, legacy `McpToolFilter` does not replace modern `McpModernToolFilter`. In Spring AI 2.1.0, an application with modern connections and a custom legacy filter must check requirements for declaring a separate modern filter to avoid startup failures.

### 16.2. Mixing Legacy and Modern Connections

When an application ingests tools from both generations, validate **final name uniqueness** after merging. Spring AI checks for duplicates between legacy and modern tools in supported integration paths, but you should not assume custom callbacks or local tools are automatically covered in every path.

If your project only targets Spring AI 1.x/legacy, do not add modern beans "just in case". Add them only when upgrading the SDK and actually using modern connections.

## 17. Testing and Monitoring the Tool Catalog

Name collisions are **contract and routing bugs**, so tests must verify names, origins, and execution—not merely that the application boots.

### 17.1. Test Matrix

| ID | Case | Expected Result |
|---|---|---|
| N01 | Single server with `search` | Default generator produces a valid name |
| N02 | Two MCP Servers with `search` | Distinct callback names |
| N03 | Three servers with `search` | No duplicates, e.g., `alt_1`/`alt_2` |
| N04 | Custom generator with two distinct servers | `orders_search` and `knowledge_search` |
| N05 | Two servers sharing `serverInfo.name` | Duplicate alias detected/handled |
| N06 | Names `my-special-tool` and `my_special_tool` | Do not collapse to the same alias after normalization |
| N07 | Tool name over 64 characters | Safe truncation policy or fail-fast |
| N08 | Tool name with unsupported characters | Rejected or normalized per policy |
| N09 | `noPrefix()` bean with two same-named tools | Collision detected; wrong tool never runs |
| N10 | One MCP tool and one local `@Tool` share a name | Merged callbacks checked and resolved explicitly |
| N11 | Discovery order of clients changes | Alias stability matches requirements |
| N12 | Server renames `search` to `search_orders` | Breaking change detected |
| N13 | Tool schema changes | Callback uses the right server's schema |
| N14 | Filter excludes `admin_dump` | Tool is not exposed to the model |
| N15 | Unapproved new server | Fail-fast or excluded from catalog |
| N16 | Model picks `orders_search` | `orders-mcp` receives raw `search` |
| N17 | Model picks `knowledge_search` | `knowledge-mcp` receives raw `search` |
| N18 | HTTP server disconnects, stdio crashes | Never silently falls back to same-named tool on another server |
| N19 | Paginated `tools/list` with `nextCursor` | All tools collected before collision checks |
| N20 | Sync and async clients | Generator/adapter matches client type |
| N21 | Legacy and modern share an alias | Collision detected after merge |
| N22 | Unauthorized user request | Server rejects even if tool alias is valid |
| N23 | Side-effecting tool retried after timeout | No duplicate side effects created |
| N24 | Spring AI / MCP SDK upgrade | Tool catalog snapshot and routing remain valid |

### 17.2. Checking Callback Names in Code

A test can inspect callbacks from the provider and assert uniqueness:

```java
package example.support;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

class ToolCatalogContractTest {

    @Test
    void namesAreUniqueAndWithinLimit(
            ToolCallbackProvider approvedMcpTools) {

        List<String> names = Arrays.stream(
                approvedMcpTools.getToolCallbacks())
            .map(ToolCallback::getToolDefinition)
            .map(definition -> definition.name())
            .toList();

        assertEquals(names.size(), names.stream().distinct().count());
        assertTrue(names.stream().allMatch(
            name -> !name.isBlank() && name.length() <= 64
        ));
    }
}
```

**This is skeleton code illustrating assertion logic**, not a standalone runnable JUnit test: standard JUnit will not inject `ToolCallbackProvider` into a `@Test` parameter without Spring TestContext or a matching `ParameterResolver`. In a real project, place the check in a `@SpringBootTest` with constructor/field injection, or call a plain Java helper from an integration test with wired beans.

### 17.3. Routing Integration Test

Mock two MCP Servers that record incoming requests:
- `orders-mcp` exposes `search` returning `"ORDER_RESULT"`.
- `knowledge-mcp` exposes `search` returning `"DOC_RESULT"`.

After initialization, invoke callbacks `orders_search` and `knowledge_search` (per custom policy). Verify the matching server receives `tools/call.params.name = "search"`, receives the exact `arguments`, and executes **exactly once**.

If an alias hits the wrong server, the test must fail even if both schemas match and both return HTTP 200. The goal is **the right origin**, not merely "any response".

### 17.4. Pre- and Post-Deployment Catalog Snapshots

Store a snapshot manifest **free of sensitive data**:

```json
[
  {
    "connection": "orders-http",
    "server": "orders-mcp",
    "originalName": "search",
    "exposedName": "orders_search",
    "schemaVersion": "v1"
  },
  {
    "connection": "knowledge-local",
    "server": "knowledge-mcp",
    "originalName": "search",
    "exposedName": "knowledge_search",
    "schemaVersion": "v1"
  }
]
```

`schemaVersion` in this example is **application-defined test metadata**, not a mandatory field in an MCP tool definition. The manifest should be built from real collected data and can include schema/description fingerprints alongside verified server IDs.

Diffing the manifest detects:
- Aliases that shifted after a restart.
- Tools unexpectedly dropped by a filter.
- Server name or schema changes.
- Newly introduced name collisions.
- Broken connection → tool mappings.

### 17.5. Production Observability

Monitor:
- Active MCP connection count and discovered tool counts.
- Filtered-out tool counts, renamed alias counts, and collision detections.
- Latency and timeouts for `tools/list` and `tools/call` per connection.
- Tool invocation counts, error counts, and trace IDs tagged with both host alias and raw tool name.
- Catalog changes after reconnects or server upgrades.

Never log access tokens, full sensitive arguments, or personal data payloads. Logging tool and connection names must also not become a data leak if names contain sensitive details.

## 18. Security and Trust Boundaries

### 18.1. Prefixing Is Not an Authorization Mechanism

A tool renamed to `orders_delete_order` is clearer than `delete_order`, yet **remains dangerous** if the model can invoke it without permission checks. Always:
1. Connect only to approved MCP Servers.
2. Filter the host catalog down to required capabilities.
3. Expose only permitted tools to the model.
4. On the MCP Server, authenticate the principal and authorize every `tools/call`.
5. For side-effecting operations, enforce confirmation, idempotency, and business-state checks.

A server could declare `readOnlyHint=true` while still causing side effects. Never grant permissions based on server-supplied names, descriptions, or hints.

### 18.2. Preventing Tool Confusion and Shadowing

**Tool shadowing** happens when a tool from an untrusted source shares a name/alias with a trusted tool. If a router executes "whichever callback comes first", the model may believe it invoked the legitimate tool while actually running another.

Especially in loops calling `ChatModel.call()` directly, do not assume `ChatClient` will catch duplicates for you. Always validate **final merged names** or enforce stable namespacing.

### 18.3. Never Put Credentials in Tool Names

Do not embed tokens, user IDs, emails, phone numbers, or tenant secrets in prefixes. Tool names appear in logs, prompts sent to model providers, and observability tools.

Never treat `serverInfo.name`, `McpConnectionInfo.clientInfo()`, or connection labels as credentials. They are descriptive identifiers; security requires its own layer.

### 18.4. Resources and Prompts Remain Independent

`McpToolNamePrefixGenerator` only handles **tools** in the MCP tool callback integration. It does not automatically rename `resources/list` URIs or `prompts/list` names. If a host connects to multiple MCP Servers exposing overlapping resource URIs or prompt names, design separate identification and selection logic.

Do not assume an alias like `knowledge_search` guarantees that every document retrieved from MCP resources is trustworthy. When using `ChatClient`, the host must still evaluate resource/prompt content to defend against prompt injection.

## 19. Hands-On Exercise: Resolving a Colliding Catalog for a Sales Assistant

**Context:** A Spring AI application has a `ChatClient` connected to three sources:

1. `orders-http` — MCP Server `orders-mcp` exposing `search` and `lookup_order`.
2. `knowledge-local` — MCP Server `knowledge-mcp` exposing `search` and `read_article`.
3. A local Java tool `@Tool(name = "search")` used by a legacy feature.

**Requirements:**

1. Configure both MCP connections via Streamable HTTP and `stdio`, using environment variables for the URL and executable.
2. Boot with `DefaultMcpToolNamePrefixGenerator` and record the actual callback names from each server.
3. Temporarily try `McpToolNamePrefixGenerator.noPrefix()` to observe the conflict—**never ship this configuration to production**.
4. Create a custom generator bean adding `orders_` and `knowledge_` prefixes as in Section 9.
5. Keep `McpToolFilter` allowing only the four tools in this exercise's scope.
6. Rename the local tool to `local_search` or filter it so it does not collide with remote tools.
7. Use `ChatClient` with the approved callbacks to ask: "Find order DH-1001" and "Find the return policy guide."
8. Verify against MCP test servers that the model-selected alias maps back to **`originalName = "search"`** on the right connection.
9. Perturb discovery order and bump server version; verify custom aliases remain consistent.
10. Test `my-special-tool`, long names, and multiple tools colliding after normalization.
11. If your dependencies support both legacy and modern MCP tool callbacks, test merging them and verify no duplicate final names exist.
12. Test unauthorized requests and side-effecting tools to ensure prefixes never bypass authz.
13. Save a manifest of tool names, connections, schema fingerprints, and integration test results as a deployment baseline.

**Acceptance criteria:** the final catalog has no duplicate names; every alias maps to the right original server/tool; the local `@Tool` is not shadowed; the filter excludes unnecessary sensitive tools; errors are handled cleanly; and tests prove accurate provenance.

## 20. Summary

- **`McpToolNamePrefixGenerator`** is the Spring AI MCP Client extension point for naming callbacks when aggregating tools from multiple MCP Servers.
- `DefaultMcpToolNamePrefixGenerator` provides **name normalization, `alt_1_...` deduplication, concurrency safety, and length bounding** across MCP connections.
- **Host callback names differ from original tool names**: the model may call `orders_search`, while the MCP Client must send `tools/call(name="search")` to the orders server.
- When stable, readable aliases are needed, register a custom `McpToolNamePrefixGenerator` bean implementing `prefixedToolName(McpConnectionInfo, Tool)`, enforcing naming bounds, uniqueness, and endpoint identity.
- **`McpToolNamePrefixGenerator.noPrefix()` is risky** when multiple MCP Servers share tool names; avoid disabling prefixes without tests.
- The default generator operates within the **MCP tools** set and **does not automatically track local `@Tool`s** or other host callbacks. Validate names after merging everything.
- **`McpToolFilter` and prefixing solve different problems:** filtering selects exportable tools; prefixing creates unique identifiers. Neither **replaces server-side authorization**.
- **Modern MCP connections** use a separate `McpModernToolNamePrefixGenerator` extension point and typically format names as `<connection>_<tool>`. Do not misapply legacy beans to modern connections.
- Testing must verify **alias → connection → original tool → right result**, alongside normalization collisions, long names, discovery ordering, and SDK upgrades.

**Self-check question:** An application has two MCP Servers both exposing `search`, plus a local `@Tool(name="search")`. You enabled `DefaultMcpToolNamePrefixGenerator`—have all collisions been resolved? **No.** The default generator handles name collisions **across MCP connections**. It does not automatically account for all local tools. You must rename/filter local vs. remote tools and validate the final merged callback set before exposing tools to the model. Doing so prevents misrouting, while the server must still authenticate and authorize business permissions.

## 21. Version Reference Documentation

- [Spring AI 1.1 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/1.1/api/mcp/mcp-client-boot-starter-docs.html): `McpToolFilter`, `McpToolNamePrefixGenerator`, default generator, `noPrefix()`, and auto-configuration.
- [Spring AI — MCP Client Boot Starter 2.1](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): connection configuration, prefix generators, and modern/legacy differences.
- [Spring AI — McpToolNamePrefixGenerator Java API](https://docs.spring.io/spring-ai/docs/2.0.0-SNAPSHOT/api/org/springframework/ai/mcp/McpToolNamePrefixGenerator.html): `prefixedToolName(McpConnectionInfo, Tool)` and `noPrefix()` signatures.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): passing MCP tools to `ChatClient`, local tools, and local/remote conflicts.
- [Spring AI — Modern MCP Connections](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/mcp/client/modern.html): `McpModernToolNamePrefixGenerator` and `McpModernToolFilter`.

When upgrading, verify the **Spring AI BOM, MCP Java SDK version, protocol version, transport, and actual callback catalog**. Examples in this lesson illustrate architecture and practice; dedicated academic QA review of the module is performed separately after authoring.
