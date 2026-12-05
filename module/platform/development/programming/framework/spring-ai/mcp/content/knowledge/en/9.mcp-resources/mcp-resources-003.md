# Providing Text and Binary Resources

> **Chapter:** Providing and Managing MCP Resources  
> **Module:** `SPRING_AI_MCP`  
> **Context:** Spring AI integrates the Model Context Protocol (MCP) so AI applications can access **tools**, **resources**, and **prompts** through a unified contract. This lesson focuses on how an **MCP Server** exposes and returns **text resources** or **binary resources**, how Spring beans/services supply content, how an MCP Client reads resources, and how a `ChatClient` application decides what data to place into model context.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish an MCP **resource** from an MCP **tool**, a **prompt**, and `org.springframework.core.io.Resource`.
2. Read the `resources/list` and `resources/read` contracts; identify the roles of **URI**, `name`, `description`, and `mimeType`.
3. Properly represent text resources via `text` and binary resources via Base64-encoded `blob`; avoid confusing HTTP bodies with resource contents.
4. Design URIs, static resource catalogs, and parameterized resource templates without introducing arbitrary file-access vulnerabilities.
5. Separate MCP resource registration from the Spring service reading data, applying permission checks and size limits.
6. Use an MCP Client to discover/read resources, then feed relevant content into the `ChatClient` flow when needed.
7. Test UTF-8 encoding, MIME types, binary payloads, missing resources, access permissions, timeouts, and content updates.

## 1. Scenario: The Assistant Needs Documents and Images, Not Always Tools

A customer support system has two content sources:

- **A return policy in Vietnamese**, stored as Markdown.
- **A shipping status icon** in PNG format or an attached PDF file.

The user asks: “According to the latest policy, how many days do I have to return an item?” The application needs to read the **policy content**. When the UI needs to illustrate statuses, the application can read the corresponding **binary asset**. Not every operation is a business action requiring a `@Tool` call.

MCP lets the server expose resources with a **URI**, description, and media type. The MCP Client discovers and requests specific resources to read. The server still controls whether the caller is allowed to access them.

```mermaid
flowchart LR
    U["User"] --> H["Spring AI Application<br/>ChatClient / host"]
    H --> C["MCP Client"]
    C -->|"resources/list"| S["MCP Server"]
    S -->|"Catalog URI + MIME"| C
    C -->|"resources/read(uri)"| S
    S --> V["Spring service<br/>check permissions + read content"]
    V --> P["Markdown / PDF / Image / Storage"]
    P --> V
    V -->|"text or bytes"| S
    S -->|"contents: text / blob"| C
    C --> H
    H -->|"Select relevant information"| M["Model / UI"]
```

**Core point:** an MCP resource is a **content-delivery** contract. Registering a resource does not mean its content is immediately sent to the model or treated as a tool. The host application proactively decides **when to read, what to read, and how to use it**.

## 2. How Does an MCP Resource Differ from a Tool, Prompt, and Spring Resource?

| Concept | What Does It Provide? | Typical Protocol / Usage | Example |
|---|---|---|---|
| **MCP Resource** | Content addressable by URI | `resources/list`, `resources/read` | `kb://policies/returns/vi` |
| **MCP Tool** | An operation with an input schema and potential business impact | `tools/list`, `tools/call` | `get_order_status(orderId)` |
| **MCP Prompt** | Named, parameterized prompt/instruction template | `prompts/list`, `prompts/get` | `explain_return_policy` |
| **Spring `Resource`** | Java abstraction for reading content from files, classpath, URLs, etc. | `getInputStream()` inside the JVM | `ClassPathResource("policies/returns.md")` |
| **REST endpoint** | Custom HTTP API | `GET /policies/returns` | Web/mobile consuming JSON or files |

A Spring `Resource` can serve as an **internal data source** for an MCP Server to construct `TextResourceContents` or `BlobResourceContents`. However, the two types of resources are not the same: a Spring `Resource` is not automatically exposed over MCP simply because a bean exists.

An MCP tool can return text or images in a tool call result, but **resources retain distinct semantics**: resources are identified by URI and read via resource methods. Do not create a `read_any_file(path)` tool merely to mimic resources; it widens the attack surface if arbitrary paths can be read.

## 3. Resource Contract: Discovery First, Read Second

In MCP revisions supporting Resources, there are two fundamental operations:

1. **`resources/list`**: the client requests the catalog of resources exposed by the server / permitted for discovery.
2. **`resources/read`**: the client specifies a **`uri`** to request the content of a resource.

A typical catalog contains `Resource` entries with metadata:

| Metadata Field | Role | Implementation Notes |
|---|---|---|
| `uri` | Resource identifier | Stable, exact; not always an HTTP URL |
| `name` | Short human-friendly name | Helps the UI/host pick resources |
| `description` | Resource description | Distinguishes scope, language, and accessibility |
| `mimeType` | Expected media type | E.g., `text/markdown`, `application/pdf`, `image/png` |
| `size`, `title`, annotations if supported by revision | Additional metadata | Not mandatory properties across every revision/SDK |

**`uri` is a contract identifier**, not an instruction for the client to send an HTTP GET directly to that URI. A URI such as `kb://policies/returns/vi` is understood and resolved by the MCP Server; actual requests still flow over the MCP transport (`stdio` or HTTP). A server may map the URI to classpath assets, a database, object storage, or a REST backend.

