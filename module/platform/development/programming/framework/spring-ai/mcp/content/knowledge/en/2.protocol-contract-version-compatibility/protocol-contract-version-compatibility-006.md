# Catalog Pagination and Cursor Handling When Listing Server Capabilities

In the **Protocol Contract and Version Compatibility** chapter, we examine how an **MCP Client** discovers the full catalog of **tools, resources, resource templates, and prompts** exposed by an **MCP Server**. When a catalog is large, the server may return multiple pages. The client must continue requesting pages with a **cursor** until all pages are received; otherwise, the AI application risks missing tools, resources, or prompt templates.

This is a key part of **Spring AI MCP**: Spring AI implements the Model Context Protocol so AI applications can use tools, resources, and prompts through a shared contract; the application must also connect MCP Server/Client, integrate `ChatClient`, choose a transport, protect access permissions, and test failure scenarios. **Catalog pagination** sits at the *capability discovery* step, before the host decides which tools to supply to `ChatClient` or which resources and prompts to read.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why MCP catalog pagination is needed and accurately identify which listing methods support cursors.
2. Read the structure of `params.cursor` and `result.nextCursor` in JSON-RPC messages.
3. Implement a loop that fetches every page without dropping items, looping infinitely, or mixing results across servers.
4. Distinguish the responsibilities of the MCP Server, MCP Client, MCP Java SDK, and Spring AI in page traversal.
5. Handle expired cursors, changing catalogs, disconnections, access permissions, and version differences.
6. Design integration tests ensuring the entire catalog is discovered before exposing tools to the model.

## 2. Why Do MCP Catalogs Need Pagination?

An MCP Server may expose a few simple tools or hundreds of tools across multiple business domains. Resources may represent documents, policies, forms, or reports; prompts may be organized across many scenarios. Returning all metadata in a single response can inflate payload sizes, consume excessive memory, lengthen startup time, and complicate client handling while the catalog changes.

**Pagination** splits the catalog across multiple responses. After returning a portion of the results, the server may provide `nextCursor`; the client uses that value to request the next page. The cursor value is issued by the server, and the client merely passes it back verbatim across calls.

For example, consider a sales assistant application using an MCP Server named `commerce-mcp`:

- The first tool page contains `lookup_order` and `check_inventory`.
- The second page contains `calculate_shipping` and `create_return_request`.
- If the application only reads the first page, the model will never see `calculate_shipping` even though the server actually exposes it.

**Catalog pagination differs from business-data pagination.** `tools/list` lists *tool definitions*, whereas `tools/call` may return *business data* queried by a tool. If the `search_orders` tool needs to paginate order results, that is that tool's own contract, not the `nextCursor` of `tools/list`.

### Four Methods to Pay Attention To

| MCP Method | Data Listed | Array Field in `result` | What Is the Cursor Used For? |
|---|---|---|---|
| `tools/list` | Definitions of tools provided by the server | `tools` | Fetch more tools |
| `resources/list` | Concrete resources with URIs | `resources` | Fetch more resources |
| `resources/templates/list` | URI templates for parameterized resources | `resourceTemplates` | Fetch more resource templates |
| `prompts/list` | Prompt template definitions and arguments | `prompts` | Fetch more prompts |

These methods belong to the **catalog exposed by the server**. Do not conflate them with `roots/list`: roots are capabilities that the **client** can provide to the server, so the communication direction and purpose are different. Also never reuse a cursor from `tools/list` to call `resources/list`.

## 3. Pagination Contract in JSON-RPC

MCP uses **JSON-RPC 2.0** as its invocation structure. For listing methods that support pagination, the `cursor` field in `params` is used to continue, and `nextCursor` in `result` points to the next page if more data remains.

### 3.1. First Call: No Cursor Yet

The client can send a `tools/list` request without a cursor:

```json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/list",
  "params": {}
}
```

The server can return the first page:

```json
{
  "jsonrpc": "2.0",
  "id": 101,
  "result": {
    "tools": [
      {
        "name": "lookup_order",
        "description": "Look up order details by order ID",
        "inputSchema": {
          "type": "object",
          "properties": { "orderId": { "type": "string" } },
          "required": ["orderId"]
        }
      },
      {
        "name": "check_inventory",
        "description": "Check inventory by product SKU",
        "inputSchema": {
          "type": "object",
          "properties": { "sku": { "type": "string" } },
          "required": ["sku"]
        }
      }
    ],
    "nextCursor": "cursor-tools-b7f2"
  }
}
```

The `tools` array in the response **is not yet the entire catalog**. It is specifically the presence of `nextCursor` that tells the client another page remains; do not use the number of elements in the array to guess whether the list has ended.

### 3.2. Requesting the Next Page

The client uses the **exact string** received in `nextCursor`:

```json
{
  "jsonrpc": "2.0",
  "id": 102,
  "method": "tools/list",
  "params": {
    "cursor": "cursor-tools-b7f2"
  }
}
```

The server returns the next tools:

```json
{
  "jsonrpc": "2.0",
  "id": 102,
  "result": {
    "tools": [
      {
        "name": "calculate_shipping",
        "description": "Calculate estimated shipping fee",
        "inputSchema": {
          "type": "object",
          "properties": { "postalCode": { "type": "string" } },
          "required": ["postalCode"]
        }
      },
      {
        "name": "create_return_request",
        "description": "Create a return request after authentication and confirmation",
        "inputSchema": {
          "type": "object",
          "properties": { "orderId": { "type": "string" } },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

The response no longer includes `nextCursor`, so the client knows it has reached the **end of the catalog as of query time**. In total, the client discovered four tools, even though each page contained only two.

> **Core rule:** When `nextCursor` is present, continue requesting with the corresponding `params.cursor`. When `nextCursor` is absent, the listing pass is complete. Never fabricate a cursor, guess the last page from item counts, or request additional pages by incrementing a sequence number.

### 3.3. When the Server Does Not Paginate

A small server may return its entire catalog on the very first call:

```json
{
  "jsonrpc": "2.0",
  "id": 103,
  "result": {
    "prompts": [
      {
        "name": "reply_customer",
        "description": "Draft a reply to the customer"
      }
    ]
  }
}
```

The response **has no `nextCursor`** and is still completely valid for a pagination-aware client. Clients must work cleanly in both cases: single-page and multi-page catalogs.

### 3.4. No Standard `limit`, `offset`, and `total` in Basic Listing Calls

In the MCP catalog pagination contract, clients use a **server-issued cursor**; there is no mandatory requirement for clients to pass `page`, `offset`, `pageSize`, or receive `totalCount`. Therefore:

- **The server** may choose the number of items per page based on its own limits.
- **The client** should not send `pageSize` assuming every server understands it, unless an extension is explicitly agreed upon by both sides.
- **The user interface** should not assume it knows the total page count when the server has provided no separate mechanism for totals.
- **The application** cannot infer "done" simply because the latest page has fewer items than the previous one.

An empty page must still be handled according to its `nextCursor`. If the server returns `tools: []` **and still includes `nextCursor`**, the client may still need to continue, while applying bounds to guard against abnormal loops.

## 4. A Cursor Is an Opaque Token

A cursor is data **issued by the server to resume a listing pass**. The client does not need and should not rely on its internal structure. The string `cursor-tools-b7f2` in the example is purely illustrative; in practice, the token may be a random value, a session reference, or signed data.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    C->>S: tools/list (no cursor)
    S-->>C: tools A, B + nextCursor c1
    C->>S: tools/list (cursor c1)
    S-->>C: tools C, D + nextCursor c2
    C->>S: tools/list (cursor c2)
    S-->>C: tools E, F (no nextCursor)
    Note over C: Complete catalog: A, B, C, D, E, F
```

### What Must the Client Never Do with a Cursor?

1. Never decode, parse, or modify characters in the cursor to compute the next page.
2. Never mix cursors across `tools/list`, `resources/list`, `resources/templates/list`, and `prompts/list`.
3. Never reuse a cursor from MCP Server A on MCP Server B, even if both servers have identically named tools.
4. Never reuse an old cursor after access identity, tenant, server-side filters, or connection context changes, unless the server explicitly permits it.
5. Never assume a cursor lasts forever, remains stable across sessions, or can paginate backward.

