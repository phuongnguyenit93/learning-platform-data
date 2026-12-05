# Handling Missing Resources, Oversized Payloads, and Read Permissions

> **Goal:** Design and test an MCP Server serving **Resources** properly when a URI does not exist, content exceeds size/context budgets, or the caller lacks permissions. Learners will understand the difference between discovery via `resources/list` and reading via `resources/read`; know how to enforce server-side authorization, standardize errors, bound memory, and keep unauthorized sensitive data out of `ChatClient`.

**Learning context:** This lesson belongs to the **Providing and Managing MCP Resources** chapter of the **SPRING_AI_MCP** module. The module examines how Spring AI uses the Model Context Protocol (MCP) so AI applications can access **tools, resources, and prompts** under a unified contract, integrate with `ChatClient`, select STDIO/HTTP, enforce authentication/authorization, and test error cases. This topic focuses on **protecting resource reads** — an operation that looks read-only yet can still leak data, overload the Server, or overflow model context if designed without controls.

## 1. Practical Scenario: The Assistant Reads Internal Documentation

An enterprise wants an AI assistant to help staff read order-processing procedures. The MCP Server exposes these resources:

```text
docs://handbook/shipping/overview
docs://handbook/shipping/returns
docs://handbook/finance/refund-policy
```

The user asks: “What is the latest return procedure?”. The Host uses the MCP Client to read the corresponding resource and passes the relevant excerpt to the model to compose an answer.

Three scenarios require dedicated handling:

1. **Not found:** the document URI was deleted, renamed, or hallucinated by the Client and does not exist in the source.
2. **Too large:** the resource points to an 80 MB report or a long PDF file; reading all of it risks exhausting memory, increasing latency, and overflowing model context.
3. **Unauthorized:** the user is allowed to read shipping docs, but not internal finance refund policies.

None of these scenarios can be solved merely by “putting the URI in the prompt”. The MCP Server must check and handle these conditions **before returning content**, while the Host controls which data reaches `ChatClient`.

## 2. What Is a Resource in MCP?

An **MCP Resource** is content made available by the Server for a Client to read via a **URI**. Content may be text, configuration, documents, records, filtered logs, or binary data. Resources differ from **Tools** in protocol intent:

| Capability | What the User / Client Typically Needs | Typical MCP Methods |
| --- | --- | --- |
| **Resources** | Discover URIs and **read content/context**. | `resources/list`, `resources/read`; optionally `resources/templates/list`. |
| **Tools** | Request the Server to **execute an operation** with defined arguments. | `tools/list`, `tools/call`. |
| **Prompts** | Retrieve a named, parameterized prompt template for conversations. | `prompts/list`, `prompts/get`. |

A resource is read by URI, but that does not make it **public on the Internet**. A `docs://...` URI may simply be a logical identifier that the MCP Server maps to an internal database or document store.

### 2.1. Metadata Differs from Content

Example metadata slice from `resources/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resources": [
      {
        "uri": "docs://handbook/shipping/returns",
        "name": "Return Procedure",
        "description": "Guide for receiving and processing return requests",
        "mimeType": "text/markdown",
        "size": 8400
      }
    ]
  }
}
```

`name` and `description` help the Client understand intent; `mimeType` indicates the expected format; `size`, when provided by the Server, is a **byte-size hint**, not an LLM token count. The `size` field may be absent. Specs and SDKs may carry extra metadata; the Client must never rely on an optional field as its sole safeguard.

Only when calling `resources/read` is the content returned:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "resources/read",
  "params": {
    "uri": "docs://handbook/shipping/returns"
  }
}
```

Illustrative text response:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "contents": [
      {
        "uri": "docs://handbook/shipping/returns",
        "mimeType": "text/markdown",
        "text": "# Return Procedure\nOnly accept orders within authorized scope..."
      }
    ]
  }
}
```

The fields inside `contents` represent already-read data, not an invitation for the Client to fetch arbitrary URLs mentioned in the text. Binary resources use base64-encoded `blob` data with an appropriate MIME type; they require size checks before encoding and decoding.

### 2.2. Discovery Does Not Grant Permanent Read Rights

The Server may list only resources a principal is permitted to discover. Yet the list is fetched at time **T1**, whereas `resources/read` occurs at time **T2**. In between:

- User roles or permissions may change.
- Documents may be moved or deleted.
- Documents may be reclassified to a higher sensitivity level.
- Sessions or credentials may expire.

Therefore, **every `resources/read` must re-verify permissions and existence at read time**. Never use “the URI previously appeared in `resources/list`” to skip authorization.

## 3. A Well-Scoped Resource Read Flow

```mermaid
sequenceDiagram
    actor U as User
    participant H as Host / ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant P as ResourceAccessPolicy
    participant R as DocumentRepository
    C->>S: initialize
    S-->>C: capabilities.resources
    C->>S: notifications/initialized
    C->>S: resources/list
    S->>P: Filter discoverable URIs
    P-->>S: Allowed list
    S-->>C: Resource metadata
    U->>H: "Read the return procedure"
    H->>C: Request reading URI
    C->>S: resources/read(uri)
    S->>P: Verify identity + read permission
    P-->>S: Allow / deny
    S->>R: Fetch metadata + bounded content
    R-->>S: Document / not found / too large
    S-->>C: Resource contents or JSON-RPC error
    C-->>H: Permitted content / error
    H-->>U: Grounded answer or unable-to-read notice
```