### 3.1. Example `resources/list`

JSON-RPC request message (illustrative legacy style, excluding transport headers and handshake):

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/list",
  "params": {}
}
```

Mock response:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "kb://policies/returns/vi",
        "name": "Vietnamese Return Policy",
        "description": "Published return policy for customers.",
        "mimeType": "text/markdown"
      },
      {
        "uri": "asset://catalog/icons/shipping-status",
        "name": "Shipping status icon",
        "description": "Small binary asset for UI display.",
        "mimeType": "application/octet-stream"
      }
    ]
  }
}
```

Some SDKs/revisions support pagination, metadata, or dynamic lists. If `nextCursor` is present, the client must fetch the next page per the revision's rules. The returned list may **already be filtered by caller permissions**; do not assume every user receives the same catalog.

### 3.2. Example `resources/read`

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "kb://policies/returns/vi"
  }
}
```

The server returns `result.contents` as a **list of resource contents**. A resource read can return one or more content items according to the contract. Clients should not assume there is always a single element or always a `text` string.

## 4. Text Resources: The `text` Field and Encoding

A `TextResourceContents` represents textual content. The server typically provides:

- `uri`: the requested URI or the content's URI.
- `mimeType` when appropriate: `text/plain`, `text/markdown`, `application/json`, etc., depending on representation.
- `text`: a **Unicode text string**, encoded as a JSON string inside the MCP message.

Response for the return policy:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "kb://policies/returns/vi",
        "mimeType": "text/markdown",
        "text": "# Return Policy\nCustomers may request a return within 14 days under applicable terms."
      }
    ]
  }
}
```

When handling this in Java:

- Read the source using an **explicit charset** (typically UTF-8), without relying on the OS default charset.
- Return the content as a properly encoded `String`; the SDK JSON serializer handles escaping newlines, quotes, and Unicode characters.
- Do not return a string that has already been manually JSON-escaped a second time, or the model will see `\\n` instead of newlines.
- Use a MIME type that reflects the true format. `text/markdown` is useful if the string contains Markdown; do not label HTML as `text/plain` just to sidestep safe handling.
- Bound text size, because a long resource can exceed the model's context budget even when the MCP request succeeds.

### 4.1. JSON Can Be Text Resource Content

A resource representing configuration or catalog data can use `mimeType: application/json` with a `text` field containing a JSON string. This is **JSON nested inside JSON-RPC**, not to be confused with the response envelope:

```json
{
  "uri": "kb://catalog/shipping-options",
  "mimeType": "application/json",
  "text": "{\"methods\":[\"STANDARD\",\"EXPRESS\"]}"
}
```

In the example above, the actual content read is `{"methods":["STANDARD","EXPRESS"]}`. Only use `blob` when you need to transfer **bytes** unsuitable for string representation or preserve binary payloads.

### 4.2. Metadata Is Not Content

The `description` in `resources/list` introduces the resource; it does not replace the resource body in `resources/read`. The model will not know the entire policy from a single descriptive sentence; the host must decide to read the resource and extract relevant excerpts before generating an answer.

## 5. Binary Resources: The `blob` Field Is Base64

Binary resources are used for images, PDFs, data files, or media assets where the server must preserve an exact **byte sequence**. In MCP `BlobResourceContents`, the data is placed in **`blob` as a Base64 string**, not a number array, temporary URL, or raw bytes of an HTTP response.

Example of binary content consisting of six bytes `00 01 02 03 FE FF`:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "contents": [
      {
        "uri": "asset://catalog/icons/shipping-status",
        "mimeType": "application/octet-stream",
        "blob": "AAECA/7/"
      }
    ]
  }
}
```

The string `AAECA/7/` is only **a six-byte illustrative payload**, not a complete PNG image file. If returning a real PNG image, use `mimeType: image/png` and Base64 of the **entire image bytes**, rather than changing the MIME type while keeping arbitrary sample bytes.

Server-side pipeline:

```text
Data store / classpath / backend
          ↓
       byte[] raw
          ↓
Base64.getEncoder().encodeToString(raw)
          ↓
MCP BlobResourceContents(uri, mimeType, blob)
          ↓
