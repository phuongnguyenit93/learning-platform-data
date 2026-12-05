# Designing Resource Templates and Validating URI Variables

## Learning Objectives

This lesson belongs to the **Providing and Managing MCP Resources** chapter of **SPRING_AI_MCP**, where Spring AI enables AI applications to use the Model Context Protocol (MCP) to access **tools, resources, and prompts** through a unified contract. The focus is on **resource templates**: exposing a family of resources with a URI pattern and safely validating values substituted into that pattern before reading data.

After this lesson, you will be able to:

- Distinguish a **concrete resource** from a **resource template** in MCP, and understand how clients discover, select, and read resources.
- Design `uriTemplate` fields with meaningful identifier variables, avoiding placing sensitive data or unbounded strings into URIs.
- Describe the roles of `resources/list`, `resources/templates/list`, and `resources/read` in an MCP session.
- Implement validation of **syntax, segment count, character set, value domain, cross-variable relationships, and access permissions** on an expanded URI.
- Integrate resource template registration concepts with Spring AI MCP Server or the MCP Java SDK, separating the protocol layer from the business service.
- Test valid URIs, malformed formats, percent encoding, path traversal, cross-tenant access, document updates, and read errors.

The running example is an MCP Server providing **policy documents** by region, language, and document ID. The host application uses an MCP Client to read the appropriate document and may inject permitted content into `ChatClient` context. Even though resources are primarily for reading, **access permissions and document integrity** still need the same controls as a data API.

> Version scope: MCP method names and message shapes below are based on the standard resources contract. Class names, builders, and how resource templates are registered via Spring AI / MCP Java SDK may differ between versions; verify the APIs and capabilities actually supported by your running version. The Java validation snippets are illustrative domain code, independent of how the SDK constructs resource responses.

## 1. Where Does a Resource Differ from a Resource Template?

An **MCP Resource** is data provided by a server for a client to read via a **URI**. The data can be text, documents, configurations, records, or other content the application is authorized to use.

A **concrete resource** usually has a full URI, for example:

```text
kb://policies/vn/vi-VN/refund-policy
```

A **resource template** describes **many URIs following a shared pattern**, for example:

```text
kb://policies/{region}/{locale}/{documentId}
```

Here the three parts in curly braces are **variables**. When a client wants to read the Vietnamese refund policy in Vietnam, the values can be:

| Variable | Value | Meaning |
| --- | --- | --- |
| `region` | `vn` | Managed business region. |
| `locale` | `vi-VN` | Language and regional variant. |
| `documentId` | `refund-policy` | Stable document identifier. |

The expanded result is the concrete URI `kb://policies/vn/vi-VN/refund-policy`. When calling `resources/read`, the client sends the **concrete URI**, not the raw template with curly braces asking the server to guess values.

### Comparing Resource, Template, and Tool

| Type | Role | Example | Client Behavior |
| --- | --- | --- | --- |
| **Resource** | Read a resource that already has a fixed URI. | `kb://policies/vn/vi-VN/refund-policy`. | Read the concrete URI via `resources/read`. |
| **Resource template** | Expose a family of parameterized URIs. | `kb://policies/{region}/{locale}/{documentId}`. | Discover template, choose values, then read an expanded URI. |
| **Tool** | Invoke an action with arguments and a result. | `search_policies(query, region)`. | Call `tools/call` per schema. |

A resource template is **not a tool that accepts parameters**. For tools, inputs are described by `inputSchema`. For templates, variables appear in `uriTemplate`; this tells the client how to build a URI, but **does not replace business validation**.

### Why Use Templates Instead of Exposing Thousands of Resources?

Suppose a system has 100 regions, 12 languages, and 5,000 documents. Exposing every document as a static list would waste resources and be hard to maintain. A template expresses the identification rule and allows clients to read only the needed document.

However, **a template does not prove a concrete resource exists**. A syntactically valid expanded URI may still point to an unpublished document or one outside the caller's permissions.

## 2. How MCP Exposes and Reads Templates

MCP separates discovery and read operations:

- `resources/list`: lists concrete resources that the server chooses to expose.
- `resources/templates/list`: lists **resource templates** supported by the server.
- `resources/read`: reads a resource by concrete URI.