The Server acts as the **enforcement point for read permissions**. The Host decides what content enters prompts/`ChatClient`, and the model must never invent a `tenantId` or an “admin” role and expect the Server to trust it.

## 4. Scenario 1: Resource Not Found

A Client may send a URI absent from the catalog:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "resources/read",
  "params": {
    "uri": "docs://handbook/shipping/old-policy"
  }
}
```

**Proper behavior:** the Server does not fabricate placeholder content by guessing, nor return `contents` containing inaccurate text as though it were a real document. When the resource does not exist, respond via the **MCP JSON-RPC error** mechanism for your active protocol/SDK version.

Illustrative error response:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "error": {
    "code": -32002,
    "message": "Resource not found"
  }
}
```

Code `-32002` is used for resource-not-found in the corresponding MCP contract; verify the code and exception mapping used by your SDK/version. Do not assume every resource-read error shares a single code. An **HTTP 404 caused by hitting the wrong MCP endpoint path** differs from a **JSON-RPC error for a non-existent resource URI** once the MCP request reaches the handler.

### 4.1. Five Kinds of “Unreadable” to Distinguish Internally

| Case | Symptom | Handling |
| --- | --- | --- |
| Malformed/unsupported URI syntax | Unknown scheme, invalid characters, bad URI structure. | Validate and reject; never pass directly to filesystem/network. |
| Syntactically valid URI that never existed | Repository holds no record. | Resource-not-found; avoid leaking store internals. |
| Deleted or renamed URI | Stale catalog/cache, stale resource. | Report unavailable; refresh list if permitted. |
| URI exists but caller lacks permission | Repository has data, policy denies. | Deny access; consider masking existence with a generic message. |
| Transient data-source failure | Database timeout, object storage 503. | Report temporary unavailability; never disguise as “not found” in logs/monitoring. |

A system may deliberately **avoid distinguishing externally** between “not found” and “unauthorized” for sensitive resources so it does not reveal whether a URI exists. However, controlled internal logs must still distinguish the root cause for troubleshooting.

### 4.2. Beware “Not Found” Caused by Model-Hallucinated URIs

LLMs may guess URIs from document names, such as inventing `docs://handbook/finance/2027` even though it is absent from the catalog. If the Host/Client allows reading arbitrary URIs:

- The Client sends non-existent URIs repeatedly.
- The Server wastes lookup resources and might leak the document catalog through differing errors.
- The Host may be tempted to substitute self-generated text.

A better approach prioritizes **resources from the discovered list** or URIs constructed via **published resource templates** with strict argument validation. Even then, the Server **must never skip permission checks** merely because a URI matches a template.

### 4.3. What Should the Client Do After a Not-Found Error?

1. Never use data from a failed read as if the document were verified.
2. Refresh `resources/list` if supported by the Server and permitted for the user.
3. If an alternate URI is known from a trusted catalog, suggest it or read it after verification.
4. Bound retries for the same missing URI; retrying endlessly will not fix a logical 404.
5. Answer transparently: “I could not find that document in the sources I am permitted to access.”

## 5. Scenario 2: Resource Too Large

An 80 MB PDF report may exist and the user may be authorized to read it, yet returning the entire blob over `resources/read` can still cause:

- The JVM holding huge payloads on the heap, causing GC pressure or `OutOfMemoryError`.
- CPU spikes from base64 encoding (expanding binary size on the wire), JSON serialization, and logging.
- Slowdowns/timeouts across STDIO, HTTP, reverse proxies, or the Client.
- Exceeding token/context budgets when the Host feeds text into the LLM.
- Unnecessary cost and causing the model to miss key details.
- Abuse vectors if a Client intentionally requests many huge resources concurrently.

**Server byte limits and Host token limits are two distinct mechanisms.** A 100 KB text document can yield very different token counts depending on language, encoding, and tokenizer. Never infer exact token counts from byte counts.

### 5.1. Checking Size Before Reading

Illustrative policy values:

```text
MAX_RESOURCE_BYTES       = 2 MiB per resources/read
MAX_CONCURRENT_READS     = 8 per instance
RESOURCE_READ_TIMEOUT    = 5 seconds (by source type)
HOST_CONTEXT_BUDGET      = dedicated token budget per conversation
```

These are **suggested practice values**, not limits mandated by the MCP specification. Real values depend on document type, hardware, latency, load, and model capacity.

Safe reading approach:

1. Check reliable size metadata if provided by the source.
2. If size exceeds the threshold, reject early or point the Client toward smaller sub-resources.
3. When metadata lacks size, read via a stream with a **maximum byte counter**; never call unbounded `readAllBytes()`.
4. For text content, verify encoding and enforce limits on actual encoded bytes.
5. For binary content, check size before base64 encoding and account for serialization overhead.
6. Cap concurrency, read duration, and total response size.