JSON-RPC result.contents
```

The client performs the reverse when it needs `byte[]`:

```java
byte[] rawBytes = Base64.getDecoder().decode(blobBase64);
```

**Do not** convert `byte[]` via `new String(bytes, UTF_8)` for images or PDFs; doing so corrupts bytes. Also never take Base64 data from MCP and assume it is safe to render or download: the client must still verify media type, size, trusted source, and display policy.

### 5.1. `blob` Is Not an HTTP File Download

Even when the MCP transport is HTTP, `resources/read` still returns a **JSON-RPC envelope** with a content item containing Base64. You cannot treat the response as `Content-Type: image/png` with a body made directly of image bytes like a REST endpoint `GET /files/x.png`.

If the UI needs to download large files, consider designing a separate authorized download endpoint, short-lived URL, or secure object store instead of pushing tens of megabytes of Base64 through tool/model context. Only adopt that architecture when permitted by the host and access policy, without turning resource URIs into automatically public URLs.

### 5.2. Base64 Overhead

Base64 typically increases payload size by about **4/3** compared to the original bytes, before accounting for the JSON envelope and buffering. For example, a ~6 MiB binary file produces roughly an 8 MiB Base64 string before response overhead.

Consequences:

- Enforce resource size limits prior to encoding.
- Avoid creating multiple copies of `byte[]` and Base64 strings in memory whenever possible.
- Apply timeouts, response limits, and connection limits.
- Never stuff a large Base64 image/PDF directly into a text prompt simply because the client was able to read it.
- For genuinely large content, you may need chunking, metadata-only discovery, or a dedicated retrieval mechanism designed by the system.

## 6. Choosing `text` vs. `blob` by Content Type

| Data Source | Suggested MIME | Appropriate Content Form | Why |
|---|---|---|---|
| Markdown return policy | `text/markdown` | `text` | Easy to read, segment, and cite |
| TXT operations guide | `text/plain` | `text` | Unicode text |
| JSON configuration list | `application/json` | `text` | JSON is structured text |
| Sharable HTML | `text/html` | `text` | Preserves markup, but requires sanitization/safety |
| PNG image | `image/png` | `blob` | Preserves image bytes |
| PDF document | `application/pdf` | `blob` | Preserves file structure |
| ZIP or data archive | `application/zip` or exact media type | `blob` | Non-Unicode binary content |
| UTF-8 CSV | `text/csv` | `text` | Processable as string; requires proper CSV escaping |
| Bytes of unknown format | `application/octet-stream` | `blob` | Avoids asserting an inaccurate media type |

**PDF note:** A PDF document may contain text, yet the PDF file itself is **binary**. If you want the model to answer from its content, the application can run a controlled text-extraction pipeline, publish a **separate text resource**, or pass extracted text into the prompt. Never pass raw PDF bytes into a prompt as a Unicode string.

You can publish both in parallel:

- `asset://documents/returns-handbook` → `application/pdf`, `blob`, for downloading or display.
- `kb://documents/returns-handbook/text` → `text/plain`, `text`, for the host to read and summarize.

However, the two distinct URIs should clearly document which is the original source, which is derived, creation time, and permission scope.

## 7. Resource URIs: Stable Identifiers, Not Arbitrary Paths

A resource URI should carry business meaning, remain stable, and uniquely identify data:

```text
kb://policies/returns/vi
kb://policies/shipping/vi
asset://catalog/icons/shipping-status
asset://documents/returns-handbook
```

For `kb://policies/returns/vi`:

- `kb` is an application-defined scheme, not an HTTP URL.
- `policies` is the authority/content group in this example.
- `/returns/vi` is the path identifying the document and language.
- The server maps the URI to the appropriate service/data store.

**Never take a URI and concatenate it directly onto a filesystem path**:

```java
// Avoid: can lead to path traversal or arbitrary file reads.
Path file = Path.of(baseDir, uriFromClient);
return Files.readAllBytes(file);
```

For files, use an allowlisted set of URIs, map IDs to internal object metadata, canonicalize and verify the resolved path stays inside the allowed root, and check permissions. Better yet, avoid exposing OS file paths in the external contract at all.

### 7.1. Static Resources and Dynamic Resources

- **Static resources**: general policies, public documentation, managed icons; the URI list rarely changes.
- **Dynamic resources**: per-tenant/timestamped reports, user-specific records; identity and policy must be evaluated at read time.

Never expose `asset://private/users/12345/report` in `resources/list` to all clients if listing the URI itself leaks private information. A resource may exist logically yet be **non-discoverable** to the current caller.

### 7.2. Resource Templates

When resources are parameterized by identifier, MCP provides **resource templates** (when supported by the revision/server/client), discoverable via `resources/templates/list`. Example URI templates:

```text
kb://policies/{category}/{language}
asset://catalog/{assetId}
```

A template describes how to construct a URI, but **does not permit** clients to access arbitrary values. The server must still validate parameter sets, tenant, existence, permissions, and size before reading. If `assetId` contains `../` or an external URL, reject it; do not use URI templates as an unrestricted URL fetcher.

Do not conflate `resources/list` (listing concrete resources) with `resources/templates/list` (listing URI patterns). A client that only supports concrete resources might not be able to use dynamic templates exposed by the server.

## 8. Designing the Catalog: Concise Descriptions, Accurate MIME Types, Proper Permissions

The catalog is where the host learns **what is available to read**, so you should:

1. Give `name` a clear label reflecting language and format.
2. Keep `description` concise: what the content is, when to use it, and source/version if relevant.
3. Declare `mimeType` matching the returned data; never label an image as `application/json`.
4. Avoid exposing duplicate URIs with unclear semantics.
5. Do not list documents the caller lacks permission to access, even if `resources/read` later enforces checks.
6. If the list is very large, use pagination, templates, or dedicated search tools instead of enumerating every object in the store.

Example content-management catalog:

| URI | Name | MIME | Access |
|---|---|---|---|
| `kb://policies/returns/vi` | Return Policy | `text/markdown` | Internal public / sharable |
| `kb://policies/shipping/vi` | Shipping Policy | `text/markdown` | Same scope as policy |
| `asset://catalog/icons/shipping-status` | Delivery Status Icon | `image/png` | Sharable per content policy |
| `asset://documents/returns-handbook` | PDF Handbook | `application/pdf` | Authorized staff |

An MCP Server can include `size` metadata if supported by the SDK/revision, or maintain separate metadata records. However, `size` only assists the host in deciding whether to read; **you must still enforce actual size limits during the read**, because the underlying data may have changed since discovery.

## 9. Configuring Spring AI MCP Server for Resources

