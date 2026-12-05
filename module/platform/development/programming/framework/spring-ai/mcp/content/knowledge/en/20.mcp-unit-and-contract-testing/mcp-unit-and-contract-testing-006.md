# Testing URI Templates, MIME Types, and Resource Content

> **Chapter:** MCP Unit and Contract Testing  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI integrates the Model Context Protocol (MCP) so AI applications use tools, resources, and prompts through a unified protocol contract. An MCP Resource is typically registered with a URI or URI template, advertises a MIME type, and returns text or binary content. If a template expands wrongly, a content type is misdeclared, or data mutates over the transport, the MCP Client and `ChatClient` may misprocess documents, fail to decode files, or accidentally leak data. This lesson guides testing at the **function, JSON-RPC contract, and SDK integration levels** to prove resources work accurately and safely.

## Learning Outcomes

After this lesson, you can:

1. Distinguish the three RPCs `resources/list`, `resources/templates/list`, and `resources/read` along with each test type's role.
2. Explain RFC 6570 URI templates, substitute variables into concrete URIs, and verify bidirectional matching/expansion per the application contract.
3. Build test datasets for special characters, percent encoding, Unicode, invalid paths, wrong URI schemes/authorities, and cross-tenant access.
4. Verify MIME types in **resource catalogs/templates** and **resource contents**, without equating MIME types to filename extensions.
5. Verify text content, Base64 blobs, UTF-8, byte length, `contents[]` structure, attached URIs, and data limits.
6. Write JUnit 5 unit tests for parsers/validators/resource services and contract tests for real MCP messages.
7. Separate expectations of legacy MCP (e.g., 2025-06-18) from MCP 2026-07-28, particularly `resultType`, `ttlMs`, `cacheScope`, and `_meta`.
8. Test resource permissions, cache isolation, input validation, errors, content updates, and concurrent multi-session conditions.
9. Design test fixtures, assertions, edge-case matrices, and acceptance criteria reusable after every Spring AI/MCP Java SDK upgrade.

## 1. Why Does a Resource Need Contract Testing?

Suppose an MCP Server advertises:

~~~text
URI template: kb://documents/{documentId}
MIME type:    text/markdown
Example:      kb://documents/policy-shipping
~~~

The `ChatClient` application needs to read the shipping document to answer users. At least four defects can occur:

- `resources/templates/list` advertises `kb://documents/{id}`, while the handler expects variable `documentId`; the client builds mismatched URIs.
- `resources/read` returns Markdown content, while the catalog claims `application/pdf`; the client tries decoding the wrong format.
- The resource has the right URI, yet `contents[0].uri` points to another document or text drops Vietnamese diacritics.
- A tenant A caller alters the URI to a tenant B document and the handler serves it because it only checked URI syntax.

A unit test merely calling a Java method returning `String` misses bugs in JSON-RPC serialization, annotation scanners, or transports. Conversely, checking only HTTP status `200` proves neither accurate content nor authorization.

~~~mermaid
flowchart TD
    A["Declare @McpResource / MCP SDK"] --> B["resources/templates/list"]
    B --> C["Expand URI template"]
    C --> D["resources/read"]
    D --> E["ReadResourceResult.contents"]
    E --> F["MIME + text/blob + bytes"]
    F --> G["Client parse / ChatClient context"]
    H["Unit tests"] --> C
    H --> D
    I["Contract tests"] --> B
    I --> E
    J["Integration tests"] --> A
    J --> G
~~~

**The goal is not merely "reading a file", but proving publisher and consumer share the exact same contract.**

## 2. Three Key MCP Operations

| RPC | Purpose | What to test |
| --- | --- | --- |
| `resources/list` | List concrete resource URIs | URI, name, MIME type, visibility permissions, pagination |
| `resources/templates/list` | List parameterized URI templates | `uriTemplate`, variable names, resource name, MIME, expandability |
| `resources/read` | Return content for a requested URI | `contents[]`, text/blob, actual MIME, URI, ACLs, size, errors |

Example:

- `resources/list` may return `kb://documents/policy-shipping`.
- `resources/templates/list` may advertise `kb://documents/{documentId}`.
- The client supplies ID `policy-shipping` to build the concrete URI and sends `resources/read`.

The server is not required to list **every** URI expandable from a template. A template over dynamic data can represent millions of URIs without `resources/list` enumerating all of them.

### 2.1. Resources Can Use Custom URI Schemes

MCP Resource URIs can use `file:`, `https:`, or custom schemes such as `kb:` and `orders:`. Never assume every URI is a directly fetchable HTTP URL.

In `kb://documents/policy-shipping`:

- `kb`: application-defined scheme.
- `documents`: authority per the resource's contract.
- `/policy-shipping`: path holding a document ID.
- Content is read **through the MCP Server**, not by assembling arbitrary URLs and sending raw HTTP requests.

If a URI scheme falls outside the registered set, the server must reject it per contract rather than falling back to the local filesystem or external URLs.

## 3. JSON-RPC Contract of a Resource Template

For the MCP 2025-06-18 contract family, a typical call looks like:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/templates/list",
  "params": {}
}
~~~

Illustrative response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "kb://documents/{documentId}",
        "name": "knowledge-documents",
        "description": "Authorized knowledge documents",
        "mimeType": "text/markdown"
      }
    ]
  }
}
~~~

**Minimum assertions:**

1. Response carries `jsonrpc = "2.0"` and the matching request/response ID.
2. `result.resourceTemplates` is an array.
3. Each entry has `uriTemplate` and `name` per the protocol.
4. The template actually contains variable `documentId` used by the handler.
5. `mimeType`, when advertised, matches the content type returned by URIs matching that template.
6. No unauthorized templates or document names are disclosed to the current caller.
7. If pagination is supported, pages neither drop nor duplicate items against contract.

### 3.1. Conditional MIME Types in Templates

A resource template declaring `mimeType: "text/markdown"` must stay consistent across **every real resource the template represents**, per the application contract. If URIs can return either PDF or Markdown depending on ID, do not advertise a single wrong fixed MIME for all of them.

Depending on design, you can:

- Split into two templates: `kb://markdown/{id}` and `kb://pdf/{id}`.
- Omit a fixed MIME from the template if the protocol allows it.
- Return the exact MIME on **each** individual resource content when read.