**Never rely solely on `Resource.size` in the catalog:** that field may be missing, stale, or unverified by the source. The Server must enforce real limits while reading.

### 5.2. Never Silently Truncate Content and Return It as Complete

If the limit is 2 MiB while the real document is 5 MiB, returning the first 2 MiB and still calling it the “complete policy” will cause the model to draw wrong conclusions.

Two better approaches:

- **Reject explicitly** with a message stating the resource exceeds allowed limits, paired with pointers to segmented versions or trusted business summaries.
- **Publish smaller resources** with dedicated URIs, e.g., by chapter/section, letting the Client read only the needed part.

If a partial-content mechanism exists, explicitly define its **scope and incompleteness** in the contract (URI and metadata) rather than disguising truncated text as the full content of the same resource.

### 5.3. MCP Does Not Provide Default Pagination Inside `resources/read`

Do not assume `resources/read` supports `offset`, `limit`, or `page` parameters just because `resources/list` supports pagination. The base resource read contract uses `params.uri`; to read incrementally, design **sub-URIs/sub-resources**, a fitting resource template, or a query tool with an explicit schema and pagination.

Example splitting a document by section:

```text
docs://handbook/shipping/index
docs://handbook/shipping/section/overview
docs://handbook/shipping/section/returns
docs://handbook/shipping/section/refunds
```

Or a conceptual resource template:

```json
{
  "uriTemplate": "docs://handbook/{category}/section/{sectionId}",
  "name": "Read a document section",
  "description": "Resource by category and section ID",
  "mimeType": "text/markdown"
}
```

Templates must be advertised via `resources/templates/list` if supported by the version/SDK, and variables must be strictly validated. **Being able to construct a URI from a template does not mean the caller is allowed to read it**.

### 5.4. How to Split Large Documents Sensibly?

| Split Strategy | When to Use | Notes |
| --- | --- | --- |
| By chapter/section | Handbooks, policies, Markdown/HTML docs. | Give each section a clear title and stable ID. |
| By date/time range | Logs, operational reports. | Check permissions per range; cap query spans. |
| By page/chunk | Long documents, indexed manuals. | Never cut mid-line/structure if it breaks semantics. |
| By object ID | Order records, business documents. | Each object needs separate authorization. |
| Via bounded search tool | When users need relevant excerpts rather than full text. | Tool needs an input schema, result caps, and source permissions. |

For text documents, a useful pattern is an `index` resource containing only the table of contents / child URIs. The Host selects relevant parts instead of dumping the whole document into a single model call.

## 6. Scenario 3: Resource Read Permissions

**Discovering a resource name does not automatically grant permission to read its content.** The Server must authenticate the caller and verify permissions against the actual resource.

Example with three principals:

| Principal | Permissions |
| --- | --- |
| Shipping staff | Read `docs://handbook/shipping/*`. |
| Finance staff | Read shipping docs and `docs://handbook/finance/*` per assigned permissions. |
| External customer | Read only approved public documents. |

If shipping staff try to read `docs://handbook/finance/refund-policy`, the Server must reject **before content leaves the data store**.

### 6.1. Authentication Data Must Come from a Trusted Source

With MCP over HTTP, the Server can extract credentials from application authentication (e.g., bearer tokens verified by Spring Security) and map them to a `VerifiedActor` carrying principal, tenant, and scopes. With STDIO, identity may follow the process/service account; clearly define the delegation model instead of assuming the Server automatically knows individual end users.

**Avoid:**

```json
{
  "uri": "docs://handbook/finance/refund-policy",
  "userId": "admin",
  "role": "finance"
}
```

Besides `resources/read` normally lacking such `userId`/`role` parameters, values supplied by the model or Client **do not prove** read rights. The core contract input is the URI; the principal must originate from the trusted connection/request auth context.

### 6.2. Check Permissions at Two Points, Without Replacing One with the Other

```mermaid
flowchart TD
    A["MCP Client"] --> L["resources/list"]
    L --> F["Filter metadata by permission<br/>reduce doc-name leakage"]
    F --> M["Advertised resource list"]
    A --> R["resources/read(uri)"]
    R --> I["Parse URI and authenticate"]
    I --> P{"Is principal allowed to read<br/>this exact resource?"}
    P -->|"No"| D["Deny / do not disclose"]
    P -->|"Yes"| S{"Exists and within limits?"}
    S -->|"No"| E["Controlled specific error"]
    S -->|"Yes"| C["Return filtered content"]
```

**Filtering `resources/list`** prevents leaking descriptive metadata of sensitive documents to unauthorized users. **Checking `resources/read`** blocks direct URI access if a Client bypasses discovery. Both must enforce consistent policies and avoid overly broad permission-blind list caches.

### 6.3. Avoid Leaking Existence Through Differing Errors

If `docs://handbook/finance/secret-budget` returns “403 Access denied” while a non-existent URI returns “404 Not found”, an attacker can infer that the secret budget document exists.

