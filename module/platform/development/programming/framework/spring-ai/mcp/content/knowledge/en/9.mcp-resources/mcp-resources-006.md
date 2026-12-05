# Listing Resources and Resource Templates with Pagination

## 1. Goals and Usage Context

In the **SPRING_AI_MCP** module, Spring AI and the Model Context Protocol (MCP) enable AI applications to access **tools**, **resources**, and **prompts** through a unified contract. An MCP Server can expose policy documents, configuration data, operational guides, or report files as **resources**. The MCP Client discovers those resources, and the Host decides which resources are read, injected into `ChatClient` context, or presented to the user.

For example, a customer support assistant needs to locate the “Return Policy” document. The MCP Server can list a fixed URI:

```text
docs://policies/returns
```

However, with millions of help pages, the Server cannot list every URI in a single response. It can expose a **resource template**:

```text
docs://articles/{category}/{articleId}
```

and let the Client explore pages of resources via **cursor-based pagination** when the catalog is too large.

This lesson in **Providing and Managing MCP Resources** addresses six questions:

1. How do concrete resources differ from resource templates and from tools returning resource links?
2. How does the Server advertise the `resources` capability during `initialize`?
3. How does the Client send `resources/list` and `resources/templates/list`?
4. How does pagination with `cursor` and `nextCursor` work without losing or duplicating items?
5. From a discovered URI, how does the Client read content via `resources/read` and handle text/blob payloads?
6. How do you structure implementation and testing on Spring AI MCP Server/Client while preserving security and version compatibility?

**Core principle:** *listing metadata* is different from *reading content*, and *knowing a URI* does not prove the caller has permission to read that URI.

## 2. How Do Resources, Templates, Tools, and Resource Links Differ?

MCP uses related concepts serving distinct purposes:

| Concept | Purpose | Typical Methods / Format |
| --- | --- | --- |
| **Resource** | A resource with a concrete URI and descriptive metadata. | `resources/list` returns catalog; `resources/read` retrieves content. |
| **Resource template** | A parameterized URI rule enabling concrete URI construction from arguments. | `resources/templates/list` returns `uriTemplate`. |
| **Tool** | An action or query invoked with arguments. | `tools/list`, `tools/call`. |
| **Resource link in tool result** | A resource reference appearing as a content block inside a tool result. | `content[].type = "resource_link"`. |
| **Prompt** | A message/instruction template supporting interaction. | `prompts/list`, `prompts/get`. |

For example: `orders.lookup` is a **tool** performing lookup. The tool might return a **resource link** to an invoice; the invoice is a resource if the Server supports reading that URI. Meanwhile, `docs://invoices/{orderId}` is a **template**, not a concrete invoice.

A resource template **does not automatically create or read arbitrary URIs**. The Server must actually provide a handler and control which URIs are valid. Similarly, a resource link from a tool result **does not necessarily appear in `resources/list`**. Clients must verify readability rather than assuming the listed catalog is the complete set of all readable resources.

### 2.1. When to Choose a Resource Instead of a Tool?

- Use a **resource** when the goal is to **provide data or documents for reading**: policies, procedures, reference docs, files with stable addresses.
- Use a **tool** when the goal is to **perform an action or query with business parameters**: creating tickets, placing orders, checking status under authorization logic.
- Use a **resource template** when the number of resources is large or URIs are parameterized, making individual URI listing impractical.
- They can work together: a search tool returns result lists or resource links; the Client reads only selected resources rather than loading the entire corpus into context.

## 3. Before Listing: Initialization and Capabilities

The MCP Client and Server establish a connection over `stdio` or an SDK-supported HTTP transport, exchange `initialize`, and agree on the protocol version.