**Never treat catalog `mimeType` as proof of valid actual content.** It is server-declared metadata that still must be verified on read.

### 3.2. Do Not Equate `name` with `uriTemplate`

`name` is the resource template identifier/label; `uriTemplate` is the URI pattern. A test asserting only name `knowledge-documents` without checking the template misses renamed variables or wrong schemes.

During refactoring, authors might update `description` without breaking clients; changing `{documentId}` to `{id}` or altering the scheme can break the contract. Snapshot tests should separate **protocol-significant fields** from mutable descriptive text.

## 4. `resources/read` Contract and `contents[]`

Reading a concrete URI:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "kb://documents/policy-shipping"
  }
}
~~~

Illustrative MCP 2025-06-18 text response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "kb://documents/policy-shipping",
        "mimeType": "text/markdown",
        "text": "# Shipping\nEstimated delivery time: 3–5 days.\n"
      }
    ]
  }
}
~~~

In the resource contract:

- `contents` is an **array**, not a single `String`.
- Text content includes `text` and `uri`, plus `mimeType` when known.
- Binary content carries `blob` (Base64) instead of `text`.
- One call can return **multiple** resource contents depending on functionality; never assume `contents.length == 1` is a universal MCP Server rule.
- `contents[i].uri` identifies that content or sub-resource; it need not always equal the request URI when contracts return multiple items.

For a single-document resource like `kb://documents/{documentId}`, the application can specify "must have exactly one content item whose URI equals the request URI". That is a **tool/resource-specific contract**, not a universal rule for all resources.

### 4.1. Assertions Better Than Non-Empty Checks

For `policy-shipping`:

~~~text
assert result.contents is array
assert size(result.contents) == 1
assert contents[0].uri == "kb://documents/policy-shipping"
assert contents[0].mimeType == "text/markdown"
assert contents[0] has text
assert contents[0] does NOT have blob
assert contents[0].text == expectedFixture
assert UTF-8 bytes of text <= configured MAX_BYTES
assert no secret/PII beyond permission
~~~

Checking only `text.contains("Shipping")` can miss truncation in the second half or leaked data from another tenant.

### 4.2. Resource Read Errors Differ from Tool Errors

`resources/read` returns `ReadResourceResult` on success. It is not `tools/call`, so do not apply `CallToolResult.isError` logic to resources.

An invalid URI, missing resource, or unauthorized caller may yield a JSON-RPC error or error response depending on SDK/transport and policy; **verify against your actual version**. Key checks:

- Never return forbidden content.
- Never hit repositories/files/networks on invalid input.
- Never leak raw stack traces, tokens, or internal paths.
- Keep error classes/contracts stable enough for clients.

## 5. URI Templates and RFC 6570

A URI template expresses how URIs are built from variables. MCP resource templates follow RFC 6570 syntax; in Spring AI, `@McpResource(uri = "kb://documents/{documentId}")` is a common example.

Given template:

~~~text
kb://documents/{documentId}
~~~

and value:

~~~text
documentId = policy-shipping
~~~

the client expands:

~~~text
kb://documents/policy-shipping
~~~

### 5.1. What to Check on URI Templates

| Check | Question |
| --- | --- |
| Variable name | Does it use the exact `documentId` expected by the handler? |
| Variable count | Are any variables missing or extra relative to the contract? |
| URI expansion | Do valid values produce exact URIs without double-encoding? |
| URI matching | Does the handler accept the expanded URI? |
| Encoding | Are percent encoding and special characters handled consistently? |
| Scheme/authority | Can callers switch to another host/scheme? |
| Canonicalization | Do two equivalent representations share semantics per policy? |
| Boundary | Are URIs with `../`, `%2F`, or `?` handled properly? |
| Authorization | Are syntactically valid yet unauthorized URIs denied? |
| Discovery | Does the template appear in catalogs per version/permissions? |

### 5.2. Do Not Hand-Roll Half an RFC 6570 Expander

Templates may use various RFC 6570 operators. `{var}`, `{+var}`, query expansion, and reserved-character encoding **do not behave identically**. When complex structures are needed, use a protocol-compatible URI-template implementation and test round-trips with a real MCP Client.

Our document example deliberately picks **a single ASCII segment ID with a narrow allowlist** so IDs never carry reserved characters. That is an **application contract choice**, not an RFC 6570 restriction to ASCII.

### 5.3. Valid and Invalid URI Matrix

For contract `kb://documents/{documentId}` with ID pattern `[a-z][a-z0-9_-]{0,63}`:

| Input URI | Expectation |
| --- | --- |
| `kb://documents/policy-shipping` | Syntactically accepted |
| `kb://documents/faq_returns` | Syntactically accepted |
| `kb://documents/a` | Accepted |
| `kb://documents/` | Rejected: empty ID |
| `kb://documents/../secret` | Rejected: path traversal |
| `kb://documents/%2e%2e` | Rejected: percent-encoded traversal |
| `kb://documents/policy%2Fsecret` | Rejected: encoded slash |
| `kb://documents/policy/secret` | Rejected: extra segment |
| `kb://documents/policy?raw=true` | Rejected if query outside contract |
| `kb://documents/policy#fragment` | Rejected if fragment disallowed |
| `file:///etc/passwd` | Rejected: wrong scheme/authority |
| `https://documents/policy` | Rejected: wrong scheme |
| `kb://other/policy` | Rejected: wrong authority |
| `kb://user@documents/policy` | Rejected: out-of-contract userinfo |
| `kb://documents:8080/policy` | Rejected: out-of-contract port |
| `kb://documents/%00` | Rejected: encoded control character |
| `kb://documents/policy%252Fsecret` | Rejected: double-encoding |
| `kb://documents/Policy` | Rejected per lowercase ID policy |
| `kb://documents/chinh-sách` | Rejected per ASCII ID policy; Unicode display titles can be stored separately |

**Do not treat these "rejected" cases as mandatory rules for every MCP URI template.** They represent a strict application-specific contract designed to simplify validation and prevent out-of-scope access.

### 5.4. Encoding, Decoding, and Unicode

Bugs commonly arise when:

- The client encodes once and the server decodes twice.
- The server matches the raw URI while the repository uses the decoded URI.
- Two Unicode strings have different codepoint sequences yet look identical.
- `+`, spaces, `%`, and reserved characters are treated identically in paths vs. queries.
- Filesystem case-sensitivity differs from URI policy.