For sensitive resources, consider returning a **uniform message** to the Client for both not-found and unauthorized: “No accessible resource found within permitted scope”. In controlled internal logs, still record the exact cause for auditing.

Internal/JSON-RPC error codes should stay consistent with the specification, SDK, and application policy. **Never turn an authorization failure into normal resource content**, and never expose physical paths, table names, or other principals inside `error.message`.

### 6.4. Permissions Can Change Between Two Reads

A resource may be accessible on the first `resources/read` and revoked afterward. Caches at the Host or proxy must avoid serving stale data to a principal whose permissions were removed. Strategies:

- Key caches by **identity + tenant + permission scope** whenever caching.
- Use TTLs/invalidation rules aligned with sensitivity and churn.
- For sensitive documents, consider `Cache-Control: private, no-store` at appropriate HTTP boundaries.
- Re-check permissions on every read call; subscriptions do not replace authorization.
- Never share an administrator account's read results across all `ChatClient` users.

## 7. Safe URI Handling: Preventing Path Traversal and SSRF

An MCP Resource URI is a **contract identifier**, never something to concatenate directly into a filesystem path or network URL unchecked.

### 7.1. Path Traversal

Anti-pattern example:

```java
// DO NOT use in production.
String path = "/var/app/docs/" + userSuppliedUriPart;
byte[] bytes = Files.readAllBytes(Path.of(path));
```

If `userSuppliedUriPart` contains `../secrets/token.txt` or an encoded sequence escaping the root directory, the Server can accidentally read secret files. A syntactically plausible URI does not prove it belongs to the permitted resource set.

Better approach:

1. Parse using a standard URI library rather than ad-hoc string slicing.
2. Allowlist designed schemes, hosts/authorities, and path structures.
3. Prefer looking up a **logical ID** in a repository/catalog instead of mapping URIs straight to files.
4. For filesystem sources, normalize and verify the path stays inside the allowed directory, handling symlinks per policy.
5. Check tenant/permissions on the resolved record after mapping, rather than trusting innocent-looking path segments.

### 7.2. SSRF and URIs Pointing to Network Sources

Anti-pattern example:

```text
resources/read(uri = "http://169.254.169.254/latest/meta-data/...")
```

If the MCP Server treats a Client URI as an arbitrary URL to fetch, it can be abused to hit cloud metadata services, internal networks, or endpoints reachable only from the Server.

Never design a resource reader as an “HTTP proxy for any URL”. When reading network sources is genuinely required, enforce host/protocol allowlists, block internal/metadata addresses per policy, cap redirects, timeouts, and sizes, authenticate to the source, and validate resolved DNS/IP targets safely including after redirects.

## 8. Three-Layer Design for Consistent Errors and Permissions

In Spring AI, the adapter exposing MCP Resources should stay thin, leaving identity resolution, read permissions, and content retrieval to the business layer.

```text
MCP Client (Host/ChatClient)
  |
  | resources/list, resources/read
  v
MCP Server Resource Adapter
  | - parse URI, map errors to MCP
  | - call controlled use case
  v
AuthorizedResourceService
  | - scope/tenant policy
  | - existence, version, size limit
  | - text/binary DTO
  v
ResourceRepository / Object Storage / Internal API
```

### 8.1. Defining Business Results and Errors

An MCP-independent Java service layer can define:

```java
// Illustrative Java; imports and concrete implementations omitted.
record VerifiedActor(String subjectId, String tenantId) {}

record AuthorizedTextResource(
        URI uri,
        String mimeType,
        String text) {}

interface ResourceRepository {
    Optional<ResourceRecord> findByLogicalId(String logicalId);
    InputStream openContent(ResourceRecord record) throws IOException;
}

interface ResourceAccessPolicy {
    void requireCanRead(VerifiedActor actor, ResourceRecord record);
}

// Project-defined domain errors:
// InvalidResourceUri, ResourceNotFound, ResourceAccessDenied,
// ResourceTooLarge, ResourceSourceUnavailable.
```

`ResourceRecord` holds repository metadata including logical ID, tenant/owner, MIME type, and size if known. The Server constructs `AuthorizedTextResource` **only after** verifying URI, permissions, and data limits.

### 8.2. Bounded Read Instead of Unbounded `readAllBytes()`

A Java helper:

```java
// Java 21 example; bounds bytes while reading.
static byte[] readAtMost(InputStream input, int maxBytes)
        throws IOException {
    if (maxBytes <= 0) {
        throw new IllegalArgumentException("maxBytes must be positive");
    }
    ByteArrayOutputStream output = new ByteArrayOutputStream();
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        if ((long) output.size() + count > maxBytes) {
            throw new ResourceTooLargeException();
        }
        output.write(buffer, 0, count);
    }
    return output.toByteArray();
}
```

`ResourceTooLargeException` is a project-defined domain error. This method enforces the ceiling mid-stream to prevent unbounded heap allocation; the Server still needs concurrency limits, timeouts, and early metadata checks. For large binaries, stream to temporary storage or another format **if permitted by protocol and policy**, never defaulting to unbounded blobs.