A server may expose only resources, only templates, or both depending on implementation and capabilities. **Do not assume templates automatically appear in `resources/list`**; the template list has its own method.

### Exchange Diagram

```mermaid
sequenceDiagram
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant B as PolicyService
    H->>C: Connect to approved server
    C->>S: initialize
    S-->>C: protocolVersion + resources capability
    C->>S: resources/templates/list
    S-->>C: uriTemplate, name, mimeType, description
    H->>H: Select valid region/locale/documentId
    H->>C: Read concrete URI
    C->>S: resources/read(uri)
    S->>S: Parse URI, validate variables and identity
    S->>B: Look up document within permitted scope
    B-->>S: Document content
    S-->>C: resource contents
    C-->>H: Content with URI/MIME type
    H->>H: Filter data and inject into context when needed
```

In real workflows, the host may fetch resources based on user actions or application logic. Exposing a resource on the MCP Server **does not automatically grant the model permission to read everything**. The host controls what content reaches `ChatClient`, and the MCP Server / business service must still enforce authorization.

### Example Response from `resources/templates/list`

JSON-RPC request after initialization completes:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "resources/templates/list",
  "params": {}
}
```

Illustrative response payload:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "kb://policies/{region}/{locale}/{documentId}",
        "name": "policy-document",
        "description": "Read policy by region, language, and document ID",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

Key fields:

| Field | Meaning |
| --- | --- |
| `uriTemplate` | URI pattern used to construct concrete resource addresses. |
| `name` | Recognizable name of the template; not a concrete document. |
| `description` | Explains the data type and usage rules for the client/host. |
| `mimeType` | Expected content type, e.g., `text/markdown`. |

The catalog may be paginated or include extra metadata depending on MCP version; if `nextCursor` is present, the client must follow pagination rules if it needs all results. Do not assume this illustrative response shows all metadata fields of every SDK.

## 3. Designing a Meaningful `uriTemplate`

### 3.1. Variable Naming Conventions

A good template lets readers understand **what the URI identifies** directly from its structure. In this example:

```text
kb://policies/{region}/{locale}/{documentId}
```

- `kb` is an application-defined **URI scheme** used to identify an internal resource group.
- `policies` is the **logical authority/host** of the illustrative URI; it does not imply the client must make an HTTP request to a host with that name.
- `region` is the business region scope.
- `locale` identifies the language variant.
- `documentId` is the identifier of a document.

MCP does not require every resource to use HTTPS. An internal scheme is completely valid as long as server/client support it and URI resolution happens on the server. However, when using custom schemes, ensure you **never accidentally turn this URI into a network URL for an HTTP client to fetch**.

### 3.2. URI Templates vs. Expanded URIs

```text
Template: kb://policies/{region}/{locale}/{documentId}
Concrete: kb://policies/vn/vi-VN/refund-policy
```

In a template, expressions inside curly braces follow URI Template syntax (typically RFC 6570). When expanding, values must be encoded according to the corresponding URI rules. A raw string like `../../private` cannot be freely substituted into `documentId` just because it is a string value.

To keep the example simple and easy to harden, the system uses **unencoded ASCII slug identifiers** for all variables. Display names with Vietnamese diacritics belong in metadata/content, not in the path. This avoids inconsistent decoding across clients, gateways, and servers.

### 3.3. Avoid Overly Broad Variables

A template like the following invites trouble:

```text
file:///{path}
```

If `path` accepts arbitrary strings, clients could attempt to read unexpected filesystem locations. A template like `https://{host}/{path}` can also open up SSRF if the server performs HTTP requests to a client-chosen host.

A better design uses **business domain identifiers** and queries records through an authorized service, such as `documentId`. The server maps the identifier to a document via a controlled data table; clients cannot pick arbitrary file paths, buckets, or hostnames.

## 4. Validating URI Variables Across Multiple Layers

**URI variables are untrusted input**, regardless of whether the client read the template from the server itself. A modified MCP Client or caller can send any string in `resources/read`.

The system must validate in order:

1. **Overall URI:** do scheme, logical authority/host, path, query, and fragment match the contract?
2. **Path structure:** are there exactly three variables in the right positions? Are there empty segments, overly long values, or unexpected delimiters?
3. **Character set:** slugs must contain only allowed characters, avoiding `/`, `\`, control characters, or unexpected percent-encoding.
4. **Domain values:** `region` belongs to the allowlist, `locale` is a supported code, and `documentId` matches a strict regex.
5. **Cross-variable relationships:** is the region/locale combination actually published?
6. **Authorization:** does the document belong to a tenant/region the authenticated identity is allowed to view?
7. **Actual data:** does the document exist, is it published, and does it have an acceptable format and size?

### Recommended Constraint Table

| Variable | Example Contract | What to Reject |
| --- | --- | --- |
| `region` | `vn` or `sg` | `us` if unsupported, empty string, non-canonical casing variants. |
| `locale` | `vi-VN` or `en-SG`, paired with region. | `fr-FR`, `vn/vi-VN`, locale mismatching region. |
| `documentId` | `[a-z0-9][a-z0-9-]{0,63}` | `..`, `../private`, `%` characters, `/`, unusually long IDs. |
| Whole URI | Scheme `kb`, authority `policies`, exactly three segments. | Unexpected query or fragment, embedded userinfo, port, or different host. |

This is a **lab-specific policy**, not a fixed value set mandated by MCP. A real multilingual system might have a larger locale catalog or accept Unicode; in that case, standardize normalization and encoding identically on both sides.

### Syntactically Valid Can Still Be Unauthorized

```text
kb://policies/vn/vi-VN/refund-policy
```

This URI is valid in format. Yet if the document belongs to an internal tenant that the caller cannot access, the service must deny it. **Regex validation is not authorization.** Conversely, an authenticated user must never be allowed to bypass URI structure to point to out-of-scope files or data.

## 5. Java Example: Parsing and Validating a Concrete URI

The snippet below demonstrates a **URI validation class**, reusable in a Spring AI MCP Server or MCP Java SDK resource handler. It intentionally accepts **unencoded ASCII segments only** to avoid ambiguity in how different layers handle `%`.

```java
import java.net.URI;
import java.util.Set;

public final class PolicyResourceUri {

    private static final Set<String> REGIONS = Set.of("vn", "sg");

    private final String region;
    private final String locale;
    private final String documentId;

    private PolicyResourceUri(
            String region, String locale, String documentId) {
        this.region = region;
        this.locale = locale;
        this.documentId = documentId;
    }

    public static PolicyResourceUri parse(String rawUri) {
        if (rawUri == null || rawUri.length() > 200) {
            throw new IllegalArgumentException("Invalid URI");
        }

        final URI uri;
        try {
            uri = URI.create(rawUri);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Malformed URI syntax");
        }

        if (!"kb".equalsIgnoreCase(uri.getScheme())
                || !"policies".equalsIgnoreCase(uri.getHost())
                || uri.getPort() != -1
                || uri.getRawUserInfo() != null
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("Invalid resource source");
        }

        // Use RAW path: do not decode %2F or %2E into '/' or '.'.
        String rawPath = uri.getRawPath();
        if (rawPath == null || rawPath.indexOf('%') >= 0) {
            throw new IllegalArgumentException("Path must not be percent-encoded");
        }

        String[] parts = rawPath.split("/", -1);
        if (parts.length != 4 || !parts[0].isEmpty()) {
            throw new IllegalArgumentException("Invalid URI segment count");
        }

        String region = parts[1];
        String locale = parts[2];
        String documentId = parts[3];

        if (!REGIONS.contains(region)) {
            throw new IllegalArgumentException("Unsupported region");
        }

        boolean localeMatch =
                ("vn".equals(region) && "vi-VN".equals(locale))
                || ("sg".equals(region) && "en-SG".equals(locale));

        if (!localeMatch) {
            throw new IllegalArgumentException("Invalid locale");
        }

        if (!documentId.matches("[a-z0-9][a-z0-9-]{0,63}")) {
            throw new IllegalArgumentException("Invalid document ID");
        }

        return new PolicyResourceUri(region, locale, documentId);
    }

    public String region() {
        return region;
    }

    public String locale() {
        return locale;
    }

    public String documentId() {
        return documentId;
    }
}
```

### Why Check `getRawPath()`?

`URI#getRawPath()` returns the path prior to percent-decoding. If one layer decodes `%2F` into `/` while another has not, the data may split into an unexpected number of segments. For example:

```text
kb://policies/vn/vi-VN/%2e%2e%2fsecret
```

In this lab's design, `%` is rejected so the string above cannot pass the validator. This approach **deliberately narrows the allowed URI set**; it does not mean RFC 6570 forbids percent-encoding. If your application needs Unicode or special characters, define a consistent encode/decode rule, **decode exactly once**, canonicalize, and re-check delimiters and values.

### Why Use Allowlists at Every Level?

- `REGIONS` bounds the region scope.
- `localeMatch` checks the region-and-language pairing.
- The `documentId` regex keeps identifiers as safe, queryable slugs.
- `URI#getHost()` confirms the logical authority; if the URI points to another host, the server refuses to treat it as a resource of this catalog.
- Rejecting unexpected queries/fragments prevents clients from appending `?tenant=other` to request different data since the template defines none.

This class **does not authenticate users or read documents yet**. That is intentional: the URI parser is solely responsible for **structural correctness**, while access rights and data retrieval belong to the business service.

## 6. Resource Read Handler: Check Permissions After Parsing

A document-reading service might expose a business API like this:

```java
public interface PolicyService {

    // Principal is supplied by authentication infrastructure.
    // Must filter by tenant/permissions and return only published documents.
    PolicyDocument findVisibleTo(
            TrustedPrincipal principal,
            String region,
            String locale,
            String documentId);
}

public record PolicyDocument(
        String uri,
        String markdown,
        String mimeType,
        String revision) {}
```

`TrustedPrincipal` and `PolicyDocument` are application-specific types for this example, not MCP-defined types.

Adapter-layer handling:

```java
public final class PolicyResourceHandler {

    private final PolicyService policies;
    private final PrincipalResolver identities;

    public PolicyResourceHandler(
            PolicyService policies,
            PrincipalResolver identities) {
        this.policies = policies;
        this.identities = identities;
    }

    public PolicyDocument read(String requestedUri, Object requestContext) {
        PolicyResourceUri parsed = PolicyResourceUri.parse(requestedUri);

        // Resolver verifies identity from transport/security context;
        // never read self-declared userId/tenantId from URI or prompt.
        TrustedPrincipal principal =
                identities.requireAuthenticated(requestContext);

        PolicyDocument result = policies.findVisibleTo(
                principal,
                parsed.region(),
                parsed.locale(),
                parsed.documentId());

        if (result == null) {
            // Avoid leaking whether an unauthorized document exists.
            throw new ResourceNotVisibleException(
                    "No accessible resource found");
        }

        if (!"text/markdown".equals(result.mimeType())) {
            throw new IllegalStateException("Unsupported MIME type");
        }

        if (result.markdown() == null
                || result.markdown().length() > 200_000) {
            throw new IllegalStateException("Content exceeds limit");
        }

        return result;
    }
}
```

`PrincipalResolver` and `ResourceNotVisibleException` are likewise illustrative types showing responsibility boundaries. In real systems, obtaining identity depends on **transport, Spring Security, sessions, and authorization mechanisms**. With **STDIO** in particular, the server may only know the OS account running the process, not the end user of `ChatClient`. You need an explicit permission mechanism or must restrict the server to its authorized scope.

### Never Concatenate URIs Directly into File Paths

Code such as:

```java
// Unsafe example if documentId is not strictly controlled.
Path path = Path.of("/srv/policies/" + documentId);
String text = Files.readString(path);
```

can create path-traversal risks when input is unchecked. Prefer mapping `documentId` to a document key inside an authorized repository. If reading files is unavoidable, combine validation, canonical path normalization, root-directory containment checks, symlink handling, and proper OS filesystem permissions. Do not rely on simply stripping `".."` to cover all cases.

## 7. Registering a Resource Template with Spring AI / MCP Java SDK

An MCP Server can be built with the Spring AI MCP Server starter or directly with the MCP Java SDK. When configuring it, verify that both the **resource capability** and the **template handler** are actually registered; merely creating a Spring bean or declaring a `uriTemplate` string does not automatically expose the template to MCP Clients.

Conceptually, registration has two parts:

1. **Template metadata**: `uriTemplate`, `name`, `description`, `mimeType`.
2. **Read handler**: receives concrete URIs from `resources/read`, calls `PolicyResourceUri.parse`, checks permissions, reads data, and maps it to a contract-compliant resource result.

The pseudocode below illustrates the registration flow, **not guaranteed method names across every SDK version**:

```text
template = ResourceTemplate(
    uriTemplate = "kb://policies/{region}/{locale}/{documentId}",
    name = "policy-document",
    description = "Read policy by region and language",
    mimeType = "text/markdown"
)

readHandler = (exchange, readRequest) -> {
    requestedUri = readRequest.uri
    document = policyResourceHandler.read(requestedUri, exchange.context)
    return ReadResourceResult(
        contents = [
            TextResourceContents(
                uri = requestedUri,
                mimeType = "text/markdown",
                text = document.markdown
            )
        ]
    )
}

mcpServer = createServer(transport)
    .enableResourcesCapability()
    .registerResourceTemplate(template, readHandler)
    .start()
```

Actual class names usually involve `McpSchema.ResourceTemplate`, `McpSchema.ReadResourceRequest`, `McpSchema.ReadResourceResult`, and the SDK's resource specifications. **Check the exact signatures for your version** of `McpServer.sync(...)`/`McpServer.async(...)` or your Spring AI MCP Server starter integration to see how handlers are wired in.

When running inside Spring Boot, `PolicyService` and `PolicyResourceHandler` are normally managed by dependency injection. If the starter already auto-configures an MCP Server, do not spin up a second SDK server sharing the same endpoint/STDIO pipe; use one consistent registration mechanism.

### Verifying Exposure

A simple check workflow:

- Initialize the MCP Client over STDIO or Streamable HTTP per configuration.
- Verify the server advertises the appropriate resources capability.
- Call `resources/templates/list`; verify `kb://policies/{region}/{locale}/{documentId}` appears.
- Expand the URI into a concrete address and call `resources/read`.
- Verify the response includes the URI, `mimeType`, and content matching the caller's permissions.

A server may successfully return the template list while rejecting a specific URI read because a variable is invalid or the document does not exist. That is expected behavior, **not evidence that the template was registered improperly**.

## 8. Reading a Concrete URI with `resources/read`

The client sends the expanded URI:

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "method": "resources/read",
  "params": {
    "uri": "kb://policies/vn/vi-VN/refund-policy"
  }
}
```

Illustrative response:

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "result": {
    "contents": [
      {
        "uri": "kb://policies/vn/vi-VN/refund-policy",
        "mimeType": "text/markdown",
        "text": "# Refund Policy\n\nApplies to eligible orders."
      }
    ]
  }
}
```

For text resources, `contents` includes text entries and matching metadata. For binary data, MCP supports other content shapes depending on version/capabilities, requiring proper MIME types and encoding. This lesson's example uses **Markdown** only, without mixing PDF or image bytes into the `text` field.

### Returned URI Must Be Consistent

Suppose the client requests `kb://policies/vn/vi-VN/refund-policy` yet the server returns contents with a different URI. The client may misattribute the source or mis-cache it. The handler must ensure **the requested resource identifier and returned content URI match**, or publish clear canonicalization rules.

If redirects or aliases exist, follow a consistent policy; never silently swap region, locale, or document when a user asks for a specific resource. A request for `locale=vi-VN` should not quietly return an English document without documenting the fallback behavior.

### Not-Found Handling

When `documentId` does not exist, the document is unpublished, or the caller lacks permission, the server should return an error via the MCP/SDK mechanism with a safe message. Avoid returning text such as “this is a confidential document so you cannot view it”, which leaks the existence of the data.

When the host uses results as context for `ChatClient`, read errors must be distinguished from **an intentionally empty document**; never generate confident answers from unread data.

## 9. URI Encoding, Canonicalization, and Common Risks

### 9.1. Slashes and Path Traversal

A value like `documentId=../private` can cause a server to read outside its intended directory if concatenated into a path. Correctly expanding a URI template does not guarantee the backend is immune to path traversal; you must still validate every variable and resolve through a controlled service.

### 9.2. Percent-Encoding and Double Decoding

An attacker may try to represent `/` or dots using `%2F`, `%2e`, or nested encoding layers. If a gateway decodes once and the SDK decodes again, the resulting string differs from the original. Enforce consistent rules:

- Define valid character formats for variables before allowing clients to expand URIs.
- Parse the URI on the server and inspect the **raw form** when policy forbids percent-encoding.
- If encoding is permitted, decode **strictly once according to predefined rules**, normalize, and re-verify delimiters and values.
- Never pass unvalidated values into a filesystem path, SQL query string, or external HTTP URL.

### 9.3. Unicode and Case Sensitivity

A document's display title might be `“Return Policy”`, while `documentId` uses `refund-policy`. If Unicode is allowed in URIs, multiple equivalent representations can exist; the application must define explicit normalization, case sensitivity, and encoding rules. Never allow two URIs referring to the same logical document to end up with unintended differences in permissions or caching.

### 9.4. SSRF from Treating URIs as External URLs

An internal server may map a custom resource URI to a backend service; it must never blindly convert it into:

```java
// Unsafe if callers can choose arbitrary hosts.
httpClient.get().uri(userSuppliedUri);
```

If a template contains `{host}` or `{url}`, a caller could try to aim the server at sensitive internal network addresses. For policy catalog resources, look up by document key in the service; the actual backend hostname must come from **trusted server configuration**.

### 9.5. Caching and Authorization

Identical URIs do not mean every caller receives the same data: a server may authorize by tenant or role. If a document depends on identity, caches must include appropriate permission keys/boundaries and invalidation rules. Avoid caching private documents in a shared layer keyed solely by URI.

For public documents, consider placing revision/version in metadata or the URI if immutability is needed; if a “current” URI changes content, clients must understand the refresh rules.

## 10. Versioning, Template Evolution, and Legacy Clients

A resource template is part of your **public contract**. Older clients may cache `uriTemplate`, URI-construction rules, or previously used document URIs.

| Change | Risk | Handling |
| --- | --- | --- |
| Add a new template alongside the old one. | Usually low. | Keep the old template and enforce permissions clearly. |
| Add a new document with a valid `documentId`. | Usually low. | Verify data and permissions before publishing. |
| Rename variable `documentId` to `id` in an active template. | May break clients building URIs by variable name. | Keep an alias/adapter or publish a new template. |
| Reorder `{region}/{locale}`. | Breaks previously built concrete URIs. | Maintain the old read path during transition. |
| Switch `mimeType` from `text/markdown` to `application/pdf`. | May break older clients unable to parse it. | Expose a separate resource/template or compatibility option. |
| Repurpose `region` from business market to internal tenant. | Breaks semantics and authorization. | Define a new contract; never repurpose an existing field. |
| Replace document under the same “current” URI. | Clients may hold stale cached content. | Design revisions, TTLs, and update notifications when supported. |
| Remove a template still used by clients. | Older clients fail to discover or read old URIs. | Monitor usage and announce a deprecation schedule. |

MCP provides resource change notification mechanisms in supported scenarios and capabilities, such as list changes or resource updates. **Do not assume every SDK/client automatically refreshes caches.** Explicitly determine protocol version, capability configuration, notifications, and host refresh logic.

When breaking changes are needed, publish a new template, for example:

```text
kb://policies/v2/{region}/{locale}/{documentId}
```

Then keep v1 readable for as long as older clients remain supported. Putting `v2` in the URI is an **application design choice**, not a mandatory MCP versioning mechanism.

## 11. Resource Template Test Matrix

You need to test **template discovery**, **URI expansion**, **authentication/authorization**, **response content**, and **client compatibility**. Unit tests for the parser are necessary but insufficient; at least one integration test should go through a real MCP Client.