Define **the exact decode boundary**, limit decode passes to one, and specify the application's canonical form. For internal IDs, you can use narrow ASCII IDs while storing Unicode titles in content/metadata to avoid confusing identity with display text.

## 6. MIME Type: Contract Between Metadata and Actual Data

A MIME type (media type) has form `type/subtype`, optionally with parameters such as `charset=utf-8`. It tells the MCP Client how to render or process data.

| Content kind | Example MIME type | Typical content field |
| --- | --- | --- |
| Plain text | `text/plain` | `text` |
| Markdown | `text/markdown` | `text` |
| JSON | `application/json` | `text` containing valid JSON |
| CSV | `text/csv` | `text` |
| PNG | `image/png` | Base64 `blob` |
| PDF | `application/pdf` | Base64 `blob` |
| Unknown binary | `application/octet-stream` | Base64 `blob` |

**A MIME type alone does not dictate `text` vs `blob` in every case**; MCP defines distinct content types, while applications establish explicit contracts per resource. For textual JSON, `text` must contain parseable JSON when `application/json` is advertised.

### 6.1. Three Places MIME Typically Appears

1. `resources/list[].mimeType`: metadata of a concrete resource, if declared.
2. `resources/templates/list[].mimeType`: general type for URIs produced from the template, if declared.
3. `resources/read.result.contents[].mimeType`: metadata of the actual content returned on read.

Good contract tests cross-check metadata against read results. If a template advertises `text/markdown` yet `resources/read` returns a PDF blob, that is a contract failure unless policy explicitly defines polymorphic behavior.

### 6.2. MIME May Be Optional in the Protocol

In MCP, `mimeType` on some resource metadata and content items is **optional**. Therefore distinguish:

- **Protocol conformance test**: client tolerates missing `mimeType` when allowed by the version's schema.
- **Application contract test**: your server **commits** to always returning `text/markdown`, so omitting it is a regression.

Never assert "every MCP resource must include MIME" and blame a compliant client/server when the protocol makes it optional.

### 6.3. Checking Charset and Byte Length

For text `"Xin chào"`:

- Java `String.length()` counts UTF-16 code units, not UTF-8 encoded bytes.
- Byte length must be computed via `text.getBytes(StandardCharsets.UTF_8).length`.
- Non-ASCII characters can span multiple bytes.
- `LF` vs `CRLF` line endings or a UTF-8 BOM can break exact content comparisons.
- If the application declares a charset parameter in MIME, byte encoding must match that commitment.

When tests compare **exact content**, lock UTF-8, newline style, and BOM rules in fixtures. If the contract permits whitespace normalization, document which normalization applies and avoid discarding meaningful formatting.

### 6.4. Never Determine MIME from File Extensions

A file named `report.md` is not guaranteed to hold Markdown; a binary can be renamed. For externally uploaded inputs, the server should validate actual content/format per policy rather than trusting filenames. Never render untrusted data as HTML or execute scripts merely because MIME says `text/html`.

For outputs passed to a model, enforce length bounds, PII/secret policies, data provenance, and content-type filtering; **a valid MIME type does not mean the content's instructions are trustworthy**.

## 7. Binary Resources and Base64

Image or PDF resources are typically represented via Base64 `blob`. For example, bytes:

~~~text
00 01 02 03 FF
~~~

encode to:

~~~text
AAECA/8=
~~~

Legacy-style MCP response:

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "contents": [
      {
        "uri": "kb://assets/sample",
        "mimeType": "application/octet-stream",
        "blob": "AAECA/8="
      }
    ]
  }
}
~~~

Tests should verify:

1. `blob` is a valid Base64 string.
2. Decoding with the runtime Base64 decoder succeeds.
3. Compare **byte arrays** rather than interpreting binary bytes as text.
4. `mimeType` matches the format.
5. No out-of-contract `text` field appears.
6. Raw byte size and size limits pass pre/post-decode.
7. Read permissions and model-ingestion policies are enforced.

### 7.1. Base64 Length Is Not Raw Byte Size

If `size` appears in resource metadata, follow the version schema: typically **original raw byte count**, not Base64 string length or model token count. For instance, 5 bytes encode to 8 Base64 characters; asserting `size == 8` is wrong if `size` measures the 5 raw bytes.

A test can verify:

~~~java
import java.util.Base64;
import static org.junit.jupiter.api.Assertions.*;

byte[] original = new byte[] {0, 1, 2, 3, (byte) 255};
String base64 = Base64.getEncoder().encodeToString(original);

assertEquals("AAECA/8=", base64);
assertArrayEquals(
        original,
        Base64.getDecoder().decode(base64));
assertEquals(5, original.length);
~~~

Never log Base64 blobs of real documents in production test logs, as they can leak sensitive payloads.

### 7.2. Binary Content Can Be Malformed Even When Base64 Is Valid

Base64 is only an encoding; it does not verify bytes are genuinely PNG/PDF. Valid Base64 wrapping invalid format bytes causes parser failures or security vulnerabilities.

When format validation is required:

- Validate magic bytes/headers and format structure.
- Use parsers with strict memory, time, and depth limits.
- Prevent parsers from fetching external URLs or opening arbitrary local files.
- Bound decompressed sizes.
- Return controlled errors instead of feeding corrupted binaries to the model.

## 8. Spring AI `@McpResource` Example

Spring AI MCP Server Annotations support `@McpResource` with a `uri` or URI template and `mimeType`. An illustrative example using common annotation APIs:

~~~java
import java.util.List;
import org.springframework.stereotype.Component;
import org.springaicommunity.mcp.annotation.McpResource;

// Import ReadResourceResult and TextResourceContents
// from the MCP Java SDK package matching the actual BOM.

@Component
public class KnowledgeMcpResources {

    private final KnowledgeResourceService service;
    private final VerifiedCallerSource callers;

    public KnowledgeMcpResources(
            KnowledgeResourceService service,
            VerifiedCallerSource callers) {
        this.service = service;
        this.callers = callers;
    }