This lesson uses **MCP Server over Spring Boot WebMVC** as an example to illustrate the transport channel. Spring AI / MCP Java SDK also offer stdio, WebFlux, and other protocol revisions. APIs and properties can vary by BOM, so lock your version before writing integrations.

### 9.1. Dependencies

Maven snippet:

```xml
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
        <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
    </dependency>
</dependencies>
```

You must declare a real `spring-ai.version` value and configure compatible Spring Boot/Java versions. The XML snippet above is not a complete `pom.xml`. If you need to read from a database, S3, or REST APIs, add those system dependencies in your service/gateway layer.

### 9.2. YAML Configuration

Example Streamable HTTP configuration for a Spring AI release supporting legacy `STREAMABLE` mode:

```yaml
spring:
  application:
    name: content-mcp-server
  ai:
    mcp:
      server:
        name: content-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: 8081
```

**Distinction:** `server.version` is the MCP Server application's version, not the protocol revision. `protocol: STREAMABLE`, `STATELESS`, `SSE`, and `MODERN` (if supported by the release) have different semantics; **do not** use a legacy handshake for a modern connection.

Depending on the release, endpoint property names and resource auto-registration mechanisms may differ. After the application starts, use a compatible MCP Client to verify `resources/list` and `resources/read`; getting HTTP 200 from a health endpoint alone does not prove resources are exposed.

### 9.3. Separating Spring Beans

```text
MCP Server starter / transport
        ↓
Resource specifications / registrations
        ↓
CatalogResourceService (@Service)
        ↓
Repository / classpath / object storage / REST gateway
```

The Spring service manages **content-retrieval business logic**, permissions, and formatting. The MCP Java SDK resource specification acts as an adapter from `resources/read` to the service. Do not place arbitrary file-reading logic, token extraction, or unchecked tenant queries inside the transport handler.

## 10. Spring Bean Serving Text and Bytes: Minimal Safe Example

The example uses **two allowlisted URIs** without concatenating client URIs onto the filesystem, keeping the data flow easy to follow. A real service can fetch content from a database or object storage after checking ACLs.

First, an intermediate data type:

```java
// ResourcePayload.java
package com.example.contentmcp;

public record ResourcePayload(
        String uri,
        String mimeType,
        String text,
        byte[] bytes
) {
    public boolean isBinary() {
        return bytes != null;
    }
}
```

Convention in this example: exactly **one of `text` or `bytes`** holds data. In production, use sealed types/constructors or validation to enforce this invariant; a plain record allows both fields to be null if unchecked.

Illustrative Spring service:

```java
// CatalogResourceService.java
package com.example.contentmcp;

import org.springframework.stereotype.Service;

@Service
public class CatalogResourceService {

    public ResourcePayload read(String uri, String authenticatedActorId) {
        requireAuthorizedActor(authenticatedActorId);

        if ("kb://policies/returns/vi".equals(uri)) {
            return new ResourcePayload(
                    uri,
                    "text/markdown",
                    "# Returns\nCustomers may submit a request within 14 days.",
                    null
            );
        }

        if ("asset://catalog/icons/shipping-status".equals(uri)) {
            byte[] demoBytes = new byte[] {
                    0x00, 0x01, 0x02, 0x03,
                    (byte) 0xFE, (byte) 0xFF
            };
            return new ResourcePayload(
                    uri,
                    "application/octet-stream",
                    null,
                    demoBytes
            );
        }

        throw new ResourceNotFoundException("No matching resource");
    }

    private void requireAuthorizedActor(String actorId) {
        if (actorId == null || actorId.isBlank()) {
            throw new ResourceAccessDeniedException("Unauthenticated");
        }
        // Sample code only checks identity presence.
        // Production: verify URI read permission and tenant at the service/backend.
    }
}
```

`ResourceNotFoundException` and `ResourceAccessDeniedException` in this example are custom domain exceptions defined by the project. The code above is **not production-ready**, as it omits authentication infrastructure, per-URI ACL checks, exception mapping, and a real data store.

**Takeaways from this structure:**

- The resource service is a **Spring bean**, easy to inject and unit test.
- Every read begins from a URI inside an allowed set.
- Binary data travels as `byte[]`, never coerced into a `String`.
- The MIME type accompanies the matching content type.
- The actor ID must come from the **authenticated MCP request context**; never accept a model-supplied `userId` inside the URI for authorization.

### 10.1. Reading Classpath Files and Object Storage

If data resides under `src/main/resources`, you can use `ClassPathResource` or Spring's `ResourceLoader` inside the service:

```java
// Example reading a UTF-8 document after mapping the URI to a fixed path.
var resource = new ClassPathResource("policies/returns-vi.md");

try (InputStream input = resource.getInputStream()) {
    String markdown = new String(input.readAllBytes(), StandardCharsets.UTF_8);
    // Check size limits before/during reading in production.
    return markdown;
}
```

In a real application, do not call unbounded `input.readAllBytes()` on large or untrusted files. Cap input size before and while reading, close streams properly, verify size/MIME, and prevent arbitrary path selection from URIs.

With object storage, the service should resolve ID → object metadata → verify permissions → read content, rather than accepting an arbitrary URL from the client (SSRF and data-leak risk).

## 11. Registering an MCP Resource: Metadata and Read Handler

This part differs from tool registration.