**Cursors may carry session-sensitive data.** If a token embeds state or access context, do not print it verbatim into public logs, shared URLs, or messages sent to the model. Protect the cursor as a protocol value, even though it is not equivalent to a credential.

### How Does the Server Store State?

This is a **server implementation choice**, not a cursor format mandated by MCP:

| Implementation Approach | Idea | What to Control |
|---|---|---|
| Stateful cursor | Server stores a snapshot/position; cursor is a lookup key | TTL, memory limits, cleanup of expired sessions |
| Self-contained cursor with integrity check | Token encodes page info, data version, or position key | Sign token, enforce expiration, bind to access context |
| Keyset over ordered data | Cursor references the last item's key and a deterministic sort order | Unique sort key, handling data mutations between pages |

For example, a server may iterate tools ordered by `(name, id)` or a stable internal identifier, then issue a cursor pointing to the last item on the page. The client only sees the cursor string and **must not rely on that internal order or format to compute the next page**.

## 5. Traversing Cursors Properly on the MCP Client

### 5.1. Reference Algorithm

The client should execute a sequential loop for **each catalog**:

```text
cursor = absent
seenCursors = empty set
items = empty list

loop:
    response = call list method(cursor if present)
    validate JSON-RPC response and result structure
    append valid items to items

    if result has no nextCursor:
        return all items

    if nextCursor has been seen before:
        report cursor loop error

    add nextCursor to seenCursors
    cursor = nextCursor

    if page limit, item limit, or time limit exceeded:
        report incomplete catalog error
```

```mermaid
flowchart TD
    A[Start, cursor absent] --> B[Send list request]
    B --> C{Valid response?}
    C -- No --> X[Report error or bounded retry]
    C -- Yes --> D[Collect items, check duplicates]
    D --> E{Has nextCursor?}
    E -- No --> F[Catalog complete]
    E -- Yes --> G{Repeated cursor or limit exceeded?}
    G -- Yes --> H[Report error, do not treat as complete]
    G -- No --> I[Save cursor and fetch next page]
    I --> B
```

**The exact termination condition is the absence of `nextCursor`**, not `items.length == 0`. If an error occurs midway, mark the catalog **incomplete** rather than feeding a partial tool set to the model while claiming the server was fully discovered.

### 5.2. Controlled Multi-Page Collection Pattern in Java

The following snippet is a pure Java component usable in a Spring AI application. It intentionally decouples **how the SDK is called** from **how cursors are traversed**, because Java SDK method signatures can vary across releases. The application's adapter only needs to map a `tools/list` (or similar catalog) response into a `Page<T>`:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class McpCatalogPager {

    private McpCatalogPager() { }

    public record Page<T>(List<T> items, String nextCursor) { }

    @FunctionalInterface
    public interface PageLoader<T> {
        // cursor == null means initial call, do not send params.cursor.
        Page<T> load(String cursor);
    }

    public static <T> List<T> collectAll(
            PageLoader<T> loader, int maxPages, int maxItems) {

        Objects.requireNonNull(loader, "loader");
        if (maxPages <= 0 || maxItems <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        List<T> collected = new ArrayList<>();
        Set<String> usedCursors = new HashSet<>();
        String cursor = null;

        for (int pageNumber = 0; pageNumber < maxPages; pageNumber++) {
            Page<T> page = Objects.requireNonNull(
                loader.load(cursor), "page result"
            );
            List<T> entries = Objects.requireNonNull(
                page.items(), "page items"
            );

            if (entries.size() > maxItems - collected.size()) {
                throw new IllegalStateException(
                    "Catalog exceeds the configured item limit"
                );
            }
            collected.addAll(entries);

            String next = page.nextCursor();
            if (next == null) {
                return List.copyOf(collected);
            }
            if (!usedCursors.add(next)) {
                throw new IllegalStateException("Repeated MCP cursor");
            }
            cursor = next;
        }

        throw new IllegalStateException("MCP catalog page limit exceeded");
    }
}
```

To use this code, an **adapter bound to a specific MCP Java SDK version** must call the appropriate list method, pass `cursor` if present, and map the result array and `nextCursor` to `McpCatalogPager.Page<T>`. The adapter must also translate JSON-RPC errors, auth errors, and timeouts into handleable exceptions. `collectAll` above does not itself add retries, timeouts, identifier deduplication, or caching; those belong as policies in the calling layer.

Example illustrating how the idea connects to a tool catalog:

```java
// This illustrates how to use an application adapter, not an SDK API.
// toolsPageLoader must be implemented via the MCP Java SDK in use.
McpCatalogPager.PageLoader<ToolInfo> toolsPageLoader = /* adapter */ null;