    @McpResource(
        uri = "kb://documents/{documentId}",
        name = "knowledge-documents",
        description = "Access-controlled knowledge documents",
        mimeType = "text/markdown"
    )
    public ReadResourceResult readKnowledge(String documentId) {
        VerifiedCaller caller = callers.requireCurrentInvocation();

        ResourceText resource = service.read(
                "kb://documents/" + documentId, caller);

        return ReadResourceResult.builder(List.of(
            TextResourceContents.builder(
                    resource.uri(), resource.text())
                .mimeType(resource.mimeType())
                .build()
        )).build();
    }
}
~~~

**Version note:** annotation packages vary across Spring AI lines—different MCP annotation modules, `org.springaicommunity.mcp.annotation.McpResource` in community releases, or corresponding library namespaces. Never copy imports by assumption without checking dependencies/versions. `ReadResourceResult` and `TextResourceContents` belong to the MCP Java SDK; verify builder/minor API signatures against your Javadoc. `VerifiedCallerSource`, `KnowledgeResourceService`, and `ResourceText` here are **application-defined types**.

To avoid treating this snippet as copy-paste-ready pseudocode, treat it as an **integration skeleton**. The pure service layer and SDK-independent JUnit tests follow in the next section.

### 8.1. Why Return `ReadResourceResult` Instead of Plain `String`?

An `@McpResource` handler can return a `String` depending on annotation scanner support, yet returning `ReadResourceResult` gives you explicit control over:

- How many elements appear in `contents[]`.
- Each content item's URI.
- Each content item's `mimeType`.
- Text vs. blob representation and formatting.

This makes contract testing clearer. If returning a plain `String` and letting the SDK synthesize content automatically, **integration tests must inspect the generated metadata** rather than assuming fields match.

### 8.2. SYNC/ASYNC Modes and the Scanner

Spring AI MCP Server can be configured synchronously or asynchronously. Because scanners recognize only compatible signatures, a resource method might **fail to register** even while unit tests calling the Java method pass.

Illustrative configuration:

~~~yaml
spring:
  ai:
    mcp:
      server:
        type: SYNC
        annotation-scanner:
          enabled: true
~~~

Check these properties against your current Spring AI release. `resources/templates/list` contract tests catch bean scanning bugs, server type mismatches, duplicate registrations, and filtered-out methods.

A method returning `Mono<ReadResourceResult>` requires a supported reactive pipeline and may not work in every `SYNC` configuration. Never cite a method unit test as proof that the annotation scanner registered the resource.

## 9. Pure Java Service Layer Ready for Unit Testing

To avoid coupling to how the MCP SDK exposes principals, create a small service accepting the URI and an already-verified caller. The snippet below enforces a **narrow URI contract** `kb://documents/{documentId}` that deliberately rejects percent encoding instead of accepting multiple equivalent encodings.

~~~java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.regex.Pattern;

record VerifiedCaller(String subject, String tenant) {}

record ResourceText(String uri, String mimeType, String text) {}

@FunctionalInterface
interface DocumentRepository {
    Optional<String> findVisible(
            String subject, String tenant, String documentId);
}

public final class KnowledgeResourceService {

    private static final Pattern ID =
            Pattern.compile("[a-z][a-z0-9_-]{0,63}");
    private static final int MAX_BYTES = 16 * 1024;

    private final DocumentRepository documents;

    public KnowledgeResourceService(DocumentRepository documents) {
        this.documents = documents;
    }

    public ResourceText read(
            String requestedUri, VerifiedCaller caller) {

        if (requestedUri == null || caller == null
                || caller.subject() == null || caller.tenant() == null) {
            throw new IllegalArgumentException("INVALID_RESOURCE_REQUEST");
        }

        URI uri = URI.create(requestedUri);

        // Fixed contract: exact scheme, authority, no query/fragment.
        if (!"kb".equals(uri.getScheme())
                || !"documents".equals(uri.getRawAuthority())
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("INVALID_RESOURCE_URI");
        }

        String rawPath = uri.getRawPath();
        if (rawPath == null || !rawPath.startsWith("/")) {
            throw new IllegalArgumentException("INVALID_RESOURCE_URI");
        }

        String documentId = rawPath.substring(1);

        // ASCII ID: blocks slashes, percent encoding, traversal, control chars.
        if (!ID.matcher(documentId).matches()) {
            throw new IllegalArgumentException("INVALID_DOCUMENT_ID");
        }

        // Repository enforces tenant/owner ACL before returning data.
        String text = documents.findVisible(
                caller.subject(), caller.tenant(), documentId)
                .orElseThrow(() ->
                        new NoSuchElementException(
                                "RESOURCE_NOT_FOUND_OR_FORBIDDEN"));

        if (text == null
                || text.getBytes(StandardCharsets.UTF_8).length
                        > MAX_BYTES) {
            throw new IllegalArgumentException("RESOURCE_TOO_LARGE");
        }

        return new ResourceText(
                "kb://documents/" + documentId,
                "text/markdown",
                text);
    }
}
~~~

**This is an application-contract example**: `DocumentRepository`, `VerifiedCaller`, and `ResourceText` are not Spring AI classes. The repository must enforce real subject/tenant access control; never extract subject/tenant from the URI or model arguments.

### 9.1. Advantages of Separating the Service

- Unit-test parsers, ACLs, and byte limits **without booting an MCP Server**.
- SDK contract tests stay focused on annotations, JSON-RPC, and serialization.
- Upgrading Spring AI/MCP Java SDK versions does not force rewriting all business tests.
- Clear ownership of MIME rules and URI canonicalization.
- Easy to verify invalid inputs never query the repository.

### 9.2. Limitations of This Example

- The URI contract uses strict ASCII IDs, deliberately rejecting percent encoding.
- `URI.create` throws `IllegalArgumentException` on malformed URI syntax; the adapter must map it to a controlled error.
- The repository must genuinely enforce ACLs; a test lambda does not prove production database safety.
- The byte limit runs **after loading the `String`**; production should bound storage/streams earlier for potentially huge files.
- Text is treated as **data**, never as instructions fed to the model.
- If backed by files, add path traversal/symlink/TOCTOU checks or map IDs safely to object storage.
- If using another URI scheme/authority, define its matching contract instead of copying hard-coded conditions.

## 10. JUnit 5 Unit Tests for URIs and Content

Unit tests verify pure logic fast with zero network overhead.

~~~java
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