Registering `@Tool`/`ToolCallbackProvider` creates **MCP tools**; it does not automatically generate `resources/list` and `resources/read`. To expose resources, the MCP Java SDK / starter requires **resource specifications** or the resource registration API supported by your release.

Every registration requires at minimum:

1. A resource descriptor (`uri`, `name`, `description`, `mimeType`).
2. A **read handler** receiving the URI inside `ReadResourceRequest`.
3. Converting Java data into `TextResourceContents` or `BlobResourceContents`.
4. Returning a `ReadResourceResult` containing the list of contents.
5. Registering the specification with the MCP Server in the manner supported by your Spring AI starter/SDK version.

### 11.1. Sketching the Conversion Flow with MCP Java SDK

The MCP Java SDK API includes types such as `McpSchema.Resource`, `McpSchema.ReadResourceRequest`, `McpSchema.TextResourceContents`, `McpSchema.BlobResourceContents`, and `McpSchema.ReadResourceResult` in releases supporting resources. Constructor signatures, callback interfaces, and bean registration vary by version.

**Java pseudocode — illustrates flow, not a copy-pasteable compilable snippet:**

```java
// 1) MCP Server receives ReadResourceRequest from client.
String requestedUri = request.uri();

// 2) Identity must come from the transport's authenticated context.
// DO NOT accept a self-declared actorId via URI or prompt.
String actorId = actorResolver.currentAuthenticatedActor(exchange);

// 3) Spring @Service resolves the URI and enforces permissions.
ResourcePayload data = catalogResourceService.read(requestedUri, actorId);

// 4) Convert payload to MCP resource contents.
McpSchema.ResourceContents content;
if (data.isBinary()) {
    String base64 = Base64.getEncoder().encodeToString(data.bytes());
    content = /* BlobResourceContents(uri, mimeType, base64) */;
} else {
    content = /* TextResourceContents(uri, mimeType, text) */;
}

// 5) Return ReadResourceResult(contents = [content]) via MCP SDK.
return /* ReadResourceResult(List.of(content)) */;
```

This snippet intentionally uses `/* ... */` to **avoid asserting exact constructors** across SDK versions. When implementing, consult the quickstart/reference for your **locked SDK version** to build `SyncResourceSpecification` or `AsyncResourceSpecification` (if provided by the SDK) and register it with the MCP Server.

Note: validate that **`request.uri()`** matches an allowed URI rather than blindly trusting a URI just because it appeared in a catalog. Re-check MIME type, byte limits, and permissions at read time, since metadata from `resources/list` may be stale.

### 11.2. How Do Sync and Async Differ?

- **Sync resource handler:** typically returns `ReadResourceResult` once the service finishes reading; if the backend blocks, configure timeouts and worker thread limits.
- **Async resource handler:** can return `Mono<ReadResourceResult>` / `Publisher` depending on the API, suited for async I/O. A `Mono` wrapping `Files.readAllBytes()` on an event loop is **still blocking**.
- Whether sync or async, the **wire-level MCP resource** shares the same URI, MIME, and content contract for a given revision.

Do not rebuild an entire MCP Server just to change a service's blocking style. Profile slow sources and pick the right execution model, transport, and connection pools.

## 12. MCP Client Reading Resources and Passing to `ChatClient` When Needed

An MCP Client SDK typically exposes APIs to list and read resources, conceptually like `listResources` and `readResource`. The example below only illustrates the operation:

```java
// Pseudocode illustrating the MCP Client idea. Builder/method names depend on the SDK.
var listed = mcpClient.listResources(); 
var response = mcpClient.readResource(
        new McpSchema.ReadResourceRequest("kb://policies/returns/vi")
);

for (var contents : response.contents()) {
    if (contents instanceof McpSchema.TextResourceContents text) {
        useText(text.text());
    } else if (contents instanceof McpSchema.BlobResourceContents blob) {
        byte[] bytes = Base64.getDecoder().decode(blob.blob());
        useBinary(bytes, blob.mimeType());
    }
}
```

With **legacy** clients, handshakes such as `initialize`/`notifications/initialized` must complete per transport; with **modern** clients (if supported by Spring AI/SDK), lifecycle and version metadata differ. Do not mix legacy handshake code into modern flows.

### 12.1. Resources Do Not Automatically Become Tool Callbacks

Spring AI has mechanisms to wire MCP tools into `ChatClient` via tool callback providers. **Resources differ from tools**:

- The MCP Client can call `resources/list` and `resources/read`.
- The host must decide which resource to read based on the request or permitted selection.
- The application can excerpt or summarize text and insert it into `ChatClient` as reference data.
- Never automatically dump the entire resource catalog or Base64 images/PDFs into model context.