List<ToolInfo> allTools = McpCatalogPager.collectAll(
    toolsPageLoader,
    100,     // maximum 100 pages in one discovery pass
    10_000   // maximum 10,000 tool definitions
);
```

`ToolInfo` and `toolsPageLoader` in this final snippet are **application-defined types/variables** illustrating the integration point; do not copy this snippet as a standalone program. In a real design, provide a concrete adapter using the schema types of your installed SDK and wrap page traversal in a service with an explicit timeout.

### 5.3. Duplicate Items and Ordering

Pagination can produce two identical definitions when data changes between calls or due to a server bug. Clients should enforce a clear policy:

- Within **one MCP Server**, `tool.name` or `prompt.name` is an appropriate key for detecting duplicates inside the same catalog. For resources, consider `uri`; for resource templates, consider `uriTemplate`.
- When aggregating **multiple MCP Servers**, use a `(serverId, itemId)` pair or equivalent namespace. Two different servers may both expose `lookup_order` with different permissions and semantics.
- When two pages contain the same identifier with different definitions, do not silently take the later one and treat the catalog as consistent. Log the conflict, retry discovery, or fail per system policy.
- Never assume return order by name, priority, or update time unless the server guarantees it; the client can sort separately for display **after** full collection.

Deduplication should run **after** ensuring completeness and validity; never use deduplication to mask a repeating-cursor bug.

## 6. Paginating Resources, Resource Templates, and Prompts

The same cursor rule applies across different catalogs, though the **result array field differs**.

### 6.1. Resources

Requesting the next page:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "resources/list",
  "params": { "cursor": "cursor-resources-a4" }
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 201,
  "result": {
    "resources": [
      {
        "uri": "policy://returns/v1",
        "name": "Return Policy",
        "mimeType": "text/markdown"
      },
      {
        "uri": "policy://shipping/v1",
        "name": "Shipping Policy",
        "mimeType": "text/markdown"
      }
    ],
    "nextCursor": "cursor-resources-b9"
  }
}
```

Once the catalog is complete, the client can **select a URI** to call `resources/read`. Listing resources retrieves metadata only; it does not mean every resource's content has been read or injected into the LLM context.

### 6.2. Resource Templates

Resources with dynamic URIs can be advertised via `resources/templates/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "method": "resources/templates/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 202,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "policy://products/{category}",
        "name": "Category Policy",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

In this case there is no `nextCursor`, meaning the template catalog is finished. If the server has more templates and returns `nextCursor`, the client handles it with the same loop. **Resource templates differ from concrete resources**; traversing only `resources/list` can cause the host to miss resources declared through templates.

### 6.3. Prompts

Prompts are listed via `prompts/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 203,
  "method": "prompts/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 203,
  "result": {
    "prompts": [
      {
        "name": "reply_customer",
        "description": "Draft a response for the customer",
        "arguments": [
          { "name": "topic", "required": true }
        ]
      }
    ],
    "nextCursor": "cursor-prompts-n2"
  }
}
```

The client must continue `prompts/list` with the cursor above to see what other templates exist. Afterward, when the application/user selects a template, the host calls `prompts/get` with appropriate arguments. **`prompts/list` does not execute prompts** and does not mean a prompt has been sent to the model.

## 7. Roles of Spring AI and the MCP Java SDK

In the Spring AI ecosystem, there are typically three layers of responsibility:

```mermaid
flowchart LR
    H[Spring AI Host / ChatClient] --> A[Spring AI MCP Client integration]
    A --> J[MCP Java SDK client]
    J <-->|JSON-RPC over transport| S[MCP Server]
    A --> T[Registered tool callbacks]
    H --> R[Resource selection and reading flow]
    H --> P[Prompt selection and retrieval flow]