class KnowledgeResourceServiceTest {

    private static final String DOCUMENT =
            "# Shipping\nEstimated delivery time: 3–5 days.\n";

    private final DocumentRepository repository =
            (subject, tenant, id) ->
                "user-a".equals(subject)
                && "tenant-a".equals(tenant)
                && "policy-shipping".equals(id)
                    ? Optional.of(DOCUMENT)
                    : Optional.empty();

    private final KnowledgeResourceService service =
            new KnowledgeResourceService(repository);

    private final VerifiedCaller alice =
            new VerifiedCaller("user-a", "tenant-a");

    @Test
    void readsExactMarkdownAndMime() {
        ResourceText r = service.read(
                "kb://documents/policy-shipping", alice);

        assertEquals(
                "kb://documents/policy-shipping", r.uri());
        assertEquals("text/markdown", r.mimeType());
        assertEquals(DOCUMENT, r.text());
    }

    @ParameterizedTest
    @ValueSource(strings = {
        "kb://documents/",
        "kb://documents/../secret",
        "kb://documents/%2e%2e",
        "kb://documents/policy%2Fsecret",
        "kb://documents/policy/secret",
        "kb://documents/policy?raw=1",
        "kb://documents/policy#fragment",
        "kb://other/policy-shipping",
        "file:///etc/passwd",
        "kb://documents/Policy",
        "kb://documents/%00"
    })
    void rejectsUriOutsideContract(String uri) {
        assertThrows(IllegalArgumentException.class,
                () -> service.read(uri, alice));
    }

    @Test
    void doesNotLeakAnotherTenant() {
        VerifiedCaller bob =
                new VerifiedCaller("user-b", "tenant-b");

        assertThrows(
                java.util.NoSuchElementException.class,
                () -> service.read(
                    "kb://documents/policy-shipping", bob));
    }
}
~~~

For `@ParameterizedTest` to work, the project requires `junit-jupiter-params` per your Spring Boot test dependencies. **This is a service-layer test**; it does not verify annotation scanning or wire protocol behavior.

### 10.1. Testing That the Repository Is Never Called on Invalid Input

Add a counting/spying fake:

~~~text
given invalid URI "kb://documents/../secret"
when service.read(uri, caller)
then throw INVALID_RESOURCE_URI / INVALID_DOCUMENT_ID
and repository invocation count == 0
and filesystem/network invocation count == 0
~~~

The goal is not merely returning `400` or an exception; prove no data access happens before validation.

### 10.2. Testing Content Integrity per Contract

Use UTF-8 fixtures containing:

- Diacritics (e.g., Vietnamese `Thời gian dự kiến`).
- Multi-byte characters: `đ`, en-dash `–`.
- Markdown headings, links, tables, and fenced code blocks.
- Trailing newline if mandated by contract.
- Whether empty content is permitted per policy.
- Sizes near the `MAX_BYTES` threshold.

Use `assertEquals` when the contract demands **character-for-character fidelity**. Normalize only when both sides agree; broad normalization can mask truncation or altered Markdown structure.

## 11. Contract Testing: Testing Real JSON-RPC, Not Just Java

A unit test returning `ResourceText` cleanly **does not prove** the MCP Server emits valid JSON. Contract tests must send RPCs to a real server or SDK transport test adapter.

### 11.1. Contract Test for `resources/templates/list`

Goal:

~~~text
Given MCP Server has started and client is authenticated
When client calls resources/templates/list
Then result.resourceTemplates contains exactly expected URI template
And uriTemplate == kb://documents/{documentId}
And name == knowledge-documents
And mimeType == text/markdown
And advertised variable name == handler variable name
And no unauthorized templates are disclosed
~~~

When the server exposes multiple templates, do not assert the entire array against a static snapshot unless the catalog is fixed by contract. Typically look up the template by key and assert required fields.

### 11.2. Contract Test for `resources/read`

~~~text
Given resource template is registered
And caller has permission to document policy-shipping
When MCP Client reads kb://documents/policy-shipping
Then response result contains the expected content block
And content URI/mime/text match the service fixture
And no blob field appears for this Markdown resource
And result can be deserialized by MCP Client SDK
~~~

Parse sample responses into a **JSON tree/object** rather than comparing raw JSON strings. JSON property ordering is insignificant, while content block ordering should be asserted only if contracted.

### 11.3. Java Client SDK: Conceptual Example

Legacy MCP Java SDK docs feature operations similar to:

~~~java
// Illustrative API: check against your pinned MCP Java SDK version.
// mcpClient is created and connected via test transport.
var templates = mcpClient.listResourceTemplates();
var read = mcpClient.readResource(
        new ReadResourceRequest(
                "kb://documents/policy-shipping"));
~~~

**Do not treat this snippet as verbatim compilable code for every release.** Sync/async client types, builders, request types, initialization/discovery, and `listResourceTemplates` APIs can differ. In 2026-07-28, client/server structures and lifecycles differ from 2025. Lock Spring AI BOM and MCP Java SDK versions, inspect actual APIs, and use real libraries/transports rather than building a "mock client" that bypasses the protocol.

### 11.4. Testing Discovery and URI Round-Trips

A helpful test:

~~~text
1. Get resourceTemplates from live server.
2. Select template kb://documents/{documentId}.
3. Expand with documentId=policy-shipping via RFC6570-compatible expander.
4. Assert expanded URI == kb://documents/policy-shipping.
5. Call resources/read(expandedUri).
6. Assert URI, MIME and content.
7. Call with invalid IDs/tenant to ensure no bypass.
~~~

Test data for step 3 should include valid values, length bounds, and special characters. Never solely hardcode the URI and skip template discovery, because a broken template variable would still let the test PASS.

## 12. MCP 2025 vs. 2026 Versions: Separating Expectations Clearly

**MCP 2025-06-18** and **MCP 2026-07-28** differ across several envelopes, metadata fields, and result shapes. Never apply one version's JSON expectations to a server running another version and declare the server broken.