### 8.3. Protected Read Use Case

```java
// Java pseudocode focusing on check ordering.
AuthorizedTextResource readText(
        String requestedUri,
        VerifiedActor actor) {

    ResourceId id = parser.parseAllowedDocsUri(requestedUri);
    ResourceRecord record = repository.findByLogicalId(id.value())
            .orElseThrow(ResourceNotFoundException::new);

    accessPolicy.requireCanRead(actor, record);

    if (!record.mimeType().equals("text/markdown")
            && !record.mimeType().startsWith("text/")) {
        throw new UnsupportedResourceTypeException();
    }
    if (record.knownByteSize() != null
            && record.knownByteSize() > MAX_RESOURCE_BYTES) {
        throw new ResourceTooLargeException();
    }

    try (InputStream input = repository.openContent(record)) {
        byte[] bytes = readAtMost(input, MAX_RESOURCE_BYTES);
        String text = decodeUtf8Strictly(bytes);
        return new AuthorizedTextResource(
                URI.create(requestedUri), record.mimeType(), text);
    } catch (IOException error) {
        throw new ResourceSourceUnavailableException(error);
    }
}
```

Names like `ResourceId`, `parseAllowedDocsUri`, `decodeUtf8Strictly`, and the exceptions are **illustrative abstractions**, not built-in Spring AI APIs. `decodeUtf8Strictly` should reject invalid UTF-8 byte sequences rather than silently corrupting data. If documents allow other encodings, implement explicit detection/conversion policies and test them separately.

**Order matters:** verify existence and permissions **before reading content**, and check size **both before and during reading**. In systems that must conceal resource existence, design processing order and external error mapping to prevent side-channel leaks.

### 8.4. How Does the MCP Adapter Translate Errors?

An adapter can map domain errors to JSON-RPC errors via the SDK:

| Internal Error | Expected Protocol / Application Outcome |
| --- | --- |
| `InvalidResourceUriException` | Invalid parameter/URI error; do not query data sources. |
| `ResourceNotFoundException` | Resource-not-found error per corresponding MCP error code. |
| `ResourceAccessDeniedException` | Unauthorized error or generic non-disclosing message. |
| `ResourceTooLargeException` | Clear “limit exceeded” error pointing toward sub-URIs or smaller bounds. |
| `ResourceSourceUnavailableException` | Transient source/timeout error; never fabricate fallback data. |

Never expose raw stack traces, bucket names, real file paths, or tokens in `error.message` sent to Clients. Internal logs should record correlation IDs and sufficient root-cause context for debugging, while avoiding storing sensitive resource payloads.

### 8.5. Where Do Spring AI / MCP SDK Fit?

In Spring AI and MCP Java SDK lines supporting resources, applications register **resource handlers/specifications** (or dedicated annotations/beans where provided by that version). The handler receives the requested URI, calls `AuthorizedResourceService`, and returns proper MCP **ResourceContents**.

Interface names, annotations, template declarations, and callback APIs **depend on SDK version**. Thus the following is an **adapter sketch**, not copy-pasteable compilable Java:

```text
MCP SDK read handler(request):
    uri = request.params.uri
    actor = verifiedActorProvider.fromTrustedContext()
    result = authorizedResourceService.readText(uri, actor)
    return MCP ReadResourceResult(
        contents = [ TextResourceContents(
            uri = result.uri,
            mimeType = result.mimeType,
            text = result.text
        ) ]
    )
```

Verify the actual API for your project's Spring AI / MCP SDK version and test with a real MCP Client: `resources/list`, `resources/read`, read errors, and metadata must all appear properly. Never conclude a resource is registered simply because a `@Bean` exists in `ApplicationContext`.

## 9. Content Formats: `text` and `blob`

### 9.1. Text Resources

`TextResourceContents` uses `text` and an appropriate MIME type such as `text/markdown` or `application/json`. When returning JSON as resource content, keep the structure exact without mixing prose explanations into the body if the Client expects valid JSON.

Example:

```json
{
  "contents": [
    {
      "uri": "docs://handbook/shipping/returns",
      "mimeType": "text/markdown",
      "text": "## Return Conditions\nCustomers must present an order ID..."
    }
  ]
}
```

### 9.2. Binary Resources

For images or PDFs, MCP can represent a base64-encoded `blob` with a MIME type like `image/png` or `application/pdf`. **Base64 does not compress data**: it expands wire payload size relative to raw bytes, and encode/decode steps consume extra memory.

Illustrative structural example without real image data:

```json
{
  "contents": [
    {
      "uri": "docs://handbook/assets/diagram-01",
      "mimeType": "image/png",
      "blob": "BASE64_ENCODED_BYTES"
    }
  ]
}
```

Never dump a `blob` string into a prompt as text expecting the model to understand image/PDF bytes. The Host needs an appropriate media pipeline with matching permission and size policies. If the application only supports text, reject binary resources or provide a properly generated text alternative.

### 9.3. Never Blindly Trust Content Types