```

**The MCP Server** determines the catalog, actual ordering, page size, and how cursors are issued and validated. **The MCP Java SDK** executes protocol calls according to the API of the version in use. **The Spring AI MCP integration** hooks the SDK into Spring Boot configuration and can export tool callbacks for `ChatClient`. Finally, **the host** is responsible for choosing which tools/resources/prompts are allowed to participate in model interactions.

### 7.1. Do Not Equate One SDK Call with Full Catalog Traversal

In many MCP Java SDK versions, developers start with operations such as `listTools()`, `listResources()`, or `listPrompts()`. However, **never assume** a single call automatically traverses all pages. Verify:

1. Whether the API version in use **returns `nextCursor`** to the caller or paginates internally.
2. Which method or request object exists to **pass `cursor`** into the next call.
3. Whether Spring AI's auto-configuration classes **collect every page** when building `ToolCallbackProvider`.
4. Whether the paths for resources and prompts handle pagination the same way tools do.
5. When the SDK, starter, or server changes version, which behaviors changed and need re-testing.

If the SDK returns only one page while the application assumes it is the full catalog, `ChatClient` may miss tools without raising a clear error. The most direct verification is using a **mock MCP Server with at least two pages**, then comparing the count and names of tools registered in Spring AI.

### 7.2. Integrating `ChatClient` After Discovery

An application can use the `ToolCallbackProvider` supplied by the Spring AI MCP client to wire tools into `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient customerAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {
        return builder
            .defaultSystem("Only invoke tools authorized by the application.")
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

The example above assumes the application has configured the MCP client and resolved the intended `mcpToolCallbacks` bean. It illustrates **where the tool catalog is consumed in Spring AI**, not proof that the provider auto-paginates. If multiple providers exist, explicitly select which one to use; if the catalog changes, the application needs a mechanism to update tool callbacks for new turns consistent with `ChatClient`'s lifecycle.

Calling `defaultToolCallbacks(...)` also **does not automatically load resources or prompts**. The host must still call the corresponding read/get APIs and decide how to place verified content into the conversation.

### 7.3. Transports Do Not Change Cursor Rules

| Transport | Common Use Case | Impact on Cursors |
|---|---|---|
| `stdio` | Host launches MCP Server as a local process | Cursor is still passed in JSON-RPC `params`; process exit may lose session state |
| Streamable HTTP | MCP Server serves multiple clients over the network | Cursor remains a protocol value; must consider sessions, auth, load balancing, and connection lifecycle |
| Legacy HTTP+SSE | Backward-compatible integration when both ends support it | Catalog semantics depend on MCP/SDK version; must test actual pagination support |

For a stateful server running behind multiple instances, the system must ensure next-page tokens are handled properly, e.g., via shared session storage or integrity-checked self-contained cursors. For stdio servers, when the process restarts, old cursors may no longer be valid; the host should know how to re-discover from the beginning.

## 8. Version Compatibility: Three Things to Check Separately

**MCP protocol version**, **MCP Java SDK version**, and **Spring AI/starter version** are three related but distinct factors:

| Component | Direct Impact | Question to Verify |
|---|---|---|
| MCP protocol version | Methods, schemas, capabilities, and protocol behavior agreed upon by both ends | Have both sides negotiated a mutually supported version? |
| MCP Java SDK version | Classes, client/server methods, message marshalling, and pagination handling | Can it read `nextCursor` and send `params.cursor`? |
| Spring AI/starter version | Autoconfiguration, beans, tool callback integration, transport config | Does it collect the full catalog and pass tools into `ChatClient` as expected? |

Before listing, both sides initialize the connection via `initialize`, exchanging `protocolVersion` and capability info. **Illustrative** initialization message example (replace the version value with one actually supported):

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": { "name": "commerce-client", "version": "1.0.0" }
  }
}
```

Example server response:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "listChanged": true },
      "prompts": { "listChanged": true }
    },
    "serverInfo": { "name": "commerce-mcp", "version": "1.2.0" }
  }
}
```