An illustrative `InitializeResult`:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "resources": {
        "subscribe": true,
        "listChanged": true
      },
      "tools": {}
    },
    "serverInfo": {
      "name": "knowledge-mcp-server",
      "version": "1.0.0"
    }
  }
}
```

Here:

- `capabilities.resources` means the Server advertises the **capability to serve resources**.
- `resources.subscribe: true` indicates the Server supports subscribing to resource updates via the method specified by the protocol version.
- `resources.listChanged: true` indicates the Server can emit notifications when the **resource list changes**.
- `tools: {}` advertises tools, though it does not guarantee the tool list is non-empty.
- `protocolVersion` is the **MCP** version, distinct from `serverInfo.version`, which is the **Server software** version.

This example uses version `2025-06-18` to illustrate JSON-RPC; **this does not assert it is the latest MCP version**. Always consult documentation for the **exact negotiated protocol version** and the Spring AI / MCP SDK in use.

After receiving a valid response, the Client must complete initialization with `notifications/initialized` before sending normal requests. If the Server does not advertise `resources`, the Client should not assume `resources/list` or `resources/read` is available.

**Note:** permission to view a specific resource **is not encoded in capability advertisement**. Actual authorization depends on user identity, Server policy, and the target resource.

## 4. `resources/list`: Discovering Concrete URIs

### 4.1. Request Without a Cursor

Once the Server advertises `resources`, the Client can send:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/list",
  "params": {}
}
```

An illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "docs://policies/returns",
        "name": "Return Policy",
        "description": "Conditions for exchanges and returns",
        "mimeType": "text/markdown"
      },
      {
        "uri": "docs://policies/privacy",
        "name": "Privacy Policy",
        "description": "Personal data processing rules",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

This is **catalog metadata**, not the full policy body. The Client receives only the list of URIs and descriptive metadata; to fetch content, it calls `resources/read` when permitted.

Common resource fields:

| Field | Role | Design Recommendation |
| --- | --- | --- |
| `uri` | Resource identifier; used for `resources/read`. | Stable, no access tokens; clear namespace/scheme. |
| `name` | Display name of the resource. | Short, distinguishing resources in the catalog. |
| `description` | Describes purpose/content. | Improves selection without leaking secrets. |
| `mimeType` | Content format hint. | E.g., `text/markdown`, `application/json`, `application/pdf`. |
| `size` | Estimated byte size when known. | Helps Client decide whether to load immediately. |
| `annotations` or extended metadata | Presentation and selection hints when supported by version. | Never treat metadata as proof of authentication or authorization. |

Not every optional field needs to be present. Clients must handle cases where the Server supplies only `uri` and `name`.

### 4.2. A Resource Is Not Necessarily a Filesystem File

A resource URI can map to a database document, object-storage configuration, service-generated data, or a file. Never assume `docs://policies/returns` is a file path openable directly via HTTP or the local filesystem.

The MCP Server is responsible for **interpreting the URI and retrieving content** per contract. The Host should never blindly turn an untrusted URI into a local path or an internal HTTP request.

## 5. Paginating `resources/list` with Cursors

### 5.1. Response with `nextCursor`

If the catalog has many items, the Server can return one page plus a cursor for the Client to fetch more:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resources": [
      {
        "uri": "docs://kb/001",
        "name": "Guide 001",
        "mimeType": "text/markdown"
      },
      {
        "uri": "docs://kb/002",
        "name": "Guide 002",
        "mimeType": "text/markdown"
      }
    ],
    "nextCursor": "eyJhZnRlciI6IjAwMiJ9"
  }
}
```

`nextCursor` is merely an **example** string. Clients must treat cursors as **opaque tokens**: preserve and send them back verbatim, without parsing, guessing structure, or incrementing sequence numbers.

### 5.2. Fetching the Next Page

The Client sends:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "resources/list",
  "params": {
    "cursor": "eyJhZnRlciI6IjAwMiJ9"
  }
}
```