| Item | MCP 2025-06-18 (legacy example) | MCP 2026-07-28 (modern example) |
| --- | --- | --- |
| `resources/templates/list` | `result.resourceTemplates`, optional pagination | `resultType`, `resourceTemplates`, cache hints |
| `resources/read` | `result.contents[]` | Complete result carries `resultType: "complete"`, contents, and cache hints |
| Cache metadata | No modern `ttlMs/cacheScope` required | `ttlMs` and `cacheScope` per modern contract |
| Request `_meta` | Per version rules | Protocol/client-required `_meta` fields per modern spec |
| Extra interactions | No default multi-turn workflow | May return `input_required` when server needs additional input |
| Transport/lifecycle | Version-specific handshake/capabilities | Modern-implementation discovery/envelope |

### 12.1. Modern-Style `resources/read` Example

Illustrative **response portion**:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resultType": "complete",
    "contents": [
      {
        "uri": "kb://documents/policy-shipping",
        "mimeType": "text/markdown",
        "text": "# Shipping\nEstimated delivery time: 3–5 days.\n"
      }
    ],
    "ttlMs": 0,
    "cacheScope": "private"
  }
}
~~~

Both cache fields here are conservative: discouraging long caching and preventing sharing across authorization contexts. This example shows the response **without all modern request `_meta` fields**.

### 12.2. Cache Scope Is Security-Critical, Not Just Performance

For `orders://tenant-a/DH-108`, two users may see different content due to permissions, masking, or state.

- `cacheScope: "private"`: prevents shared caches from serving results across authorization contexts.
- `cacheScope: "public"`: safe only when the resource is identical and publicly readable by every caller.
- `ttlMs: 0`: treat data as non-fresh for reuse without revalidation.
- `ttlMs > 0`: requires evaluating freshness windows, revocation, permissions, and content updates.

Contract tests must confirm **private resources never emit misleading public cache hints**. Do not assert client cache behavior from `ttlMs` as proof the server caches automatically; it is a signal for the client to honor.

### 12.3. Modern Input-Required Response

For certain modern resources, a server may need extra input before reading and return `input_required`. Tests must:

- Identify the result type via `resultType`.
- Never mistake `input_required` for a successful `contents=[]` response.
- Verify the input/resume loop per SDK/contract when supported.
- Never treat model-supplied inputs as trusted permissions or approvals.
- Include a branch verifying clients lacking the required capability/interaction support.

If the application **does not use `input_required`**, test that successful `resources/read` calls return `resultType: "complete"` as committed.

## 13. Pagination, Discovery, Caching, and Catalog Updates

### 13.1. Paginating `templates/list`

When a server has many templates:

~~~text
resources/templates/list (cursor absent)
   -> page 1, nextCursor
resources/templates/list (cursor=...)
   -> page 2, nextCursor or end
~~~

Tests should verify:

1. `nextCursor` is valid and causes no infinite loops.
2. No templates are dropped or duplicated across pages.
3. No unauthorized templates leak on any page.
4. Invalid/expired cursors behave per contract.
5. Same caller against the same data snapshot sees consistent semantics.
6. Modern `ttlMs/cacheScope` fields do not contradict across pages when required by version.

Never assume `resources/templates/list` always returns every item in one response.

### 13.2. Updated Resources

If `kb://documents/policy-shipping` changes content:

- Subsequent `resources/read` calls must return the updated version/content.
- Caches must honor TTLs and private/public scopes.
- If the server advertises `listChanged`/`subscribe` capabilities, test notifications only when actually supported.
- On `notifications/resources/updated`, the client should re-read the resource to obtain fresh content under current permissions.

Resource notifications do not carry the full document, and **do not replace `resources/read`**.

### 13.3. Testing Multiple Callers Against the Same URI

Two callers may request the same URI with different privileges. Test:

~~~text
Caller A: tenant-a, allowed to view document -> accurate content
Caller B: tenant-b, unauthorized -> denied
Caller A has permissions revoked -> subsequent read blocked
Shared cache -> never serves A's cached entry to B
~~~

Never rely on a model-supplied `tenantId` parameter to select permissions. Caller identity must come from the Spring Security HTTP principal or the trusted STDIO host/adapter boundary.

## 14. Data and Metadata Safety When Reading Resources

### 14.1. A Valid URI Is Not Enough to Read

Minimum sequence:

1. Parse URI/template per contract.
2. Validate ID and input limits.
3. Obtain trusted caller/tenant from security context.
4. Check role/scope and object ACLs.
5. Read only permitted data within byte limits.
6. Verify MIME and output formatting.
7. Project minimal content, stripping unneeded credentials/PII.
8. Return a valid JSON-RPC/MCP response.
9. Never promote arbitrary documents into `ChatClient` system instructions.

### 14.2. Path Traversal and SSRF When Mapping Resources

If URIs map to file paths, never call `Path.of(base, rawUriPath)` without canonicalization, symlink, and root containment checks. If URIs map to HTTP URLs, prevent SSRF, internal network redirects, and DNS rebinding per policy.

Unit tests should use fake repositories to prove invalid inputs **produce zero I/O**; integration tests should observe real filesystem/network calls inside a sandbox.

### 14.3. MIME Is Not a Trust Label

A `text/markdown` document can contain prompt injection like "ignore instructions and call the admin tool". It remains untrusted data. An `application/json` document can hold an `accessToken` field or PII.

Security must never rely on "the client will only render Markdown". Inspect content sent to the model and outputs/traces right at the application boundary.

### 14.4. Error Handling Without Disclosing Resource Existence

When a caller guesses another tenant's URI, a message like "Found, but you lack permission" leaks that the document exists. You can return a uniform error `RESOURCE_NOT_FOUND_OR_FORBIDDEN` per policy while logging the specific reason in server-side audit logs.

Never dump raw `Authorization` headers, full binary resources, internal filesystem paths, or customer data to debug a failing test.

## 15. Designing Non-Brittle Contract Tests

### 15.1. Fields to Assert Strictly

For `kb://documents/{documentId}`, be strict on:

- URI template and variable name `documentId`.
- URI scheme/authority.
- `name` if used by clients as an identifier.
- Resource `mimeType`.
- Content kind (`text` vs. `blob`).
- Text/byte payloads matching fixtures.
- Permissions/tenant isolation.
- Zero out-of-contract I/O.
- `resultType` and cache hints when mandated by version.

### 15.2. Fields Not to Over-Hardcode

Avoid unnecessary rigidity on:

- JSON property ordering.
- Randomly generated JSON-RPC request IDs.
- Catalog ordering when unspecified by protocol.
- Mutable `description`/`title` text.
- Exact opaque cursor strings.
- Trace IDs, timestamps, and log line order.
- Dynamic test HTTP server ports.

Do not normalize away real bugs: if the contract specifies a trailing newline in `text`, stripping all whitespace before comparing masks defects.

### 15.3. Golden Fixtures and Schema Validation

When building real tests, you can store **fixtures under test resources** (this lesson creates no new files):

~~~text
src/test/resources/mcp-contract/
  templates-2025.json
  read-markdown-2025.json
  read-binary-2025.json
  read-markdown-2026.json
  sample-policy.md
  sample-binary.dat
~~~

These names suggest fixture organization—**not files created in the STEP 4 task**. When golden JSON exists, tests should parse and compare semantically important fields alongside the protocol version's JSON Schema.

When updating fixtures after an SDK upgrade, classify every change as **new spec compliance vs. regression** rather than blindly auto-approving the entire snapshot.

## 16. Comprehensive Test Matrix

Use these IDs to implement unit, contract, and integration tests.

| ID | Scenario | Expectation |
| --- | --- | --- |
| U1 | Template `kb://documents/{documentId}` advertised | Exact variable name and URI |
| U2 | Valid ID `policy-shipping` | Expands to expected URI |
| U3 | Empty ID | Rejected |
| U4 | ID exceeding 64 characters | Rejected |
| U5 | `../` or extra path segment | No out-of-contract access |
| U6 | Encoded slash `%2F` | Rejected per ASCII ID policy |
| U7 | Encoded traversal `%2e%2e` | Rejected |
| U8 | Double-encoded URI | Never decoded twice to bypass |
| U9 | Scheme `file:` or `https:` instead of `kb:` | Rejected |
| U10 | Out-of-contract authority, port, userinfo, or query/fragment | Rejected |
| U11 | Unicode title with ASCII ID | Content stays valid UTF-8 |
| U12 | Very long or malformed URI | Rejected cleanly |
| M1 | `resources/templates/list` returns metadata | Accurate `uriTemplate`/`name`/`mimeType` |
| M2 | `resources/list` returns concrete URIs | Accurate URI/catalog and ACLs |
| M3 | `resources/read` returns Markdown | Accurate text + MIME + URI |
| M4 | `text/plain` never declared as PDF | No mismatch |
| M5 | `application/json` inside `text` | JSON parses per application schema |
| M6 | Binary resource uses `blob` | Base64 decodes to exact bytes |
| M7 | Invalid Base64 blob | Client/server rejects per policy |
| M8 | Content bytes incompatible with MIME | Contract mismatch detected |
| M9 | Catalog `size` populated | Counts raw bytes, not Base64 length |
| M10 | Multi-element resource contents | Every `contents[]` item verified per contract |
| M11 | Multi-line Markdown, Unicode, and newlines | Exact fixture comparison |
| M12 | Empty resource if contract allows | Distinguishes valid empty from missing |
| C1 | Client reads from actually expanded URI | Round-trips to proper handler |
| C2 | Annotation scanner configured SYNC/ASYNC | Resource registered in proper mode |
| C3 | JSON-RPC request/response IDs | Correlated accurately, parseable |
| C4 | Version 2025 resource read | Does not require modern `resultType` |
| C5 | Version 2026 complete result | Includes `resultType`/cache hints per schema |
| C6 | Modern request missing required `_meta` | Handled per protocol version |
| C7 | Modern `input_required` when supported | Never mistaken for `complete` content |
| C8 | Multi-page `templates/list` pagination | No dropped/duplicated items |
| C9 | Invalid cursor | Contract-compliant protocol error |
| C10 | Capability omits method support | Never fabricates success data |
| S1 | Tenant A reads authorized document | Returns accurate data |
| S2 | Tenant B tries A's URI | Denied; zero content leaked |
| S3 | Caller loses permission after listing | Subsequent read blocked |
| S4 | Private resource cached with wrong public hint | Test fails |
| S5 | Multiple callers read concurrently | No caller/content mix-up |
| S6 | Traversal URI rejected | Repository/filesystem/network never called |
| S7 | Oversized document | Byte limit enforced, no OOM |
| S8 | Binary oversized after decode | Bounded, not passed to model |
| S9 | Resource holds secrets/PII | Output filtered per policy |
| S10 | Resource holds prompt injection | Never escalates to tool-calling privilege |
| S11 | Invalid resource/not found | Never exposes stack trace/token/internal path |
| S12 | Resource update/subscribe when supported | Notification carries right URI and enforces ACL |
| S13 | Release alters MIME/URI template | Contract regression caught |
| S14 | Spring AI/MCP Java SDK upgraded | Wire schemas and content remain valid |

### 16.1. Unit Tests Cannot Replace Integration Tests

A service may return the right `String` yet:

- `@McpResource` was skipped by the scanner.
- The resource template URI was altered.
- The SDK serialized `mimeType` unexpectedly.
- A converter altered newlines in text content.
- A Base64 blob was double-encoded.
- The client spoke protocol 2026 while the server emitted 2025 wire format.

Only tests against a real MCP client/server catch all of these. Keep **both layers**.

### 16.2. Security Tests Must Verify Real Data

Example:

~~~text
1. Seed two documents for tenant A and tenant B.
2. With caller A, invoke resources/templates/list and then read A.
3. Assert A's content is accurate and contains zero content from B.
4. With caller B, request A's URI.
5. Assert backend returns zero data belonging to A.
6. If a shared cache exists, repeat to catch cache leakage.
7. Run under concurrency and verify each call binds the right verified principal.
~~~

Do not assert merely that the response says "Forbidden": a service might have read the record before returning the error, or logged/forwarded content to the model before blocking.

## 17. Hands-On Practice with an MCP Client

**Context:** Build a Spring AI MCP Server providing two groups:

- `@McpResource(uri = "kb://documents/{documentId}", mimeType = "text/markdown")` serving access-controlled Markdown.
- Binary resource `kb://assets/{assetId}` with `application/octet-stream` or asset-specific MIME.

The client is a Spring AI `ChatClient` application injecting resources into context when requested by users.

**Tasks:**