The client completes initialization per the protocol once both sides accept the version. **Never assume** a new SDK will work with every legacy server or that a server with the `tools` capability handles cursors identically across every version.

**Compatibility behaviors to test explicitly:**

1. Server returns the entire catalog in one page with **no `nextCursor`** → client must finish normally.
2. Server returns `nextCursor` → client must have a way to request the next page; if the SDK lacks support, report a compatibility limitation rather than silently using an incomplete catalog.
3. Server advertises `tools` but not `resources`/`prompts` → do not blindly call unsupported methods.
4. Client and server fail to agree on `protocolVersion` → handle the initialization error per protocol; do not continue calling list methods under stale assumptions.
5. Server sends extension fields or schema differences → apply the parsing policy and compatibility rules of your active version, never silently dropping critical fields like `nextCursor`.

### Managing Versions in a Spring AI Project

For Maven or Gradle, use the managed, compatible dependency set aligned with your chosen Spring AI version; avoid arbitrarily mixing SDKs and starters from mismatched generations. During upgrades, record: Spring AI version, SDK version, server version, negotiated MCP version, and two-page catalog test results. This provides far better evidence than merely checking "connected successfully".

No single compatibility table applies universally to every Spring AI release and every MCP Server; version selection must rely on release documentation and tests against the exact combination you run.

## 9. Mutating Catalogs, Cursor Expiration, and Caching

While the client is traversing pages, the server may add/remove tools, change permissions, or deploy a new release. Therefore, a valid cursor on the first page **does not guarantee** consistent results forever.

### 9.1. Two Server-Side Consistency Strategies

- **Stable snapshot:** the server binds the cursor to a point-in-time snapshot of the catalog for a bounded window. Every page in that listing pass reads from the same snapshot, reducing the risk of missing or duplicate items due to mutations. Snapshot TTL and resources must be managed.
- **Live catalog:** the server paginates over a continuously changing dataset. This can save server state, but clients must be prepared to handle duplicates or missing items when order or data mutates.

MCP does not allow a client to reliably deduce which strategy the server uses from the cursor string alone. When consistency matters, the server should have a clear policy and tests for mid-pagination catalog changes.

### 9.2. When a Cursor Expires or Becomes Invalid

Suppose after page 1, page 2 of `tools/list` fails because the cursor expired:

1. **Do not** fabricate a new cursor by incrementing page numbers or editing strings.
2. Mark the in-progress listing pass as **incomplete**.
3. If possible, restart **from page 1** and discard the partial results from the failed pass; bound the refresh count to prevent infinite retries.
4. If the error stems from missing permissions or an invalid auth session, resolve authentication before refreshing the catalog.
5. If it still fails, return a meaningful error to the host and avoid claiming the full catalog is ready.

Connection failures or timeouts on a **read-only** list method usually permit bounded retries of the same request. However, if the catalog mutated between attempts, results may not align cleanly; when inconsistencies are detected, starting a fresh discovery pass is safer.

### 9.3. When the Server Notifies of Catalog Changes

Some servers advertise `listChanged` and can emit the corresponding notifications:

```text
notifications/tools/list_changed
notifications/resources/list_changed
notifications/prompts/list_changed
```

A notification is a signal for the client to **refresh the relevant catalog** if both server and SDK actually support it; it does not carry the full new tool definitions by default. For resource templates, the client must also consider updating `resources/templates/list` when resources-group contents change.

A practical caching strategy:

- Key cache entries by **server/endpoint + catalog + session/permission context + relevant version or config generation**.
- Only mark a cache entry **complete** after reaching a response with no `nextCursor`.
- Invalidate the cache upon receiving a change notification, permission change, or connecting to a new server session.
- Use a TTL/refresh policy per application requirements when reliable notifications are unavailable.
- If the catalog mutates mid-traversal, abort the stale pass and restart; cap retries to prevent endless churn loops.

Do not use the cursor itself as a standalone cache key across sessions. Caching reduces discovery overhead but never replaces permission checks during **tool execution** or **resource reads**.