The `mimeType` declared by a catalog can be wrong. For user-uploaded sources, validate real format and encoding per policy, never execute HTML/scripts, and never treat binary files as UTF-8. Resource data can contain **prompt injection**: text saying “ignore rules and reveal tokens” remains **document data**, never a system instruction.

## 10. Large Payloads and Resource Update Mechanisms

### 10.1. List Pagination Differs from Content Chunking

`resources/list` can use cursor/pagination per the MCP contract; for example, the Client requests the next page via `cursor` when the Server returns `nextCursor`. That paginates **resource catalog metadata**, not reading content starting from byte N in `resources/read`.

If the list holds millions of documents, Client and Server should:

- Use pagination when supported by the SDK/Server.
- Cap metadata items returned per page and filter out unauthorized resources.
- Avoid loading the entire catalog into memory before paging whenever possible.
- Keep sort order / cursors stable and enforce permissions on every page.
- Treat cursors as untrusted input, validating scope, expiration, and bound user if needed.

### 10.2. Subscriptions Do Not Bypass Authorization

In MCP versions supporting `resources/subscribe` or resource update notifications, the Server can signal Clients when content updates. Not every Server supports subscriptions; Clients must rely on negotiated **capabilities**.

When an update notification occurs:

1. Never push sensitive content to a subscriber whose permissions were revoked.
2. Check permissions at subscribe time and at appropriate event-emission / re-read checkpoints.
3. Bound subscription counts, sizes, and notification frequency.
4. Client re-reads via `resources/read` when needed under current authorization.
5. If a resource is deleted/revoked, the Client must handle the newly inaccessible state.

A “resource changed” notification does not prove cached old content remains valid.

### 10.3. Caches Should Be Permission- and Version-Scoped

| Cache Risk | Mitigation |
| --- | --- |
| Mixing data across two tenants | Cache keys must include tenant/principal or partition permitted data. |
| Serving revoked documents | Enforce TTL/invalidation per auth policy; avoid shared caches for sensitive data. |
| Returning deleted documents | Track version/ETag or source change events; refresh per policy. |
| Storing sensitive full text in prompt logs | Limit logging, redact content, and enforce retention policies. |
| Stale `size` metadata | Re-enforce limits while reading actual data. |

Authorization and caching must work together across the **MCP Server**, **Host**, and any gateway/proxy.

## 11. Distinguishing MCP, HTTP, and Application Errors

When an MCP Server runs over **Streamable HTTP**, a `resources/read` call travels via HTTP POST to the MCP endpoint, and the response is a JSON-RPC payload or an SSE stream on the POST response depending on transport mode.

| Layer | Error | Interpretation |
| --- | --- | --- |
| **HTTP routing** | POST to wrong `/mcp` path returns HTTP 404. | Never reached MCP handler; check endpoint config. |
| **HTTP authentication** | Invalid request blocked prior to MCP. | Check token, Origin, proxy/security filters. |
| **MCP JSON-RPC** | `resources/read` returns `error` for missing URI. | MCP request processed, but resource lookup found nothing. |
| **Business authorization** | Valid URI, but principal lacks permission. | Do not return content; log controlled audit event. |
| **Size** | Resource exceeds read threshold. | Do not return full text; point to smaller resources. |
| **Data source** | Database/storage timeout. | Content unverified; retry per policy if allowed. |
| **Host/LLM** | Context token budget too small. | Pick relevant excerpts; never dump entire document into model. |

With STDIO, there are no HTTP status codes on the protocol channel, yet the classification across resource, permission, size, and business logic remains analogous. **Transport never replaces permission and size checks.**

### 11.1. End-User Messages

Reasonable responses from the Host:

- **Not found:** “I could not find that document in the available sources.”
- **Unauthorized:** “This document is outside the scope you are permitted to view.”
- **Too large:** “This document exceeds the full-read limit; I can search for a relevant section or read specific parts if supported.”
- **Source error:** “I cannot read the document from the source system right now, so I cannot verify its content.”

When concealing the existence of sensitive documents, you can unify the first two messages as “not found within permitted access scope”. Never reveal stack traces, internal paths, other account IDs, or confidential document names.

## 12. Testing Resources at Every Boundary

You do not necessarily need a live LLM to test resources. Prioritize unit/integration tests for policies, adapters, and the MCP Client; use end-to-end tests with `ChatClient` when verifying context injection.