The Server returns the next slice of resources:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "resources": [
      {
        "uri": "docs://kb/003",
        "name": "Guide 003",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

When a response **lacks `nextCursor`**, the list has ended per the pagination contract for that traversal. Never send an empty cursor to “probe for more” once the Server omits the next page token.

**Do not confuse `cursor` with offset**: `cursor` is a Server-issued token; `offset=20` is only valid under custom app contracts, not standard `resources/list` usage.

### 5.3. Client-Side Pagination Algorithm

```text
cursor = null
seenCursors = set()
resourcesByUri = orderedMap()
maxPages = applicationConfiguredLimit

for pageIndex in 1..maxPages:
    params = {} if cursor is null else {"cursor": cursor}
    response = callMcp("resources/list", params)
    ensureValidMcpResponse(response)

    for resource in response.result.resources:
        if permittedToShowMetadata(resource):
            resourcesByUri[resource.uri] = resource

    next = response.result.nextCursor
    if next is absent:
        return values(resourcesByUri)

    if next in seenCursors:
        fail("Pagination loop detected")

    seenCursors.add(next)
    cursor = next

fail("Pagination exceeds configured page limit")
```

This is **pseudocode**, not directly runnable Java or Spring AI APIs. Depending on requirements, a Client may load only the first page and fetch more when the user scrolls, rather than scanning the entire catalog.

Key safeguards:

1. **Bound pages, items, and time:** prevent infinite loops or oversized lists.
2. **Never modify cursors:** treat as opaque; do not infer IDs or offsets.
3. **Detect repeated cursors:** if a Server accidentally returns the same cursor repeatedly, stop cleanly.
4. **Deduplicate by URI when appropriate:** keeps UI stable if catalog items shift between pages.
5. **Handle errors explicitly:** when one page fails, never silently treat the list as complete.
6. **Bound data passed to the model:** scanning the catalog for a UI or selector does not mean pushing every resource name/description into model context.

### 5.4. Catalog Changes During Pagination

Suppose the Server returns page one (`001`, `002`), and then a new document is inserted at the top of the list. If the Server uses unstable offsets, the Client may encounter duplicates or skipped entries.

**MCP does not guarantee snapshot consistency across every pagination implementation.** The Server should pick an appropriate traversal strategy:

- Stable ordering with a unique tie-breaker key.
- Use a **keyset cursor** if possible, or a cursor referencing a valid traversal snapshot/state.
- Set cursor expiration, handling expired cursors or permission changes.
- Keep metadata filtered to the Client's permissions on every page.
- Never leak internal data via cursors or error messages.

Clients should tolerate catalog changes during traversal and implement a **refresh** mechanism when notified that the list changed.

## 6. `resources/templates/list`: Discovering URI Templates

### 6.1. Why Are Templates Needed?

Lists of millions of articles, logs, or keyed records are unsuitable for exporting every URI via `resources/list`. Instead, the Server publishes a **URI pattern** that the Client uses to construct concrete URIs.

Request:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "resources/templates/list",
  "params": {}
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "docs://kb/{category}/{articleId}",
        "name": "Knowledge Base Article",
        "description": "Read article by category and article ID",
        "mimeType": "text/markdown"
      },
      {
        "uriTemplate": "docs://policies/{policyId}",
        "name": "Policy by ID",
        "description": "Content of an authorized policy",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

The defining required field of a template is `uriTemplate`, distinct from `uri` on a concrete resource. Name/description/MIME type help the Client understand intent, but do not guarantee every variable combination is valid.

**URI templates** follow the protocol-specified template syntax (typically RFC 6570-based). In the example, `{category}`, `{articleId}`, and `{policyId}` are variables; the Client must supply valid values to construct a concrete URI.

Example:

```text
Template : docs://kb/{category}/{articleId}
Variables: category = "shipping"; articleId = "guide-42"
Expanded : docs://kb/shipping/guide-42
```

Expanding is merely URI construction, **not** automatic content reading. The Client still calls `resources/read` over the MCP connection, and the Server must check permissions on the resulting URI.

### 6.2. Why Avoid Arbitrary String Concatenation?

If a user passes `articleId = "../private/report"` or values containing `/`, `?`, `#`, spaces, or Unicode characters, naive string concatenation can produce malformed URIs or widen access scope.

Safe design practices:

- Use a compatible URI template expansion library rather than ad-hoc string replacement for all cases.
- Validate variables by type and business domain, e.g., allowing only letters, digits, and hyphens in article IDs.
- Apply consistent encoding/escaping and canonicalization between Client and Server.
- Server verifies the URI resolves to the right **namespace**, tenant, and permitted data scope.
- Never turn URIs into `file:` or HTTP URLs bypassing application policy.

A syntactically valid URI may still not exist or may be unauthorized for the caller.

### 6.3. Does a Template Mean Every Matching Resource Is Listed?

**No.** A resource template describes a **set of constructible URIs**, not a promise that the Server has enumerated or validated every input variable. URIs generated from a template might never appear in `resources/list`.

Clients can discover templates to build ID-entry UIs, pair them with authorized search tools, or use IDs from business systems — without loading millions of URIs.

## 7. Paginating `resources/templates/list`

The `resources/templates/list` method also supports `cursor` / `nextCursor` pagination per the corresponding MCP contract. The pattern mirrors `resources/list`, except items live under **`resourceTemplates`**, not **`resources`**.

Example Server first-page response:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "docs://kb/{category}/{articleId}",
        "name": "Knowledge Base by Category"
      }
    ],
    "nextCursor": "templates-page-B"
  }
}
```

Client sends:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "resources/templates/list",
  "params": {
    "cursor": "templates-page-B"
  }
}
```