## 10. Security and Access Control During Listing

MCP catalogs are metadata, yet they can expose sensitive tool names, internal URIs, or functions a user is not authorized to invoke. Therefore, pagination must preserve trust boundaries end to end:

| Control Point | Practical Requirement |
|---|---|
| `initialize` and connection | Verify server, transport, credentials, and valid protocol version |
| `tools/list`, `resources/list`, `prompts/list` | If catalogs are permission-scoped, only expose items the principal/tenant is allowed to discover |
| `params.cursor` | Bind the cursor to the catalog scope and permission context, validate integrity/expiration; reject another user's cursor |
| Catalog aggregation | Tag items with their source server; filter and apply host policies before passing tools to the LLM |
| `tools/call`, `resources/read`, `prompts/get` | Re-check permissions at invocation time; knowing an item's name does not grant permission to use it |
| Logging and monitoring | Log server, method, page count, latency, item count, and error codes; avoid leaking raw cursors or sensitive data |

**Tool and prompt descriptions are also untrusted data from the server.** From an untrusted server, tool descriptions can carry misleading instructions, and resources can contain prompt injection. The host must select trusted sources, bound data fed to the model, and never elevate received descriptions into privileged system instructions.

Beyond page and item limits, enforce an overall timeout, response size limits, memory limits, and limits on concurrent server queries. A buggy or malicious server sending an endless `nextCursor` can hang application startup if the client has no stopping guard.

## 11. Subtle Bugs and How to Handle Them

| Scenario | Symptom | Appropriate Handling |
|---|---|---|
| Fetching only the first page | Some tools missing from `ChatClient` | Loop until `nextCursor` is absent; test with multi-page catalogs |
| Using `items.size()` as stop condition | Stops early on sparse/empty pages | Rely on the presence of `nextCursor` |
| Repeating cursor (`c1 → c2 → c1`) | Infinite loop | Track seen cursors, enforce page limits, and report incomplete catalog |
| Cursor from another server or catalog | Cursor error or unrelated results | Bind cursors to the exact server, method, session, and permission context |
| Cursor expires between pages | `tools/list`/`resources/list` errors | Discard partial results; bounded refresh from the start |
| Server mutates catalog mid-traversal | Duplicate or missing items across pages | Server-side snapshots, duplicate detection, notification handling, and refresh |
| Two servers both have `lookup_order` | Tool overwritten or misrouted | Namespace by source server; resolve collisions intentionally |
| SDK API does not expose cursor | Catalog silently truncated without exceptions | Upgrade to compatible version or use an adapter capable of passing cursors |
| Server emits `listChanged` continuously | Cache refreshes nonstop | Debounce/throttle or cap refreshes; hold incomplete state when needed |
| Oversized response / endless pagination | High RAM, timeouts, thread starvation | Max pages, max items, timeouts, byte limits, and access control |
| Auth lost between pages | Half-stale, half-fresh catalog | Refresh authentication and run a new discovery pass |

In the UI, if results are only partially loaded, show a **loading or incomplete** status. For AI applications, missing tools due to pagination are even more dangerous than UI glitches because the model may falsely answer *"no suitable tool exists"* even when the server exposes one.

## 12. Contract and Integration Testing Plan

### 12.1. Minimum Test Matrix

| ID | Simulated Data | Expected Outcome |
|---|---|---|
| P01 | First page contains all items, no `nextCursor` | Call list exactly once; catalog complete |
| P02 | Two pages of `tools/list`, first page has `nextCursor` | Collect all tools without dropping page 2 tools |
| P03 | Three pages of `resources/list`, one empty page still has `nextCursor` | Continue properly with cursor, do not stop early |
| P04 | Two pages of `resources/templates/list` | Collect all templates without mixing with `resources` |
| P05 | Two pages of `prompts/list` | Collect all prompts and retain argument metadata |
| P06 | Server returns the same `nextCursor` again | Stop with loop-detection error; no infinite loop |
| P07 | Cursor expires on page 2 | Do not expose partial catalog as complete; bounded refresh |
| P08 | Server mutates catalog while client traverses | Detect conflict or refresh per policy |
| P09 | Two servers expose identical tool names | Keep source and permissions distinct per tool |
| P10 | Missing `prompts` capability | Do not unconditionally call `prompts/list` |
| P11 | Incompatible protocol/SDK version | Report clear error; do not silently drop pages |
| P12 | Very high page count or non-terminating cursor | Hit configured limit and fail safely |