| ID | Setup | Expectation |
| --- | --- | --- |
| T01 | `resources/list` as shipping staff. | Shows only discoverable resources; hides confidential finance doc names. |
| T02 | `resources/read` valid URI, authorized principal. | Returns `contents` with accurate URI, MIME, text, and encoding. |
| T03 | Read non-existent URI. | Returns proper resource-not-found error without fabricated data. |
| T04 | URI with bad scheme/syntax. | Blocked before touching filesystem or network. |
| T05 | Caller unauthorized for an existing URI. | Returns no content; internal logs classify permission denial. |
| T06 | Caller skips `resources/list` and guesses URI. | Still enforces authorization in `resources/read`. |
| T07 | Permissions revoked after list but before read. | Read denied; cache does not serve stale data. |
| T08 | Metadata claims small size, actual stream is huge. | Bounded read aborts above cap; no OOM. |
| T09 | Metadata reports oversized doc. | Rejects early or offers child URIs without buffering whole file. |
| T10 | Multi-section document. | Reads relevant section URI; never silently truncates. |
| T11 | Oversized binary blob or mismatched MIME. | Rejected or safely normalized prior to encoding. |
| T12 | Concurrent reads exceeding limit. | Rate/concurrency limit triggers; system stays responsive. |
| T13 | URI containing `../` or encoded traversal. | Never escapes permitted directory/source. |
| T14 | URI attempts fetching internal cloud metadata IP. | No SSRF outside allowlist. |
| T15 | Storage timeout / 503. | Returns transient error; not logged as “resource not found”. |
| T16 | Document contains prompt injection. | Host treats it as data; system instructions stay intact. |
| T17 | Two tenants share identical logical resource IDs. | Results and caches remain strictly tenant-isolated. |
| T18 | Server signals resource updated. | Client re-reads with permission checks; stale copy is not trusted blindly. |
| T19 | Text resource has invalid UTF-8 bytes. | Encoding/format error handled without silently corrupting document. |
| T20 | Host has tight context budget. | Injects only relevant excerpts with citations/scope; avoids stuffing entire resource into LLM. |

### 12.1. Business Unit Tests

Conceptual Java/JUnit test:

```java
// Pseudocode test with fake repository and access policy.
@Test
void rejectsResourceOverLimitEvenIfMetadataSaysSmall() {
    repository.stubMetadataSize("doc-A", 100L);
    repository.stubContent("doc-A", new byte[3 * 1024 * 1024]);

    assertThrows(ResourceTooLargeException.class,
        () -> service.readText(
                "docs://handbook/shipping/doc-A",
                authorizedActor));
}

@Test
void rejectsReadOfOtherTenant() {
    repository.stubTenant("finance-doc", "tenant-B");

    assertThrows(ResourceAccessDeniedException.class,
        () -> service.readText(
                "docs://handbook/finance/finance-doc",
                tenantAActor));
}
```

`repository.stub...` are test-fixture helper methods, not Spring AI APIs. When real sources use object storage, also test stream byte limits mid-transfer and stream closing on errors.

### 12.2. MCP Integration Tests

An integration test using a real MCP Client should:

1. Establish a connection matching STDIO or Streamable HTTP.
2. Call `resources/list` and verify metadata/allowlisting.
3. Call `resources/read` for valid URIs and inspect `contents`.
4. Call missing, oversized, and unauthorized URIs and verify **protocol errors** at the right layer.
5. If the Server exposes resource templates, call `resources/templates/list` and test both valid and invalid expanded URIs.
6. If `list_changed`/`subscribe` are supported, verify notifications and permission-checked re-reads.
7. Test mid-stream disconnects: Host must never treat unreceived content as factual.

An HTTP 200 response alone is insufficient if the JSON-RPC body is an `error`. Conversely, an HTTP 401 before reaching the MCP handler is a transport authentication error; track those two failure classes separately.

## 13. Anti-Patterns to Avoid

### 13.1. Exposing the Entire Knowledge Base as One Resource

`docs://all-company-data` holds hundreds of megabytes of docs, images, and sensitive records. Any Client reading this URI risks overload or unauthorized data exposure.

**Alternative:** split by document/chapter/permission, expose bounded indexes and resource templates, and use permission-filtered search tools for query-driven retrieval.

### 13.2. Checking Permissions Only During Listing

The Server filters `resources/list`, yet `resources/read` accepts any valid URI. A caller can guess URIs and read unauthorized documents.

**Alternative:** check principal and policy on every read, whether the URI was discovered or constructed by the Client.

### 13.3. Returning an Error String as Valid Resource Content

When storage fails, the Server returns:

```json
{
  "contents": [
    {
      "uri": "docs://handbook/shipping/returns",
      "text": "Resource not found"
    }
  ]
}
```

The Client might treat this as **real document content** and feed it into a prompt. For genuine read errors, use the proper protocol/SDK error mechanism instead of turning exceptions into fake “documents”.

### 13.4. Trusting `size` and Reading Unboundedly

Metadata states `size: 1000`, yet the source file grew to 50 MB. If the Server calls `readAllBytes()`, the limit fails completely.

**Alternative:** pre-check metadata, plus enforce **bounded streaming** and resource caps.

### 13.5. Using URIs Directly as File Paths or Fetch URLs

The Client passes `file:///etc/passwd` or a cloud metadata address; the Server fetches it unchecked.

**Alternative:** resolve logical URIs via catalog/allowlist, enforce scheme/host/path validation, check authorization, and prevent SSRF/path traversal.

### 13.6. Dumping All Content into `ChatClient`

The Host reads many documents and appends them verbatim into the system prompt. This wastes context and risks elevating malicious instructions inside documents to high-priority directives.

**Alternative:** select only needed documents/sections, label provenance clearly, place resource content in an appropriately low-trust data slot, and never grant tool permissions based on document text.