| Test Case | URI or Action | Expected Result |
| --- | --- | --- |
| Discover template | `resources/templates/list`. | Exact `uriTemplate`, name, description, and MIME type present. |
| Read valid document | `kb://policies/vn/vi-VN/refund-policy`. | Returns `text/markdown` and accurate, authorized content. |
| Invalid region | `kb://policies/us/vi-VN/refund-policy`. | Rejected by allowlist. |
| Invalid region/locale pair | `kb://policies/vn/en-SG/refund-policy`. | Rejected by cross-variable check. |
| Missing segment | `kb://policies/vn/vi-VN`. | Rejected because URI does not match template. |
| Extra segment | `kb://policies/vn/vi-VN/x/y`. | Rejected due to wrong path structure. |
| Empty segment | `kb://policies/vn//refund-policy`. | Rejected. |
| Unexpected query | `kb://policies/vn/vi-VN/refund-policy?tenant=other`. | Rejected when template defines no query. |
| Different host | `kb://attacker/vn/vi-VN/refund-policy`. | Reject invalid authority. |
| Special characters | `documentId=../secret`. | Rejected; never reads out-of-scope files. |
| Encoded slash/dot | URI containing `%2F` or `%2e` in a segment. | Rejected per the example's raw-path policy. |
| Very long ID | `documentId` exceeding 64 characters. | Rejected before querying backend. |
| Valid ID but non-existent | `documentId` without a document. | Safely reports not found; no fabricated content. |
| Valid URI but unauthorized caller | Another tenant's document. | Rejected at service layer. |
| Wrong MIME | Backend returns non-Markdown content. | Do not emit response with wrong/spoofed MIME type. |
| Oversized content | Backend returns document exceeding limit. | Return error or chunk per supported design. |
| Legacy client | Client uses v1 URI/template after server adds v2. | v1 path continues working during support window. |
| Modified resource | Same URI but revision changed. | Host handles refresh/cache per policy. |

### Example Integration Scenario

```text
Given: MCP Server exposes template
       "kb://policies/{region}/{locale}/{documentId}"
And:   MCP Client has completed initialize

When:  Client calls resources/templates/list
Then:  the template above is found with mimeType = text/markdown

When:  Client calls resources/read for
       "kb://policies/vn/vi-VN/refund-policy"
Then:  server parses URI and verifies caller read permission
And:   response contents have matching URI and MIME
And:   text contains the published authorized document

When:  Client calls URI containing "%2F" in documentId
Then:  request is safely rejected
And:   service never queries out-of-contract paths

When:  Caller lacks access permission to the document
Then:  neither content nor internal document details are leaked
```

This describes test behavior, not directly executable code. Real system tests should create an MCP Client matching your deployed STDIO or Streamable HTTP transport, execute `initialize`, `resources/templates/list`, and `resources/read`, and verify results/logs without leaking secrets.

## 12. Practice Designing a Second Template

A technical support system wants to expose product configurations by **product model**, **firmware version**, and **document type**. Design the template:

```text
device-docs://catalog/{model}/{firmware}/{docType}
```

Business requirements:

- `model`: product code from the released catalog; does not accept file paths.
- `firmware`: valid system-managed version; does not accept unbounded strings.
- `docType`: one of `manual`, `troubleshooting`, `release-notes`.
- Returned content is Markdown or another explicitly defined MIME type.
- Some documents are restricted to support staff; caller authorization must be checked.

**Exercises:**

1. Write the `resources/templates/list` response for the template above, including `uriTemplate`, `name`, `description`, and `mimeType`.
2. Give three valid concrete URIs and three invalid URIs, including at least one invalid due to path traversal or percent-encoding.
3. Design a Java parser validating scheme, authority, segment count, and allowed values.
4. Sketch the `resources/read` handler: extract URI, parse, check principal, query repository by business keys, and return content.
5. Explain why `firmware` is allowed to contain dots for version formatting, yet cannot use an unbounded `.*` regex and be concatenated straight into a file path.
6. Outline a strategy for when newer firmware changes version formatting while older clients still use the previous template.
7. Design at least four integration tests, including one permission-denial test and one MIME-verification test.

**Completion criteria:** the resource template is properly exposed; concrete URIs are readable via `resources/read`; variables are validated server-side; user/tenant permissions are enforced in the service; invalid URIs never turn into out-of-scope file or network access.

## Key Takeaways

**An MCP resource template exposes a family of resources via `uriTemplate`; the MCP Client discovers it via `resources/templates/list` and then reads a concrete URI via `resources/read`.** Values substituted into the template must be treated as untrusted input: validate **the overall URI, segment count, character set, business domain enums, cross-variable relationships, access permissions, and returned data**. In Spring AI MCP, the resource registration layer only advertises the capability; the parser/handler and business service are responsible for ensuring every expanded URI resolves to **the right document, the right permissions, and the right format**.