Next page:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "docs://policies/{policyId}",
        "name": "Policy by ID"
      }
    ]
  }
}
```

**The two cursor types must not be mixed.** A cursor returned by `resources/list` must never be passed as a cursor to `resources/templates/list`, unless the Server defines and clearly documents a special convention. Clients should track pagination state separately per method, per Server, and per user/session when required.

Page limits, repeated-cursor detection, expiration handling, and refresh strategies apply identically to template lists. Client-side deduplication keys should use `uriTemplate` plus Server context rather than `name`, since two templates could share a display name.

## 8. After Discovery: Reading Content with `resources/read`

Listing resources or templates **does not return full content**. To fetch specific data, the Client sends `resources/read` with the URI:

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "method": "resources/read",
  "params": {
    "uri": "docs://policies/returns"
  }
}
```

Response with text content:

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "result": {
    "contents": [
      {
        "uri": "docs://policies/returns",
        "mimeType": "text/markdown",
        "text": "# Return Policy\nCustomers may request a return when conditions are met..."
      }
    ]
  }
}
```

Another response may contain binary data via a **base64 `blob`** with an appropriate `mimeType`:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "contents": [
      {
        "uri": "docs://invoices/DH-2048",
        "mimeType": "application/pdf",
        "blob": "JVBERi0xLjQKLi4u"
      }
    ]
  }
}
```

The blob string is only an **illustrative** snippet, not a complete PDF. A result can contain multiple content items according to the contract supported by the SDK. Clients must handle MIME types properly, enforce size limits, and avoid assuming all resources are text suitable for direct prompt injection.

**Access control note:** the Server must authenticate/authorize at **`resources/read` time**, even if metadata was previously listed. Permissions may have changed since the Client fetched the catalog.

### 8.1. Complete Flow with Templates

```mermaid
sequenceDiagram
    autonumber
    participant H as Host / ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant R as Resource Repository
    H->>C: Connect to knowledge base
    C->>S: initialize + initialized
    S-->>C: capabilities.resources
    C->>S: resources/templates/list
    S-->>C: docs://kb/{category}/{articleId}
    H->>C: Select category=shipping, articleId=guide-42
    C->>C: Expand template into valid URI
    C->>S: resources/read concrete URI
    S->>R: Verify permissions and fetch content
    R-->>S: Article
    S-->>C: result.contents
    C-->>H: Resource text
    H->>H: Filter data for AI context
```

A template **is not a download URL**; the Host still uses the MCP Client and appropriate policies to read content.

## 9. List-Changed and Resource-Updated Notifications

Two easily confused events:

| Mechanism | When Does It Fire? | What Should the Client Do? |
| --- | --- | --- |
| **`notifications/resources/list_changed`** | The resource catalog changes and the Server supports `listChanged`. | Refresh the resource list; if appropriate, refresh templates per Client policy. |
| **`notifications/resources/updated`** | Content of a Client-subscribed resource changes, when the Server supports `subscribe`. | Re-read the affected URI if still authorized and actually needed. |