A flow using a resource to answer a question:

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring AI host
    participant C as MCP Client
    participant S as MCP Server
    participant M as Model
    U->>A: How does the return policy apply?
    A->>C: readResource(kb://policies/returns/vi)
    C->>S: resources/read(uri)
    S-->>C: TextResourceContents
    C-->>A: Markdown content
    A->>A: Check permissions + length limit
    A->>M: Prompt + policy data
    M-->>A: Grounded answer
    A-->>U: Explanation and reference source
```

Conceptual prompt creation: `ChatClient.prompt().user(...)` with **read and sanitized policy content**. How data is attached to messages/context must match your actual `ChatClient` API; do not confuse a read `Resource` with a `ToolCallback` or a registered prompt template.

### 12.2. Binary Resources and Multimodal Models

If a resource is `image/png` or `application/pdf`:

- The UI can decode Base64 and display/download it after passing safety checks.
- A model can only use images/PDFs if the model/adapter API **actually supports that media type** and the host explicitly converts the data into the right input format.
- For PDFs, you can perform parsing/OCR/text extraction via a trusted pipeline, then feed **extracted content** into the prompt with provenance.
- Never assume every model understands images just because a resource has `image/png`, and never push raw Base64 strings as plain text prompts.

## 13. Security: URIs, Catalogs, and Content All Need Controls

Resource security must be enforced **three times across different boundaries**:

1. **Discovery:** `resources/list` must not reveal names/URIs of private resources outside the caller's permissions.
2. **Reading:** `resources/read` authenticates the caller and verifies permission to read the requested URI/resource.
3. **Consumption:** the host validates content before rendering, downloading, or feeding it into the model.

### 13.1. Specific Risks

| Risk | How It Arises | Mitigation |
|---|---|---|
| **Path traversal** | URI concatenated onto a file path | Map URI → allowlisted ID, validate canonicalized path |
| **SSRF** | Server fetches a URL supplied by MCP Client | Disallow arbitrary URL fetching; allowlist domains/destinations |
| **Data leak via URI** | `resources/list` exposes private customer/document names | Filter catalog by identity/tenant |
| **IDOR/BOLA** | Caller knows another user's resource URI | Enforce per-resource authorization on `resources/read` |
| **Secret leak** | Returning raw configs/tokens or logging requests | Redact, restrict fields, never log blobs or credentials |
| **Prompt injection** | Document content contains spoofed instructions | Treat resources as untrusted data; disallow policy overrides |
| **Malicious files** | PDF/ZIP/image from untrusted sources | Verify MIME, scan/quarantine, enforce size limits |
| **Zip bomb / malformed format** | Client auto-extracts or decodes | Limit byte counts and decompression depth; defensive parsers |
| **Cross-tenant cache** | Cache key omits tenant/user | Include permission scope in cache keys to prevent cross-leakage |
| **Read overload** | Client requests many huge URIs or spams requests | Rate limiting, concurrency caps, timeouts, byte quotas |

In a Spring HTTP MCP Server, authentication/TLS/Origin/CORS belong to the transport layer and endpoint protection; **content authorization** must still be enforced by the service/backend. With stdio, never assume the local process is authorized to read all files or act for all users.

### 13.2. Do Not Trust Self-Reported `mimeType` from Clients or Untrusted Sources

The server should verify media types from managed sources or inspect magic bytes / format signatures appropriately. For example, a byte stream that is not a PNG should not be labeled `image/png` merely because the URI ends in `.png`. On the client side, never render arbitrary HTML in the DOM without proper sanitization/sandboxing policies.

### 13.3. Per-Request Authentication, Never Stateful Singletons

An MCP Server Spring bean can serve multiple clients/users concurrently. Never store bearer tokens or `currentUserId` in a mutable field of a singleton resource service. Use the authenticated identity bound to each request/call and verify context propagation whenever the SDK dispatches work across threads.

## 14. Size, Caching, and Resource Updates

A resource may be accessed repeatedly. Caching reduces I/O but must respect data provenance, permissions, and freshness.

**Categorization:**

- **Fixed-version public policies:** safe to cache by URI/version with a managed TTL.
- **Per-user/tenant dynamic resources:** cache keys must include permission scope or avoid shared caching.
- **Large images/PDFs:** prefer compact metadata and byte limits; consider a dedicated download channel if permitted by architecture.
- **Time-bound data:** include `updatedAt`/version metadata; never advertise “latest” if serving an old snapshot.

### 14.1. Change Notifications and Subscriptions

Some MCP revisions and SDKs support ways for clients to **subscribe to or receive notifications** when resources change; method names and semantics may differ between legacy and modern revisions. Check:

- Does the server advertise the corresponding capability?
- Does the client implement the notification handler and cache invalidation?
- A resource list change differs from a **single URI's content changing**.
- If the client does not support subscriptions, bounded re-reading/polling per host policy may still be required.

**Do not equate HTTP cache headers with MCP change notifications.** MCP responses travel over JSON-RPC; HTTP intermediary caching does not automatically invalidate `resources/read` entries by URI.

### 14.2. Enforce Payload Limits Even When Clients Do Not Ask for Size

`resources/list` may report `size` if supported by the server/SDK, yet metadata is not guaranteed to remain accurate by read time. The server should enforce actual read ceilings and return a diagnosable error when a file exceeds the threshold, rather than attempting to Base64-encode an oversized resource and causing out-of-memory failures.

## 15. Classifying Resource Errors

| Symptom | Possible Cause | Required Behavior |
|---|---|---|
| `resources/list` returns empty | Resource not registered, catalog filtered by permissions, wrong server | Check Spring beans, SDK registration, and identity |
| `resources/read` reports URI not found | Wrong URI, deleted resource, or missing from catalog | Report not found; do not fall back to guessing other paths |
| `resources/read` denied | Missing token/tenant permission or ACL | Reject safely without leaking content |
| MIME says `image/png` but blob is invalid | Storage/serializer bug or media mismatch | Do not render blindly; check MIME and bytes |
| Vietnamese diacritics garbled | Source read with wrong charset | Use UTF-8 consistently from source to `text` |
| Base64 decode fails | Corrupted/truncated `blob` field | Report data error; do not interpret as text |
| Document too large | Bytes exceed limit, timeout | Cap/extract/propose an alternative retrieval channel |
| Client reads JSON response as raw file | Confused MCP JSON-RPC with REST download | Use SDK to parse `ReadResourceResult.contents` |
| Client connects but sees no resources | Capability/registration/revision mismatch | Inspect `resources/list` and server metadata |
| `ChatClient` ignores policy | Host has not selected/read/injected resource | Check orchestration logic, not just MCP connectivity |
| Document changed but chatbot returns old version | Cache not invalidated or host uses snapshot | Use version/updatedAt and a proper refresh mechanism |
| PDF inserted as garbled text | Raw Base64 placed into prompt text | Route through proper media/extraction pipeline |

Remember to distinguish three error categories: **HTTP transport/auth**, **MCP protocol/JSON-RPC**, and **resource/business**. A request can succeed at the HTTP layer while `resources/read` returns an error at the MCP layer; never conclude “valid resource” from HTTP 200 alone.

## 16. Testing Text and Binary Resources

### 16.1. Unit Testing the Spring Service

Test the service with both allowed URIs:

- The text URI returns `mimeType=text/markdown` and `text` with intact Vietnamese diacritics.
- The binary URI returns exact `byte[]` with no `text`.
- Unknown URIs are rejected without accessing arbitrary filesystem paths.
- Empty/unauthorized identities are rejected before reading content.
- When backed by a real store, test byte limits, timeouts, and cross-tenant isolation.

Example JUnit test checking a Base64 round-trip:

```java
@Test
void preservesBinaryBytesThroughBase64() {
    byte[] original = {
        0x00, 0x01, 0x02, 0x03, (byte) 0xFE, (byte) 0xFF
    };

    String blob = Base64.getEncoder().encodeToString(original);
    byte[] restored = Base64.getDecoder().decode(blob);

    assertEquals("AAECA/7/", blob);
    assertArrayEquals(original, restored);
}
```

This snippet verifies Base64 in Java, **not** that the MCP Server properly serializes `BlobResourceContents`. You need MCP integration tests to confirm the contract.

### 16.2. Testing via MCP Client SDK / Inspector

An integration test should perform:

1. Start the MCP Server with your locked transport and revision.
2. Connect the MCP Client following proper lifecycle and confirm resources capability.
3. Call `resources/list` and verify both text and binary URIs, names, and MIME types.
4. Call `resources/read` on `kb://policies/returns/vi`; verify `TextResourceContents` and intact Unicode.
5. Call `resources/read` on `asset://catalog/icons/shipping-status`; verify `BlobResourceContents` and Base64 decoding back to original bytes.
6. Send non-existent URIs and forged/path-traversal URIs; server rejects without touching out-of-scope data.
7. Test an unauthorized caller; confirm catalog and read enforce the same policy.
8. Test oversized payloads, network failures, timeouts, and corrupted Base64/charset (in test fixtures).
9. If using templates, verify `resources/templates/list`, valid templated URIs, and invalid parameters.
10. If using notifications/subscriptions, test version updates and cache refreshes.

### 16.3. End-to-End with `ChatClient`

Create two queries:

- “How long is the return window?” → the host reads the **text** resource, excerpts it, and supplies it to the model; the answer must rely on the read data, cite the source, and avoid fabricating terms.
- “Show the shipping status icon” → the host reads the **binary** resource if needed; the UI renders it per actual MIME type and permissions without dumping a large Base64 string into prompt text.

Add negative cases: missing resource or unauthorized user. The application must **not fabricate** the existence of internal policies/images and must not leak metadata of restricted documents.

### 16.4. Test Matrix

| Test | Text | Binary |
|---|---|---|
| `resources/list` metadata | `text/markdown` | `application/octet-stream` or true media type |
| `resources/read` content kind | `text` | `blob` |
| Integrity | Content, newlines, UTF-8 Vietnamese | Base64 decode, byte-for-byte |
| Invalid input | URI outside allowlist | Invalid URI, size/MIME mismatch |
| Authorization | Cannot read restricted policy | Cannot download unauthorized file |
| Performance | Context length, chunking | Memory, Base64 overhead |
| Host handling | Inject selected text into prompt | Media pipeline/render; never treat as text |
| Failure | Timeout, missing source | Corrupted/truncated blob, invalid MIME |

## 17. Capstone Exercise: Two Resources in One MCP Server

**Goal:** build `content-mcp-server` exposing one Markdown resource and one small binary resource, then read both from an MCP Client.

**Sample data:**

- `kb://policies/returns/vi`: return policy as `text/markdown`.
- `asset://catalog/icons/shipping-status`: six sample bytes under `application/octet-stream`.

**Steps:**

1. Create a Spring Boot project with the MCP Server starter matching your chosen transport (e.g., WebMVC) and locked Spring AI BOM.
2. Define `CatalogResourceService` as a Spring bean reading the two fixed URIs, returning `text` or `byte[]` data and checking identity/permissions.
3. Create resource descriptors with accurate `uri`, `name`, `description`, and `mimeType`.
4. Register resource specifications/read handlers using the API of your MCP Java SDK / Spring AI release; the handler delegates to the service and Base64-encodes `byte[]` when returning a blob.
5. Connect using an MCP Client SDK / Inspector with the matching transport and protocol revision.
6. Verify `resources/list` exposes both URIs.
7. Read the Markdown policy; verify intact Vietnamese diacritics.
8. Read the binary asset; Base64-decode and verify the original bytes.
9. Send fake URIs, out-of-scope URIs, and unauthorized tokens/identities; verify the server does not read data.
10. Add an action in the host application to read the policy and inject the relevant text excerpt into `ChatClient`; do not do the same with the asset's Base64.
11. Configure a payload size limit and test an oversized resource in a fixture.
12. Record MIME, URI, error status, and read duration in logs/traces **without storing private content or credentials**.

### Acceptance Criteria

| Item | Passing Condition |
|---|---|
| Resource discovery | `resources/list` contains accurate metadata for both URIs |
| Reading text | `resources/read` returns `TextResourceContents` preserving UTF-8 |
| Reading binary | `resources/read` returns `BlobResourceContents` whose Base64 decodes intact |
| Authorization | Invalid URIs and unauthorized callers are rejected |
| Limits | Oversized data is blocked before exhausting memory |
| Host integration | `ChatClient` uses host-read/selected text; resources are not treated as tools |
| Observability | Transport, protocol, service, and data errors are clearly distinguishable |

## 18. Misconceptions to Avoid

**“An MCP Resource is `org.springframework.core.io.Resource`.”** No. Spring `Resource` is an internal JVM reading API; MCP Resource is a contract with URI, metadata, and read responses. One can map to the other, but they are not identical.

**“Using HTTP transport means `resources/read` returns the file directly.”** No. MCP still uses JSON-RPC and content items; blobs typically travel inside Base64 strings.

**“For a PNG image, just convert bytes to `String`.”** Wrong. Bytes will be corrupted; you need `BlobResourceContents` and Base64 or an appropriate media mechanism.

**“Having `resources/list` means the chatbot automatically knows the document's content.”** Wrong. The client/host must call `resources/read` and decide how to pass data into prompts or UI.

**“A resource URI is a public HTTP URL.”** Not necessarily. A URI is an identifier for the MCP Server to resolve; clients do not access it directly by scheme by default.

**“If `mimeType` is accurately declared, the bytes are guaranteed safe.”** No. You must still verify source, format, size, permissions, and parser/rendering safeguards.

**“Having an obscure private URI name is safe because it's hard to guess.”** No. Authorization must be enforced at both discovery and read time.

**“Switching to the modern protocol is just changing the endpoint.”** No. Check revision, lifecycle, and SDK APIs; text/blob rules must still follow the corresponding version's schema.

## MCP Resources Implementation Checklist

- [ ] I distinguish resources, tools, prompts, and Spring `Resource`.
- [ ] URIs are stable, meaningful, and do not map to arbitrary paths/URLs.
- [ ] `resources/list` and `resources/read` are registered using the right SDK/starter version API.
- [ ] Metadata `name`, `description`, and `mimeType` match actual content.
- [ ] Text resources use `text` with explicit encoding (typically UTF-8).
- [ ] Binary resources use Base64 `blob`; the client validates decoded bytes.
- [ ] The server caps size prior to reading/encoding and enforces per-resource and per-tenant permissions.
- [ ] The catalog does not list resources outside the caller's permissions.
- [ ] The Spring service owns data-retrieval logic; the MCP handler acts purely as an adapter.
- [ ] MCP Client and Server agree on protocol revision, transport, and proper session handling.
- [ ] Binary resources are not injected directly as prompt text.
- [ ] When using resource templates, parameter validation is implemented and tested.
- [ ] Caching, notifications, and refresh policies are configured according to actual capabilities.
- [ ] Tests cover missing URIs, unauthorized access, bad encoding, corrupted Base64, wrong MIME, timeouts, and oversize payloads.
- [ ] Logs and traces do not store tokens or full sensitive content.

## Conclusion

In `SPRING_AI_MCP`, an MCP Server can serve **text resources** and **binary resources** through the same MCP contract. Text uses `TextResourceContents.text`, while binary uses Base64-encoded `BlobResourceContents.blob`; both are identified by URI and accessed via `resources/read`. Spring services handle data retrieval and access control, resource registration exposes that content through the MCP Server, and the host-side MCP Client/`ChatClient` determines safe consumption.

To build reliable features, verify not only that resources appear in the catalog, but also **the right content kind, MIME type, bytes, encoding, permissions, and operational limits** on both sides.

### References

- [Model Context Protocol — Resources (revision 2025-06-18)](https://modelcontextprotocol.io/specification/2025-06-18/server/resources): resource catalogs, reading, templates, and metadata.
- [Model Context Protocol — Specifications](https://modelcontextprotocol.io/specification/): cross-checking methods/capabilities for your running revision.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): MCP in the Spring AI ecosystem.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): MCP Server configuration and integration mechanisms.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): connecting MCP Clients.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): `McpSchema` APIs, server resource specifications, and clients.
- [Spring Framework — Resource Abstraction](https://docs.spring.io/spring-framework/reference/core/resources.html): internal JVM `Resource`, contrasted with MCP Resources.

**Version note:** The JSON-RPC examples illustrate general MCP Resources concepts; method names, constructors, registration mechanisms, and lifecycles vary by MCP Java SDK, Spring AI BOM, and protocol revision. When integrating into a real project, consult the documentation for the **exact version in use** and verify with a compatible MCP Client.