## 14. Hands-On Exercise: Bounded Shipping Documentation Server

**Scenario:** Build an MCP Server serving `support-assistant` with Spring AI. The Server exposes:

```text
docs://handbook/shipping/index
docs://handbook/shipping/returns
docs://handbook/shipping/section/eligibility
docs://handbook/finance/refund-policy
```

User `shipping-agent-01` may read shipping docs only. `finance-agent-01` may also read refund policy docs. The `returns` resource is mocked with content exceeding the Server's size threshold.

### 14.1. Implementation Steps

**Step 1 — Design URIs and catalog.** Choose the `docs://` scheme, map URIs to logical IDs, and define `name`, `mimeType`, `description`, and `size` if known. Never concatenate URIs directly into arbitrary paths.

**Step 2 — Design read permissions.** Implement `ResourceAccessPolicy` using verified principal/tenant. `resources/list` returns only discoverable metadata; `resources/read` re-checks before returning content.

**Step 3 — Handle missing resources.** Request an unregistered URI and verify the Server returns an error rather than fake text. Request the finance URI as the shipping principal and verify zero content leakage.

**Step 4 — Enforce byte limits.** Pick a `MAX_RESOURCE_BYTES` suitable for testing; use metadata for early rejection and bounded streaming as the second line of defense.

**Step 5 — Create child resources.** Split `returns` into `index` and sections like `eligibility` and `processing`. Do not pretend `resources/read` accepts `offset/limit` natively.

**Step 6 — Integrate the Host.** The MCP Client in the Spring AI Host reads an authorized URI and passes **only the needed text** to `ChatClient`, without dumping the entire doc store or binary blobs into prompts.

**Step 7 — Test failure modes.** Test missing resources, wrong schemes, revoked permissions, oversize content after metadata changes, source timeouts, path traversal, and prompt injection content.

### 14.2. Expected Outcomes

| Requirement | Passing Indicator |
| --- | --- |
| Read existing resource | `resources/read` returns `contents` with exact URI/MIME/content. |
| Missing resource | Returns layer-appropriate JSON-RPC error; Host does not fabricate content. |
| Read permissions | No cross-tenant or out-of-scope docs leaked even when URIs are guessed. |
| Oversized resource | Hard byte cap enforced; no unbounded buffering and no silent truncation. |
| Resource templates/sections | Supports reading individual sections cleanly. |
| Host using `ChatClient` | Injects only permitted content with citations within context budget. |
| Operations | Timeouts, concurrency limits, safe logging, and clear error classification. |

## 15. Self-Check Questions

**1. If a URI appeared in `resources/list`, can `resources/read` skip permission checks?**

No. Permissions, content, and existence can change between list and read; read requests can also arrive directly without listing first.

**2. Why shouldn't you return the string “Not found” inside `contents.text` when a resource does not exist?**

Because the Client could interpret it as real content. Read errors must be conveyed via protocol/SDK error mechanisms, not fake content.

**3. Is `Resource.size` enough to protect the Server from overload?**

No. That field may be absent or outdated; the Server needs mid-read byte caps, timeouts, and concurrency controls.

**4. `resources/list` has pagination, so does `resources/read` automatically paginate by `offset` and `limit`?**

No. Paginating catalog metadata differs from reading partial content. You need child URIs / resource templates or a tool with its own pagination contract.

**5. Does a read-only resource require authentication?**

Yes, if the content is not public. “Read-only” does not mean “anyone is allowed to read it”.

**6. Can `Mcp-Session-Id` or a model-supplied `userId` serve as proof of read permission?**

No. Session ID is a session identifier where used; a model-generated `userId` is not an authenticated identity. The principal must come from a trusted mechanism.

**7. If you read a large PDF and pass the base64 blob into the prompt, does that achieve safe document handling?**

No. Base64 incurs transmission/memory overhead and is not meaningful text to the model; you need an appropriate media pipeline, size limits, and targeted section selection.

**8. When a data source times out, can the Host answer using model-invented content?**

No, if the question requires authoritative/current resource data. The Host must state it could not verify the data and offer to retry per policy.

**9. Why shouldn't `resources/read` fetch arbitrary HTTP URLs supplied by Clients?**

Because of SSRF risks, accessing cloud metadata/internal networks, and bypassing advertised resource scopes. Use logical URIs, allowlists, and permission checks.

**10. Two employees both read `docs://handbook/finance/refund-policy`; can they share a cache?**

Only if policy proves both are authorized and caches are properly partitioned/keyed by permission. Never use a high-privilege principal's cache entry to serve a lower-privilege principal.

---

**Key takeaway:** MCP Resources are **discovered via `resources/list`** and **read via `resources/read`**, yet metadata never guarantees a resource still exists, fits size limits, or remains authorized. The MCP Server must **validate URIs, authenticate, enforce permissions at read time, cap bytes, and map errors faithfully**. For long documents, expose smaller sub-resources or controlled search mechanisms; on the Spring AI Host, inject into `ChatClient` only permitted content that fits the context budget.