Example list-changed notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
```

This notification **does not carry the full new list**. The Client typically calls `resources/list` again; when needing to refresh templates, call `resources/templates/list` separately. Unless the version/SDK defines explicit synchronization for templates, applications should choose an appropriate refresh schedule rather than assuming notifications automatically cover every metadata kind.

If the Server supports tracking a URI, the Client can send `resources/subscribe`:

```json
{
  "jsonrpc": "2.0",
  "id": 40,
  "method": "resources/subscribe",
  "params": {
    "uri": "docs://policies/returns"
  }
}
```

When an update occurs, an illustrative notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/updated",
  "params": {
    "uri": "docs://policies/returns"
  }
}
```

Not every transport or stateless mode supports stateful interactions and long-lived notifications. Clients should only subscribe when the capability and running SDK version **actually support it**; Servers must manage subscriptions and clean them up on session end or disconnect.

**Distinction:** changing **resource content** does not equate to changing the **resource list**. For example, updating the text of `docs://policies/returns` does not usually introduce a new URI in the catalog.

## 10. Implementation Approach in Spring AI MCP Server

### 10.1. Choosing Starter by Transport

In Spring AI releases with the corresponding MCP Server starters, you can choose:

```xml
<!-- STDIO Server -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

Or choose an HTTP starter matching your web stack:

```xml
<!-- HTTP Server on Spring MVC -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

```xml
<!-- HTTP Server on Spring WebFlux -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
```

Normally you select **one Server starter** matching your environment, aligning versions via a Spring Boot-compatible Spring AI BOM. WebMVC/WebFlux is an **HTTP runtime** choice; it does not determine URI semantics or pagination algorithms.

### 10.2. Distinguishing Tool Registration from Resource Registration

Spring AI commonly supports registering `@Tool` via `MethodToolCallbackProvider`; however, **a resource is not a `@Tool` method**. To expose resources, the application needs the **resource specification / resource handler** mechanism of the **MCP Server SDK** or equivalent integration API supported by your Spring AI release.

Verify on your actual release:

- API to register **fixed resources**: `uri`, `name`, `mimeType` metadata and URI read handler.
- API to register **resource templates**: `uriTemplate`, metadata, and handler resolving concrete URIs.
- How the Server handles `resources/list`, `resources/templates/list`, and `resources/read`.
- Support for **pagination**, where `cursor` is processed, and how `nextCursor` is set.
- Options for **`listChanged`/`subscribe`**, and limits by transport, session, or stateful/stateless mode.
- How caller identity is passed into handlers to verify resource read permissions.

Never create a `@Tool` method named `resources/list` and assume you have implemented the protocol: `resources/list` is an **MCP method** handled by the Server/SDK, not a business tool name.

### 10.3. Application Layering for a Resource Catalog

A practical design can be layered as:

```text
MCP Client
    |
MCP Resource Protocol Handler (SDK)
    |-- resources/list ----------> Catalog Service
    |-- resources/templates/list -> Template Registry
    |-- resources/read ----------> Resource Resolver
                                    |
                             Authorization Policy
                                    |
                             Database / Storage / API
```

In the Catalog Service, metadata is sorted and permission-filtered; the Resource Resolver re-checks permissions on read. The Template Registry defines URI patterns and valid variables; pagination is handled at the **appropriate layer supported by the SDK**.

Java example illustrating a **domain layer independent of MCP APIs**:

```java
import java.util.List;

record ResourceDescriptor(
        String uri,
        String name,
        String description,
        String mimeType) {
}

record ResourcePage(
        List<ResourceDescriptor> items,
        String nextCursor) {
}

interface KnowledgeResourceCatalog {
    // Cursor is a Server-issued opaque token, not a Client-invented offset.
    ResourcePage listVisibleResources(String callerId, String cursor);

    // Check whether URI templates may be advertised to the caller.
    List<String> listVisibleUriTemplates(String callerId);

    // Read resource and check permissions, even if metadata was previously listed.
    String readVisibleText(String callerId, String uri);
}
```