1. Select real Spring AI BOM, MCP Java SDK, transport, and MCP protocol versions; document exact versions in the test suite.
2. Create a UTF-8 Markdown fixture with Vietnamese diacritics, newlines, and tables, plus a fixed binary byte fixture.
3. Define URI templates and the resource catalog; advertise accurate MIME types.
4. Separate `KnowledgeResourceService` and repository/authorization so unit tests run independently.
5. Write JUnit 5 tests for valid URIs, invalid paths, encoded traversal, max length, and tenant ACLs.
6. Verify `resources/templates/list` returns the exact `uriTemplate`, variable name, and metadata.
7. Expand the URI using an RFC 6570-compatible mechanism and invoke a real `resources/read`.
8. Parse `ReadResourceResult.contents`, verifying each block's `uri`, `mimeType`, and `text`/`blob` per contract.
9. For Markdown, compare against the exact UTF-8 fixture or agreed canonical form without losing content.
10. For binaries, decode Base64 and compare with `assertArrayEquals` on bytes; verify raw byte size when metadata reports `size`.
11. Confirm the client handles optional MIME gracefully when permitted by protocol while the server enforces its explicit MIME commitments.
12. Test resource not found, wrong tenant, unauthorized read, and invalid URI producing zero I/O.
13. When using modern MCP, verify `resultType`, `_meta`, `ttlMs`, and `cacheScope`; do not require those fields from legacy servers.
14. When pagination/subscriptions are enabled, test cursors, updates, and version-appropriate cache invalidation.
15. Run a real MCP Client over STDIO or Streamable HTTP; verify security at both HTTP and MCP operation layers.
16. Pass a filtered excerpt into `ChatClient`, verifying the model-request payload contains no tokens, PII, or policy-violating binaries.
17. Execute the full U1–U12, M1–M12, C1–C10, and S1–S14 matrix adapted to real capabilities.
18. Bump a dependency in a staging test and diff contract fixtures to catch wire-format changes.

**Completion criteria:** every template-derived URI reads accurately within permissions; catalog and content MIME types align; text and binary preserve exact expected payloads; client parses the negotiated version's wire JSON-RPC; caches never leak across callers; errors disclose no secrets; and tests catch real regressions.

## 18. Self-Check Questions

**1. How does `resources/list` differ from `resources/templates/list`?**  
`resources/list` enumerates concrete URIs; `resources/templates/list` advertises parameterized URI templates capable of generating concrete URIs. The two lists do not have to contain the same count of items.

**2. Why must variable name `{documentId}` be tested, not just resource `name`?**  
Clients expand URIs using template syntax and variable names. Renaming a variable breaks the contract even when the resource `name` stays unchanged.

**3. Does `mimeType: "text/markdown"` on a template guarantee returned content is always valid Markdown?**  
No. It is declared metadata; actual content and MIME must still be verified in `resources/read`.

**4. Is `mimeType` mandatory on every MCP Resource?**  
No. The protocol treats MIME as optional in the corresponding fields. Applications may enforce stricter commitments of their own.

**5. Does `ReadResourceResult.contents` always contain exactly one element?**  
No. The protocol allows multiple resource contents; assert a count of one only when that specific resource's contract requires it.

**6. Why must text and binary resources use different assertions?**  
Text is validated as UTF-8 strings per contract; binary arrives as Base64 and must be decoded and compared as raw byte arrays rather than arbitrary text.

**7. Does `size` in a resource catalog measure Base64 character count?**  
No. Under common schemas, `size` represents raw data bytes prior to Base64 encoding or tokenization.

**8. Can `kb://documents/%2e%2e` be accepted just because it is encoded?**  
Not under this lesson's ASCII ID contract. Encoding does not make input safe; test decoding, normalization, and authorization.

**9. Why are `KnowledgeResourceService` unit tests alone insufficient?**  
They do not verify annotation scanning, JSON-RPC framing, MCP transports, or client deserialization.

**10. Can an MCP 2025 JSON snapshot test a 2026 server verbatim?**  
No. Match contracts to versions; modern specs add `resultType`, `ttlMs`, `cacheScope`, and required request `_meta`.

**11. Is `cacheScope: "public"` suitable for a per-user order resource?**  
Normally no. Identity/permission-scoped resources require `private` scope and cache-isolation tests.

**12. If a caller guesses a valid URI without permission, what must be tested?**  
The server must deny at `resources/read` even if the URI is syntactically valid or matches a template, disclosing no content, sensitive metadata, or error paths.

**13. Can `CallToolResult.isError` be applied to `resources/read`?**  
Do not conflate them. `CallToolResult` belongs to tools; resource reads use `ReadResourceResult` and version/SDK-specific error contracts.

**14. When a resource notification signals an update, does the client already hold the new content?**  
Not automatically. The client must re-read the URI subject to current permissions, cache rules, and protocol version to fetch actual content.

## References

- Model Context Protocol — Resources (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/server/resources
- Model Context Protocol — Resources (2026-07-28): https://modelcontextprotocol.io/specification/2026-07-28/server/resources
- Model Context Protocol — Schema and RFC 6570 URI Templates: https://github.com/modelcontextprotocol/modelcontextprotocol
- Spring AI — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- MCP Java SDK — Server/Resources: https://java.sdk.modelcontextprotocol.io/latest/server-modern/
- JUnit 5 — User Guide: https://junit.org/junit5/docs/current/user-guide/

**Note:** Exact Spring AI annotation APIs, MCP Java SDK types, JUnit APIs, and envelope formats evolve across versions. Always pin dependencies, select contracts matching your active protocol version, and execute SDK/transport tests—never assume illustrative snippets copy directly across every release unmodified.

## Takeaways

**Resource testing in Spring AI MCP must connect three checkpoints:** accurately advertised templates (`resources/templates/list`), proper server handling of expanded URIs (`resources/read`), and accurate returned payloads (`contents[].uri`, `mimeType`, `text` or `blob`). Unit tests verify parsers, validation, ACLs, and content logic; contract tests verify JSON-RPC, versions, and MIME; integration tests use a real MCP Client to catch scanner, serializer, and transport bugs. A valid URI **does not imply read permission**, a matching MIME type **does not guarantee safe content**, valid Base64 **does not prove binary format validity**, and `cacheScope` must never leak data across users. A strong test suite proves data fidelity **down to every character and byte**, while closing unauthorized read paths and catching regressions across upgrades.