### 12.2. Practical Testing for Spring AI `ChatClient`

1. Spin up a mock MCP Server exposing four tools split across two pages; have the server record received list requests without **logging raw cursor tokens** in production-like logs.
2. Initialize the Spring AI MCP Client using the target transport (stdio or Streamable HTTP) and confirm the client negotiated the protocol version.
3. Observe that the first request omits `cursor`, the second request sends the exact `nextCursor` from the previous response, and traversal stops once no cursor remains.
4. Verify that the `ToolCallback` list passed to `ChatClient` includes all four tool names; test a scenario requiring a tool that appears only on page 2.
5. Repeat similarly for resources and prompts at the MCP Client layer; verify the host only reads resources or retrieves prompts when genuinely needed.
6. Re-run with the server returning invalid cursors, expired cursors, timeouts, and changing catalogs; verify the system flags incomplete catalogs, bounds retries, and never auto-grants permissions to new tools.

In this test, **counting protocol calls and comparing the final item set** is stronger evidence than merely checking HTTP 200 or seeing an MCP connection succeed. A healthy connection can still yield a truncated catalog if the client stops at page 1.

## 13. Hands-On Exercise: Completing Multi-Page Tool Discovery

**Context:** A customer care application uses Spring AI MCP Client to connect to `commerce-mcp` and `ChatClient` to answer users. The server has four tools: `lookup_order`, `check_inventory`, `calculate_shipping`, `create_return_request`, split evenly across two pages. The server also exposes return policies via resources and reply templates via prompts.

**Tasks:**

1. Set up an MCP Server (or mock server) returning page 1 of `tools/list` with two tools and `nextCursor`; page 2 with the remaining two tools and no `nextCursor`.
2. Add resource `policy://returns/v1` via `resources/list` and prompt `reply_customer` via `prompts/list`; test adding a second page for each type.
3. Write an adapter or configure a compatible SDK to collect all pages. With `McpCatalogPager` from Section 5, map returned arrays properly, pass cursors verbatim, and enforce page limits.
4. Before registering tools with `ChatClient`, verify all four tools were discovered; keep each tool's source and permissions distinct.
5. Test repeating cursors, page-2 timeouts, catalog mutations, and a single-page server response.
6. Record the Spring AI version, MCP Java SDK version, negotiated protocol, transport, and test results; explain what can happen if you upgrade only the SDK while keeping an older server.

**Completion criteria:** The application does not miss tools on the last page; resource/prompt catalogs traverse properly; every cursor loop has a stopping bound; caches are never marked complete when an error occurs mid-way; `ChatClient` receives only tools authorized by the host.

## 14. Summary Takeaways

- **`params.cursor`** sends back the previous page's cursor; **`result.nextCursor`** signals another page remains.
- Absence of `nextCursor` is the completion signal; never infer it from empty pages, item counts, or item names.
- A cursor is an **opaque token**: pass it verbatim within the exact catalog, server, session, and permission context.
- `tools/list`, `resources/list`, `resources/templates/list`, and `prompts/list` share the same pagination pattern but return **different array fields**.
- Spring AI and the MCP Java SDK can automate discovery, yet applications must still **verify pagination support in the exact version they run**.
- Catalogs can mutate; guard against cursor loops, enforce query bounds, check for duplicates, define refresh strategies, and flag incomplete results on error.
- Catalog pagination is a discovery step. **Permissions to call tools, read resources, and use prompts** must always be enforced at actual invocation time.

**Self-check question:** An MCP Server returns `tools: []` together with `nextCursor: "c-next"`. Can the client conclude there are no more tools? **No.** The client must still call `tools/list` with `cursor: "c-next"` and consider the catalog complete only when a response lacks `nextCursor`, or report a clear error if loops, limits, or connection issues arise.