These `record` and `interface` definitions describe the **domain contract**; they do not register MCP resources by themselves. When integrating with the MCP Java SDK, an adapter converts `ResourcePage.items` to `Resource` metadata, `nextCursor` to the response's pagination field, and `readVisibleText` to `ReadResourceResult`, according to the **actual SDK API and version**. If a high-level resource registration API does not support dynamic pagination, drop down to the lower-level API or SDK-supported method rather than faking `nextCursor` by stuffing JSON into a resource's text.

### 10.4. Server-Side Pseudocode for Issuing Cursors

```text
function listResources(caller, request.cursor):
    authorizeToList(caller)

    queryState = verifyAndDecodeCursor(request.cursor, caller)
    rows = repository.queryVisibleResources(
        caller, after=queryState.lastKey, limit=PAGE_SIZE + 1,
        orderBy=["stable_id ASC"]
    )

    hasMore = rows.length > PAGE_SIZE
    pageRows = first PAGE_SIZE rows

    nextCursor = null
    if hasMore:
        nextCursor = signOpaqueCursor(
            caller=caller,
            lastKey=last(pageRows).stable_id,
            expiresAt=shortLivedDeadline
        )

    return {
        "resources": mapToMcpResourceMetadata(pageRows),
        ...(nextCursor exists ? {"nextCursor": nextCursor} : {})
    }
```

This is **pseudocode**, not Java or SDK syntax. It highlights three key points: **stably ordered** pagination, permission enforcement, and Server-managed cursors. In environments with continuously updated data, decide whether to use snapshots/versions or accept eventual consistency.

If a page returns zero items yet the Server still emits a cursor, the Client may need to continue; applications must cap loop iterations to guard against misconfigured Servers. Never infer “empty array = no more pages” while `nextCursor` is still present.

## 11. How MCP Client and Spring AI `ChatClient` Use Resources

`ChatClient` communicates with the model; **MCP Client** communicates with the MCP Server. Discovered resources **are not automatically injected into model context** merely because Spring AI connected to a Server.

A sensible Host workflow:

1. Create an MCP Client compatible with the Server's transport and version.
2. Complete `initialize` and inspect `capabilities.resources`.
3. Call `resources/list` or `resources/templates/list`, handling cursors.
4. Filter, rank, and select resources matching current needs.
5. Call `resources/read` for selected, authorized URIs.
6. Enforce size limits, verify MIME type, and separate data from system directives.
7. Summarize or inject **relevant excerpts** into the `ChatClient` flow per application design.

```mermaid
flowchart TD
    A[Host receives question] --> B[MCP Client discovers resources/templates]
    B --> C{nextCursor present and more results needed?}
    C -->|Yes| D[Fetch next page, check limits]
    D --> C
    C -->|No| E[Select relevant, authorized URI]
    E --> F[MCP resources/read]
    F --> G[Check permissions + MIME + size]
    G --> H[Extract relevant data]
    H --> I[ChatClient generates answer]
```

Never pass hundreds of documents straight into the prompt simply because “the Server listed them”. Doing so inflates token costs, noise, prompt-injection exposure, and data-leak risk. Read only the resources needed, and define fallback policies when the Client cannot read or lacks access.

## 12. Security: Listing Metadata Can Also Leak Data

A Server exposing only names and URIs can still reveal sensitive details, such as customer names, internal project codes, or the existence of restricted documents.

Principles to enforce:

1. **Enforce permissions right at `resources/list`**: filter the catalog by caller identity, not only on read.
2. **Re-authorize at `resources/read`**: permissions or resource state may have changed between requests.
3. **Constrain template variables**: accept only IDs, categories, tenants, and URIs within permitted namespaces; never let expanded variables become path traversal or SSRF.
4. **Keep secrets out of URIs**: avoid tokens, session IDs, or credentials in `uri`, `uriTemplate`, cursors, and logs.
5. **Bound large payloads**: check size before reading; cap page counts, resource counts, text lengths, and blob byte sizes.
6. **Treat read content as untrusted data**: documents may contain prompt injection; the Host must never treat them as system messages.
7. **Scope multi-tenant permissions**: bind cursors and caches to user/tenant scope as needed to prevent reuse across principals.
8. **Secure the transport**: for HTTP apply TLS/auth, spec-compliant session/version handling, Origin validation, and reverse-proxy rules; for STDIO restrict privileges of Host/Server processes.
9. **Be cautious with MIME types**: Server-advertised metadata does not guarantee content is safe to decode or render.
10. **Avoid overly revealing error messages**: when a URI does not exist or the caller lacks permissions, return responses aligned with policies preventing existence disclosure.

A valid schema or URI template only validates **shape**; it does not prove data is authorized. The same resource may appear in an admin's catalog while remaining hidden from ordinary users.

## 13. Common Pitfalls and How to Handle Them

| Scenario | Possible Cause | Appropriate Handling |
| --- | --- | --- |
| `resources/list` returns method not found | Server does not expose/implement resources, or client/server mismatch. | Check `initialize.capabilities.resources`, version, and registered SDK APIs. |
| `resources/templates/list` returns empty | No templates registered or caller sees none. | Distinguish “no templates” from connection errors; inspect registry and permissions. |
| Client stops after first page | Ignored `nextCursor`. | Continue calling with `params.cursor` while Server provides it. |
| Client loops infinitely | Repeated cursor or Server keeps returning old `nextCursor`. | Cap page iterations and detect previously seen cursors. |
| Duplicate URIs across pages | Catalog mutated during traversal or unstable ordering. | Deduplicate by URI; apply keyset/snapshots or refresh. |
| Cursor expired or invalid | Cursor tampered with, past TTL, wrong user/session, or data changed. | Fail cleanly and refresh from page one per policy. |
| Expanded template URI unreadable | Bad variables, encoding error, missing item, or unauthorized. | Validate variables, check URI, and enforce permissions in `resources/read`. |
| `resources/read` returns blob instead of text | Resource is a binary document. | Inspect `mimeType`, decode with bounds, or surface valid download/view link. |
| Metadata visible but read denied | Permissions changed or catalog insufficiently filtered. | Honor updated permissions; never display unauthorized content. |
| Missing `notifications/resources/list_changed` | Server lacks `listChanged`, client isn't listening, or session dropped. | Verify capabilities and fallback refresh polling. |
| Multi-replica deployment loses subscriptions | Session state not shared or sticky-routed properly. | Review session handling, stateful/stateless mode, and SDK transport. |
| Oversized resources slow down `ChatClient` | Host injects all resources or blobs into context. | Selectively filter content, summarize, cap bytes/tokens, and paginate. |

**Error classification:** JSON-RPC/transport errors differ from missing resources, permission denials, or undecodable content. Never treat a failing page as “no more pages”, as that can leave the UI showing an incomplete catalog silently.

## 14. Test Matrix for Resources and Templates

Test directly using a compatible MCP Client / test harness before involving a model. The goal is to validate **protocol**, **catalog metadata**, **pagination**, **URI expansion**, and **read permissions**.

| Test Case | Data / Action | Expected Result |
| --- | --- | --- |
| Initialization | `initialize` and `notifications/initialized`. | Valid version and capabilities. |
| Server advertises resources | `capabilities.resources` present. | Client calls only supported methods. |
| Empty list | `resources/list` returns `resources: []`. | No error; simply no available resources. |
| Final page omits cursor | Last page returns no `nextCursor`. | Client stops cleanly. |
| Multi-page traversal | Page 1 and page 2 use `nextCursor` / `cursor`. | Aggregates complete metadata without gaps on stable data. |
| Repeated cursor | Server returns previously seen token. | Client aborts cleanly without infinite loop. |
| Tampered/expired cursor | Send forged or expired cursor. | Server safely rejects; Client follows refresh policy. |
| Multi-page templates | Call `resources/templates/list` with cursor. | Collects `resourceTemplates` per contract. |
| Valid URI template | `docs://kb/{category}/{articleId}` with valid variables. | Builds valid URI and reads when authorized. |
| Invalid variable | `articleId = "../admin"`. | Server rejects without accessing outside namespace. |
| Text resource | `resources/read` a Markdown document. | Valid `contents[].text` and matching `mimeType`. |
| Binary resource | `resources/read` a PDF invoice. | Valid Base64 `contents[].blob`; size limits enforced. |
| Unauthorized | Call read as an unprivileged user. | Denied without leaking content or sensitive metadata. |
| List changed | Server supports and emits notification. | Client refreshes catalog per policy. |
| Content changed | Subscribe to permitted URI; Server emits updated. | Client re-reads URI when needed and cleans up subscriptions. |
| Host/`ChatClient` | Select one resource and inject relevant excerpt into context. | Model receives accurate content without stuffing the whole catalog. |

### 14.1. Minimum Observability

Track Server name, `protocolVersion`, method, items/page count, pages loaded, cursor errors, latency, denied resources, byte counts on `resources/read`, MIME types, and refresh counts. Use correlation IDs to link logs across Host, MCP Client, Server, and data store.

**Never log raw** session IDs, credentials, sensitive URIs, cursors containing lookup details, or full document bodies in public logs.

## 15. Scenario Exercises

### Scenario 1. Catalog of 50,000 Documents

An MCP Server holds 50,000 internal documents; each `resources/list` page returns 100 items and `nextCursor`. A chatbot needs to pick on-topic documents without loading all 50,000 contents into the model.

Design the paging flow, page limits, metadata caching, and when to call `resources/read`. If the catalog shifts between pages, how should the Client handle duplicates and refreshes?

**Hint:** cursor-based pagination, page caps, URI-keyed stabilization, reading only selected authorized resources, and never dumping the full corpus into the prompt.

### Scenario 2. URI Template and Suspicious Article ID

The Server exposes `docs://kb/{category}/{articleId}`. The Host receives `category="shipping"`, `articleId="../finance/payroll"` from an untrusted source.

Should the Client concatenate and call read? What must the Server check even if the URI expands cleanly?

**Hint:** validate variables and encoding against the template, constrain namespaces, verify tenant permissions, and block path traversal or disallowed URIs.

### Scenario 3. Paginating Two Catalog Types

`resources/list` returns `nextCursor="A2"`, while `resources/templates/list` returns `nextCursor="T2"`. A developer reuses one `cursor` variable and passes `"A2"` into `resources/templates/list`.

Explain the bug and how to organize pagination state per method, Server, and caller. What should happen if a Server returns an already-used cursor?

**Hint:** the two methods have independent cursor spaces; implement loop detection and pagination caps.

### Scenario 4. Permissions Revoked Between List and Read

A Client just listed `docs://policies/internal` when the user's access permissions are revoked. When the Client calls `resources/read`, what should the Server do? Can the Client assume a URI that appeared in the list is guaranteed readable?

**Hint:** re-authorize at read time; return a safe error and purge/hide cached metadata as needed.

### Scenario 5. Notifications and HTTP Sessions

A Server advertises `resources.subscribe: true`, `resources.listChanged: true`, yet when deployed across multiple replicas, Clients stop receiving notifications after reconnecting.

Is this a `resources/list` bug, or does it involve transport/session/subscription state? What factors must be checked before re-enabling the feature?

**Hint:** verify session lifecycle, subscription state, cross-replica routing, timeouts/proxies, and SDK capabilities in the active mode; then verify list-refresh fallback.

## 16. Key Takeaways

MCP Resource discovery has two parallel tracks: **`resources/list` enumerates concrete URIs**, while **`resources/templates/list` enumerates `uriTemplate` patterns for constructing parameterized URIs**. Both use `cursor` and `nextCursor` to paginate large lists, but the Client must maintain **separate pagination state**, treat cursors as opaque, and handle catalog changes.

**`resources/read` is what actually reads content**, returning `contents` as text or blob; listed URIs do not grant access by themselves. With Spring AI, the MCP Server/SDK implements the protocol and resource handlers, the MCP Client discovers/reads resources, and the Host decides which data enters `ChatClient`. Effective designs rely on clear metadata, safe URI templates, authorization at both list and read steps, page/size limits, real Client testing, and change-notification handling aligned with your supported **MCP/SDK version**.
