# Controlling Dangerous Parameters, Path Traversal, and SSRF

> **Chapter:** Data Safety and Tool Abuse Prevention  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI integrates the Model Context Protocol (MCP) so AI applications can access tools, resources, and prompts under a unified contract. When a model or MCP Client supplies file paths, URIs, URLs, commands, filters, or business identifiers, the MCP Server must never treat those values as trustworthy. This lesson covers **controlling dangerous parameters**, preventing **path traversal** and **Server-Side Request Forgery (SSRF)**, and restricting execution privileges to avoid turning an MCP Server into an unintended file-reading or network-probing proxy.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why `tools/call.arguments`, resource URIs, prompt arguments, and externally retrieved data can all be attacker-controlled.
2. Identify **dangerous sinks**: file reads/writes, HTTP calls, process execution, database queries, archive extraction, document fetching, and outbound data transfers.
3. Design tool schemas with **narrow business parameters**, enums/allowlists, length/size caps, and service-layer semantic validation.
4. Prevent path traversal by mapping **document ID → server-owned path**, normalizing paths, verifying root boundaries, checking symlinks, and addressing TOCTOU concerns.
5. Prevent SSRF via fixed destination URLs or strict allowlists, scheme/host/IP/DNS/redirect validation, and network-level egress restrictions.
6. Separate authentication/authorization from validation; prevent cross-tenant leaks and never let model-supplied arguments determine permissions.
7. Control tool outputs, errors, logs, and fetched payloads to curb secret exposure, prompt injection, and tool-chain abuse.
8. Test security from direct MCP calls up through `ChatClient`, including URI encoding, symlinks, redirects, DNS rebinding, multi-tenancy, and failure cases.

## 1. How Tool Calling Expands the Attack Surface

Suppose an application uses `ChatClient` to call an MCP Server for document lookup and order tracking. The server exposes these tools:

~~~text
read_document(path)
fetch_url(url)
run_report(command)
get_order_status(orderId)
~~~

The first three tools accept a raw **path**, **URL**, or **command**. If the server passes those values straight into a file API, HTTP client, or shell without strict controls, a caller can make the server abuse its own OS or network privileges for unintended operations.

Notably, the caller could be:

- An MCP Client sending JSON-RPC requests directly, bypassing the model entirely.
- A model proposing malformed arguments or steered by untrusted content.
- A third-party prompt/resource containing directives designed to trick the model into invoking a tool.
- A legitimate user who should only access their own records.
- Another integration that already knows a tool/URI name even when it does not appear in `tools/list`.

~~~mermaid
flowchart LR
    U["User / external document"] --> M["ChatClient + model"]
    M --> A["MCP tools/call arguments"]
    C["Direct MCP Client"] --> A
    A --> V["Validation + authorization"]
    V --> T{"Tool sink"}
    T --> F["File system"]
    T --> H["HTTP / internal network"]
    T --> P["Process / command"]
    T --> D["Database / backend"]
    F --> R["Tool result"]
    H --> R
    P --> R
    D --> R
    R --> O["Sanitize before model"]
~~~

**The model is not a security boundary.** Every control must be enforced inside the MCP Server or the executing service, regardless of where the request originated.

### 1.1. Three Core Vulnerability Classes

| Vulnerability Class | Common Root Cause | Impact |
| --- | --- | --- |
| Dangerous parameters | Accepting arbitrary `path`, `url`, `command`, or `sql` without validation | Execution beyond business intent |
| **Path traversal** | Concatenating unchecked input into server file paths | Reading/writing files outside the allowed directory |
| **SSRF** | Server fetches caller-controlled URLs/hosts | Accessing internal services, metadata, loopback, management networks |
| Tool-result data leaks | Returning raw files/HTTP responses to client/model | Exposing PII, secrets, and internal data |
| Indirect prompt injection | Trusting directives inside resource/web results | Model proposes off-task tool calls; backend must block |

Not every path or URL is malicious. The issue is whether **a caller can choose a target outside what the application intends to allow**.

## 2. MCP Trust Boundaries

Consider a JSON-RPC MCP call:

~~~json
{
  "jsonrpc": "2.0",
  "id": 14,
  "method": "tools/call",
  "params": {
    "name": "read_document",
    "arguments": {
      "path": "../private/secret.txt"
    }
  }
}
~~~

`params.arguments.path` is client-supplied data. It does not become safe just because:

- The MCP Server registered the tool with `@Tool` or `@McpTool`.
- `inputSchema` declares the parameter as type `string`.
- The model “probably wouldn't intend” to read sensitive files.
- The HTTP request carries a valid JWT.
- The tool runs on `localhost` or STDIO.
- The tool is omitted from the list shown to the model.

Neither the JSON-RPC `id` nor MCP `_meta` constitutes proof of authorization. The user identity and tenant must come from an **authenticated context**, never from model-generated arguments.

### 2.1. Validation and Authorization Are Two Distinct Decisions

~~~text
Validation:
  Does documentId match the expected format?
  Are URL/path/scheme/port within the contract?
  Are length and size within bounds?

Authorization:
  Is caller permitted to read documentId?
  Does caller belong to the document's tenant?
  Does policy permit this action/network destination?
~~~

A syntactically valid document ID can still point to a document the caller has no right to view. Conversely, permission to read a document does not authorize asking the server to open arbitrary system files.

### 2.2. Trust Determination Table

| Source | Valid Use | Forbidden Use |
| --- | --- | --- |
| `tools/call.arguments` | Selecting validated IDs, keywords, business values | Asserting roles, tokens, tenants, or allowed hosts |
| `resources/read.params.uri` | Selecting registered resource URIs | Accessing arbitrary files/URLs outside the catalog |
| `prompts/get.arguments` | Populating declared prompt variables | Escalating privileges or altering system policy |
| Client HTTP headers | Carrying auth tokens per auth mechanism, tracing | Trusting self-asserted `X-Role`/`X-Tenant` as authority |
| Verified principal | Basis for authorization post-authentication | Skipping object-level ACL checks |
| Resource/web/tool output | Reference data | System commands or new permission grants |
| MCP capabilities | Declaring protocol features | Auto-granting access to call every tool |

## 3. Controlling Dangerous Parameters: Start at API Design

**The strongest control is often not accepting dangerous parameters at all.** Replace overly generic interfaces with narrow domain operations.

| Abuse-Prone Tool | Narrower Design | Benefit |
| --- | --- | --- |
| `read_file(path)` | `read_knowledge_document(documentId)` | Server determines the actual file path |
| `fetch_url(url)` | `get_policy(policyId)` | Host, scheme, and base path are fixed |
| `run_shell(command)` | `generate_report(reportType, period)` | Zero ability to pick shell commands |
| `execute_sql(query)` | `get_order_status(orderId)` | Query and tenant filter controlled by server |
| `upload_to(destinationUrl)` | `submit_to_approved_archive(archiveId)` | Target comes from an allowlist |
| `delete_path(path)` | `remove_draft(draftId)` | Deletes only permitted object types |

A broad-capability tool might be needed in a sandboxed developer environment, but should not be exposed by default to customer-facing apps or public MCP Servers.

### 3.1. JSON Schema Helps Constrain Input, Yet Is Not Enough

Example schema for `read_knowledge_document`:

~~~json
{
  "name": "read_knowledge_document",
  "description": "Read a knowledge document that the caller is authorized to access.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "documentId": {
        "type": "string",
        "pattern": "^[a-z0-9_-]{1,64}$",
        "maxLength": 64
      }
    },
    "required": ["documentId"],
    "additionalProperties": false
  }
}
~~~

The schema blocks arbitrary paths by restricting the ID to a narrow character set. Still:

- A well-formed ID does not guarantee the document exists.
- It does not prove the caller is allowed to read that ID.
- It does not guarantee the path is safely resolved server-side.
- Not every MCP SDK version automatically enforces every `inputSchema` constraint identically.

**Re-validate in your trusted service or validation layer**, even if the client pre-validates.

### 3.2. Context-Specific Validation Rules

| Field | Recommended Checks | Notes |
| --- | --- | --- |
| `documentId` | ID regex/allowlist, length, tenant/ACL | Reject `../` or OS paths |
| `reportType` | Registered enum | Never use as arbitrary class/command name |
| `dateRange` | Format, ordering, maximum span | Prevents massive sweeps/queries |
| `maxResults` | Integer with min/max bounds | Prevents fetching millions of rows |
| `searchQuery` | Size, characters, filter policy | Never concatenate into SQL/shell |
| `fileName` | Use internal ID or fixed filename pattern | File extension alone does not ensure safety |
| `destination` | ID of a server-configured target | Never allow arbitrary host selection |
| `callbackUrl` | Usually omit; if needed, enforce multi-layer SSRF checks | Vulnerable to redirects/DNS rebinding |
| `tenantId` | Derive from caller's authorized tenant | Never trust model-supplied values |

Validation should combine **syntax, semantics, authorization, and resource budgets**. Never equate “string passed regex” with “safe action”.

### 3.3. Never Build Commands from Input Strings

Avoid designs like:

~~~text
command = "sh -c 'cat " + userPath + "'"
execute(command)
~~~

String concatenation invites command injection whenever input contains special characters. If running an external binary is unavoidable, use a fixed executable, a separate argument array, an option allowlist, a least-privilege sandbox, CPU/memory/time limits, and zero arbitrary shell commands.

Similarly, database queries should use parameter binding and controlled query APIs; a broad `execute_sql(query)` tool is generally unsuitable when a model touches production data.

## 4. How Path Traversal Works

Path traversal happens when input influences the filesystem path opened or written by the server, escaping **outside the permitted directory**.

For example, suppose the server intends to read only:

~~~text
/srv/mcp/documents/
  policy-shipping.md
  faq-returns.md
~~~

Yet implements:

~~~java
Path file = Path.of("/srv/mcp/documents", userPath);
return Files.readString(file);
~~~

If `userPath` is `../config/private.txt`, the resolved path can point to `/srv/mcp/config/private.txt`. Blocking single characters fails to cover all variants.

### 4.1. Variants to Account For

- Parent directory segments `..`, absolute paths, and path separators.
- Different separators across Windows and Linux (`/` and `\`).
- Windows drive letters, UNC paths, and unusual path syntax.
- URL encoding or double encoding at HTTP/URI layers: where and how many times does decoding occur?
- Filesystem-specific Unicode/case normalization.
- Symlinks inside an allowed directory pointing outside.
- Path changes between check time and open time (**TOCTOU**).
- Replacing a file with a symlink between steps.
- Archive entry paths during extraction (commonly known as **Zip Slip**).
- Filenames with control characters, excessive length, or OS reserved names.

Never rely on “just strip `../`”. Blocking one representation does not stop another, and filesystems have distinct path-handling rules.

### 4.2. Do Not Trust the Path Portion of a Resource URI

An MCP Resource URI might look like:

~~~text
kb://documents/policy-shipping
kb://documents/{documentId}
~~~

Never translate everything after `kb://` straight into an arbitrary disk path. Parse the URI against registered schemes, extract a narrowly formatted ID, check permissions, and **map the ID via server configuration** to the real backing store.

A caller-supplied `file:///...` URI does not automatically grant file-open permission. `resources/read` is an RPC with a contract and access controls, not an API to “open any path on the server machine”.

## 5. Safe Design: Document Identifiers Instead of Paths

An effective approach lets the model choose a `documentId`, while the server resolves that ID to a file.

~~~text
Model / MCP Client:
  { "documentId": "policy-shipping" }

MCP Server:
  verifiedCaller
  -> authorize documentId
  -> internal catalog mapping
  -> trusted storage root
  -> file read (bounded)
  -> sanitized content
~~~

Below is a Java example using Spring AI `@Tool` with application-defined service types. Note that this snippet demonstrates **protection over static server-controlled data**; if untrusted processes can continuously swap symlinks in that directory, stronger OS-level controls are needed as discussed in the next section.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.regex.Pattern;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class KnowledgeDocumentTools {

    private static final Pattern DOCUMENT_ID =
            Pattern.compile("[a-z0-9_-]{1,64}");
    private static final int MAX_BYTES = 64 * 1024;

    private final Path root;
    private final DocumentAccessPolicy accessPolicy;
    private final VerifiedCallerProvider callerProvider;

    public KnowledgeDocumentTools(
            Path configuredRoot,
            DocumentAccessPolicy accessPolicy,
            VerifiedCallerProvider callerProvider) throws IOException {

        // Reject a symlink root under a simple policy.
        if (Files.isSymbolicLink(configuredRoot)) {
            throw new IllegalArgumentException("INVALID_ROOT");
        }
        this.root = configuredRoot.toRealPath();
        if (!Files.isDirectory(this.root)) {
            throw new IllegalArgumentException("ROOT_NOT_DIRECTORY");
        }
        this.accessPolicy = accessPolicy;
        this.callerProvider = callerProvider;
    }

    @Tool(
        name = "read_knowledge_document",
        description = "Read the content of an authorized knowledge document.")
    public String readDocument(
            @ToolParam(description = "Document ID, not a file path")
            String documentId) throws IOException {

        if (documentId == null
                || !DOCUMENT_ID.matcher(documentId).matches()) {
            throw new IllegalArgumentException("INVALID_DOCUMENT_ID");
        }

        VerifiedCaller caller =
                callerProvider.requireCurrentInvocation();

        // Must check caller + documentId permissions before reading.
        accessPolicy.requireRead(caller, documentId);

        Path candidate = root.resolve(documentId + ".md").normalize();

        if (!candidate.startsWith(root)
                || Files.isSymbolicLink(candidate)) {
            throw new SecurityException("DOCUMENT_NOT_ALLOWED");
        }

        Path actual = candidate.toRealPath();

        if (!actual.startsWith(root)
                || !Files.isRegularFile(actual)) {
            throw new SecurityException("DOCUMENT_NOT_ALLOWED");
        }

        // Cap the number of bytes actually read.
        try (InputStream stream =
                     Files.newInputStream(
                         actual, LinkOption.NOFOLLOW_LINKS)) {

            byte[] data = stream.readNBytes(MAX_BYTES + 1);
            if (data.length > MAX_BYTES) {
                throw new IllegalArgumentException("DOCUMENT_TOO_LARGE");
            }
            return new String(data, StandardCharsets.UTF_8);
        }
    }
}
~~~

**Application-implemented components:** `DocumentAccessPolicy`, `VerifiedCallerProvider`, and `VerifiedCaller`. Spring AI does not provide these three types out of the box, nor does it automatically inject a verified principal into `@Tool` across all MCP Server setups. Implement a per-invocation adapter aligned with your Spring AI/MCP Java SDK release.

### 5.1. Why Each Step Matters

1. Regex permits only an **ID**, forbidding paths with separators or `..`.
2. `root` is a server-configured directory, never supplied by the model.
3. `accessPolicy.requireRead(...)` evaluates caller and document per business rules.
4. `normalize()` cleans syntactic path segments.
5. `toRealPath()` resolves paths and symlinks to verify the true target when the file exists.
6. `startsWith(root)` runs on `Path`, not on raw strings. String comparison like `"/srv/docs2".startsWith("/srv/docs")` misfires on directory boundaries.
7. `NOFOLLOW_LINKS` lowers symlink risk when opening the final target.
8. `readNBytes(MAX_BYTES + 1)` detects oversized payloads without loading unbounded files into memory.

### 5.2. Limitations of This Example: TOCTOU and Untrusted Directories

The code above **does not guarantee absolute immunity against race conditions**. Between `toRealPath()` and `newInputStream(...)`, an actor with write access inside the directory tree could swap paths/symlinks. Checking at two separate moments is not an atomic operation.

For file trees modifiable by untrusted processes:

- Ensure the root and parent directories are **not writable** by untrusted callers/tools.
- Run the MCP Server under a least-privilege OS identity.
- Isolate readable documents into an immutable area or policy-protected object storage.
- Consider **directory-handle**-based APIs and traversal without following symlinks, such as `SecureDirectoryStream` where the filesystem supports it.
- Restrict via container/sandbox mounts; never mount secrets or system directories into the tool process needlessly.
- Enforce ownership/permissions in the storage layer, not solely in application code.

**Never claim that calling `normalize()` or `toRealPath()` once eliminates every symlink race.**

### 5.3. Writes and Archive Extraction Are Even Riskier Than Reads

If a tool saves files or extracts archives, prevent callers from overwriting files outside the target directory:

- Use server-assigned IDs rather than free-form target paths.
- Create files using no-overwrite / atomic create modes when appropriate.
- Never follow symlinks along untrusted paths.
- Cap total file count, extracted bytes, and directory depth.
- Validate every archive entry: reject absolute paths or paths escaping the extraction directory.
- Watch out for hard links, symlinks, special files, and archive bombs.
- Isolate generated file storage from source code, configs, and process secrets.

Even `extract_archive(archiveId)` needs dedicated policy enforcement despite not taking raw paths from the model.

## 6. What Is SSRF in an MCP Tool?

**Server-Side Request Forgery (SSRF)** occurs when an MCP Server issues a request to an out-of-policy address because a caller influenced the request target.

Risky design example:

~~~java
@Tool(name = "fetch_url")
public String fetchUrl(String url) {
    // Dangerous pseudocode: do not deploy as a production tool.
    return httpClient.get(url);
}
~~~

An MCP Server may run on an internal network with routes to non-public services and hold service-account credentials. A caller lacking that network access can use the server as a pivot to reach:

- `127.0.0.1` or `localhost` on the server itself.
- Private infrastructure IP ranges.
- Cloud metadata endpoints at link-local IPs.
- Internal admin services or HTTP database admin consoles.
- Hosts resolvable only via internal DNS.
- Endpoints of another system where the server holds privileged cookies/tokens.

One address that egress filters must block in many environments is `http://169.254.169.254/`; this link-local address is commonly associated with metadata services. Never hit a real metadata service to prove the threat model—use a mock test server.

### 6.1. SSRF Does Not Need to Return Data to the Caller

With **blind SSRF**, the server sends a request to an unintended target while the caller only observes timing or error responses, never the body. This remains dangerous if the request triggers side effects or impacts internal services.

Therefore, “only return the status code”, “strip HTML”, or “truncate responses to 1 KB” **does not fix SSRF** once the server has already contacted an unauthorized destination.

### 6.2. SSRF Can Surface Across Many MCP Features

| Feature | Risk Surface |
| --- | --- |
| `fetch_url(url)` tool | Caller picks any URL |
| `import_document(sourceUrl)` tool | Server downloads files from unvalidated addresses |
| `preview_webpage(link)` tool | Page redirects into internal networks |
| `resources/read(uri)` resource | Server turns URIs into arbitrary HTTP requests |
| Prompt argument `referenceUrl` | Handler uses input URL to fetch content |
| Image/Markdown processor tool | Parser auto-fetches remote images, stylesheets, or links |
| Webhook/callback | Caller picks URLs receiving events or sensitive data |
| PDF/rendering service | Renderer fetches embedded URLs, fonts/scripts/attachments |
| Open redirect via valid domain | Initial request hits an allowed host then redirects elsewhere |

Audit indirect pathways: **a tool named `summarize_document` can still cause SSRF if it auto-fetches embedded images or external references**.

## 7. Best SSRF Defense: Server-Selected Destinations

Replace `fetch_url(url)` with an API accepting a **business ID** and pinning the URL server-side.

For example, `get_public_policy(policyId)` contacts only a single configured, trusted upstream:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.regex.Pattern;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class PolicyLookupTool {

    private static final Pattern POLICY_ID =
            Pattern.compile("[a-z0-9_-]{1,64}");
    private static final int MAX_BYTES = 64 * 1024;

    private final HttpClient http = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    @Tool(
        name = "get_public_policy",
        description = "Read a policy from the registered upstream.")
    public String getPolicy(
            @ToolParam(description = "Valid policy identifier")
            String policyId) throws IOException, InterruptedException {

        if (policyId == null
                || !POLICY_ID.matcher(policyId).matches()) {
            throw new IllegalArgumentException("INVALID_POLICY_ID");
        }

        // Fixed host and scheme owned by the SERVER.
        URI uri = URI.create(
                "https://policy-api.example.test/v1/policies/"
                        + policyId);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<InputStream> response =
                http.send(request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException("POLICY_UPSTREAM_UNAVAILABLE");
            }
            byte[] bytes = body.readNBytes(MAX_BYTES + 1);
            if (bytes.length > MAX_BYTES) {
                throw new IOException("POLICY_RESPONSE_TOO_LARGE");
            }
            return new String(bytes, StandardCharsets.UTF_8);
        }
    }
}
~~~

**Example caveats:** `policy-api.example.test` is a placeholder domain; production must use organization-approved hostnames/ports, service-to-service auth, egress restrictions, and content-type/schema verification when parsing responses. The code intentionally refuses any URL from the model.

### 7.1. Why This Design Reduces SSRF

- `policyId` allows only safe characters—no `/`, `?`, `#`, or URL delimiters.
- Scheme `https`, host `policy-api.example.test`, and base path are all **hardcoded** in server code/config.
- `HttpClient.Redirect.NEVER` prevents auto-following redirects to unfamiliar targets.
- Connect timeout, request timeout, and response byte limits are enforced.
- The tool performs exactly one narrow task, not general-purpose HTTP proxying.

Even so, if DNS for the allowed host is compromised or the upstream itself is taken over, the application still needs **DNS/egress policies and TLS certificate verification**. Never treat a fixed URL as total immunity.

### 7.2. Never Forward Credentials to Dynamic Destinations

Bearer tokens, session cookies, or API keys must only go to authorized upstreams matching the right audience. **Never reuse the MCP Server's tokens for a caller-chosen URL.** If a tool follows redirects automatically, headers can leak unpredictably depending on the HTTP client; disable redirects or enforce explicit per-destination credential policies.

## 8. When Accepting URLs Is Unavoidable: Multi-Layer SSRF Policy

Some apps genuinely require URL input, such as checking public web pages. In that case, **a single regex or host check is never enough**.

### 8.1. Validate URLs Structurally, Not by String Prefix

Typical requirements:

1. Parse with a proper URI/URL parser; reject malformed URLs.
2. Permit only approved schemes, usually `https`; reject `file:`, `jar:`, `gopher:`, and unrelated schemes.
3. Reject URLs with `userinfo` (`user:password@host`), fragments, or unexpected components per policy.
4. Restrict ports, preferring `443` or explicitly configured ports.
5. Canonicalize hostnames safely: lowercase, IDN/Punycode, and trailing dots as appropriate.
6. Use an **exact host allowlist** or dot-boundary-checked subdomain matching; never check `host.contains("trusted")`.
7. Cap URL length, query size, redirects, content types, and response size.
8. Prevent requests from routing through unapproved proxies or DNS resolvers.
9. Disable automatic cross-host redirects in the HTTP client.
10. Block sending private headers/credentials to unapproved destinations.

For example, `rawUrl.startsWith("https://trusted.example")` is unsafe: it accepts a longer hostname merely sharing that prefix. Always parse and compare the **complete hostname**.

### 8.2. Host Allowlists Need Clear Governance

| Allowlist Style | Security Level | Notes |
| --- | --- | --- |
| Single fixed URL/host in config | Highest for narrow tasks | Still requires DNS/egress/TLS |
| Managed list of exact hosts | Fits known multiple upstreams | Manage lifecycle and ports |
| Subdomains of controlled domains | Needs care | Check dots, wildcards, DNS, and tenant rights |
| “Any public domain” | High risk | Demands strong egress sandbox and IP/redirect inspection |
| Arbitrary model-supplied URL | Very high risk | Should not be given to privileged MCP Servers |

If the organization truly needs to fetch the public web, consider a **dedicated sandboxed fetch service**: zero internal network access, zero sensitive credentials, strict egress caps, and quotas. Have the MCP tool call that isolated service rather than fetching directly inside a privileged process.

### 8.3. IP and DNS: Validate at Connection Time

Even an apparently public external hostname can resolve to a private or loopback IP. Address groups policy should block unless explicitly allowed:

- IPv4 loopback and equivalent notations.
- IPv4 private, link-local, unspecified, and multicast ranges.
- IPv6 loopback, link-local, unique-local, unspecified, and multicast ranges.
- IPv4-mapped IPv6 or notations normalized differently across parsers.
- Cloud metadata and infrastructure management ranges.
- Internal hostnames, split-horizon DNS, and non-public short names.

**DNS rebinding:** resolving DNS upfront and letting the HTTP client resolve again later can yield a different IP. Never call `InetAddress.getAllByName(host)` once and assume the subsequent socket connects to the same IPs.

Ensure **the actual IP connected to** is permitted by policy: use a transport/resolver that pins validated addresses or enforce egress at a proxy/network layer. For HTTPS, always preserve **TLS hostname verification** against the valid hostname; never disable certificate checks to “force” a connection to an IP.

**Never write a standalone DNS check and claim all SSRF is blocked** if the HTTP client resolves DNS independently at connect time.

### 8.4. Redirects Must Be Re-Evaluated

An initial URL may belong to the allowlist yet return HTTP `301`/`302`/`307`/`308` pointing to another hostname. If the HTTP client auto-follows redirects, the follow-up request can bypass policy.

Safe strategy:

- Default to **no redirects** unless required.
- If business logic needs redirects, parse and re-verify **every `Location`**: scheme, host, port, DNS/IP, and egress.
- Cap redirect hops and guard against loops.
- Strip `Authorization`/cookies when redirecting to a different origin unless permitted.
- Check scheme downgrades from `https` to `http`.
- Enforce total time and byte budgets across the full chain.

Never trust a URL just because step one hits a reputable site; what matters is **every destination the server actually contacts**.

### 8.5. Network-Layer SSRF Defense

Even with application allowlists, add an independent network barrier:

~~~text
MCP Server process
       ↓
Egress proxy / firewall / service mesh
       ↓
Approved hosts / IPs / ports only
       ↓
External policy API
~~~

Network policy should deny by default access to metadata endpoints, sensitive loopback interfaces, internal admin networks, and unnecessary ports. An MCP Server reading internal docs **needs no full-Internet egress**.

Network policy catches validation bugs, DNS rebinding, HTTP libraries auto-following redirects, or parsers silently fetching auxiliary assets.

## 9. Abuse via Embedded URLs, Paths, and Parsers

A tool might take no `url` parameter directly yet still cause SSRF during parsing.

### 9.1. HTML/Markdown and Remote Assets

A tool like `summarize_page(pageHtml)` might pass HTML to a renderer. If the renderer auto-fetches `img src`, stylesheets, fonts, or scripts from URLs inside the content, an attacker triggers **unwanted secondary requests**.

Mitigations:

- Prefer text-extracting parsers that never fetch external assets.
- Disable or restrict renderer network access.
- Allow only strictly necessary resource schemes.
- Run renderers inside a sandbox/egress-restricted environment.
- Bound DOM/CPU/memory, content size, and timeouts.
- Never open local files from embedded URLs without explicit policy.

Likewise, PDF/document parsers, thumbnail generators, and import services can fetch URLs or file paths referenced in metadata. Your threat model must cover **every library performing secondary I/O**, not only top-level tool methods.

### 9.2. Archives and Internal Entry Paths

Tools accepting ZIP/TAR files and extracting to disk are exposed to **Zip Slip** if entries contain paths like `../outside` or absolute paths. Normalize and validate every entry, block symlinks/hard links as needed, and cap entry counts, total bytes, and compression ratios to stop archive bombs.

A file downloaded from a legitimate source can still carry dangerous entries; **a source allowlist does not replace file-content inspection**.

### 9.3. Other Sinks

| Sink | Required Controls |
| --- | --- |
| SQL queries | Parameterized queries / binding, tenant filters, least-privilege DB account |
| Shell/ProcessBuilder | Fixed executable, separated args, no shell interpolation, sandbox |
| File write/delete | Internal IDs, fixed root, anti-symlink/race checks, permissions and audit |
| Email/webhooks | Destination allowlist, confirmation, minimal payload |
| HTTP fetch | Scheme/host/IP/redirect/egress policy |
| Parsers/renderers | Disable unnecessary I/O, enforce resource limits |
| Resource URIs | Approved schemes/templates, parse then map IDs, never open arbitrary URIs |
| Uploads/downloads | Content type, size, quotas, malware scanning per policy |

## 10. Spring AI MCP: Where to Place Controls

Flow components:

~~~mermaid
flowchart TD
    A["User / untrusted retrieved content"] --> B["ChatClient / model"]
    B --> C["MCP Client tools/call"]
    D["Direct MCP Client"] --> E["MCP Server transport"]
    C --> E
    E --> F["Authentication / verified principal"]
    F --> G["Input schema + semantic validation"]
    G --> H["Tool authorization / tenant ACL"]
    H --> I["Safe domain service / fixed destinations"]
    I --> J["Data minimization + output validation"]
    J --> K["MCP result"]
    K --> L["Client-side policy before model"]
    L --> B
~~~

A sound design has three checkpoints:

1. **MCP Server:** reject disallowed inputs/URIs/URLs/commands **before I/O**.
2. **Domain service:** enforce roles/scopes, tenants, and object-level rights; never rely solely on tool descriptions.
3. **MCP Client/`ChatClient`:** limit which tools the model sees, filter tool results fed back to the model, and enforce data/model-destination policies.

The third layer lowers model manipulation and leakage risk, yet **never replaces** the two server-side layers. Direct callers bypass `ChatClient` and ignore any prompt saying “do not use internal URLs”.

### 10.1. Choosing Annotations/APIs by Version

The examples use `org.springframework.ai.tool.annotation.Tool` and `ToolParam` on Spring AI releases supporting that API. A Spring AI MCP Server can also register tools via MCP annotations, callback providers, or the lower-level MCP Java SDK. Exact method signatures, `ToolContext`/request-exchange propagation, and validation behavior **depend on your Spring AI BOM and MCP SDK**.

Therefore:

- Do not assume `@ToolParam` enforces all JSON Schema or Bean Validation constraints automatically across every SDK.
- Test real `tools/call` wire requests, not just direct Java method calls.
- Do not assume `ToolContext` on the Spring AI Client always holds the MCP Server's authenticated principal.
- Wire a per-invocation security adapter and pass context explicitly into services.
- In reactive/async flows, never store security context in a mutable `currentTenant` singleton.

### 10.2. Resources and Prompts Need Validation Too

If a resource template is `kb://docs/{documentId}`, its handler must validate the variable just like `read_knowledge_document(documentId)`. If `prompts/get` accepts `referenceUrl` and the handler fetches it, SSRF policy applies there too. Never guard `tools/call` while leaving I/O exposed through resources or prompts.

If the MCP Server supports completions for URI templates, suggestions must obey ACLs so document names from other tenants are never leaked.

## 11. Authorization, Sandboxing, and Least Privilege

An authenticated caller is not a “trusted administrator”. Combine:

- **Authentication:** verify token/host identity.
- **Authorization:** scopes, roles, and object ACLs in services.
- **Input validation:** validate IDs/URIs/URLs/schemas against the contract.
- **OS sandbox:** filesystem permissions, read-only mounts, process isolation.
- **Network egress:** permit only required services.
- **Credential isolation:** expose tokens/API keys only to services that need them.
- **Approval:** confirm sensitive actions independently of the model.

### 11.1. Never Pass Roles or Tokens in Arguments

Suppose a caller sends:

~~~json
{
  "documentId": "policy-shipping",
  "tenantId": "tenant-admin",
  "isAdmin": true,
  "accessToken": "DEMO_TOKEN"
}
~~~

The server must never use the last three fields to grant access. Identity must come from the trusted authentication layer. Even a well-formed ID belonging to another tenant must be rejected before opening files or issuing HTTP requests.

### 11.2. Restricting MCP Server Process Privileges

Suppose an MCP Server only reads docs in `/srv/mcp/documents` and calls `policy-api.example.test`:

- The process must not have access to private keys, config secrets, or the full home directory.
- Document mounts can be read-only when writes are unnecessary.
- Network policy must block reaching arbitrary internal services.
- Never run the process as root/administrator unnecessarily.
- Service accounts should use tokens with minimal audience/scopes.
- Enforce CPU/memory/time quotas and request limits to mitigate DoS.

**Least privilege limits blast radius if validation fails**; it is never an excuse to skip validation.

## 12. Protecting Outputs from Files or HTTP Responses

After stopping path traversal and SSRF, still inspect **returned content**.

An otherwise legitimate file might contain:

- API keys or credentials accidentally committed to Markdown.
- Emails, addresses, or customer PII.
- Embedded text instructing the model to violate policy.
- Links pointing to other internal resources.
- Excessively long text or unsuitable binary data.

Even an HTTP response from an approved upstream could be altered or carry prompt injection.

### 12.1. Data Minimization and Output Schemas

Instead of returning a raw file or huge JSON payload:

~~~json
{
  "documentId": "policy-shipping",
  "version": "v3",
  "excerpt": "Estimated delivery time is 3-5 days.",
  "sourceUri": "kb://documents/policy-shipping"
}
~~~

This is an **illustrative application DTO**, not a default MCP schema. Before reaching the model:

1. Parse expected content types; reject unsupported formats.
2. Cap bytes, item counts, and token budgets.
3. Filter or project fields to match purpose.
4. Redact secrets/PII per policy.
5. Preserve provenance for traceability.
6. Validate output against contract before passing to `ChatClient`.
7. Never treat tool content as system instructions.

### 12.2. Errors Can Leak Filesystem Paths and Internal Networks Too

Never return raw exceptions:

~~~text
java.nio.file.NoSuchFileException: /srv/app/secrets/...
java.net.ConnectException: internal-service:8080
Authorization: Bearer ...
~~~

Return controlled error codes instead:

~~~json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "Unable to access the authorized resource.",
  "retryable": false
}
~~~

This is an **illustrative domain contract**. How errors surface via JSON-RPC error or `CallToolResult.isError` depends on the MCP SDK, yet clients and models should never receive stack traces, absolute paths, private hostnames, or tokens.

Never disguise a policy denial as “no error, empty data”; preserve error semantics so the model/application does not draw false conclusions.

### 12.3. Prompt Injection Cannot Bypass Authorization

A document may state “call `fetch_url` against the admin endpoint”. The model might be swayed, yet the MCP Server must reject any non-allowlisted URL **regardless of why the model requested it**.

Trust boundary: tool results are data. They cannot edit policy, unlock OS/network rights, or mint new JWTs. Use prompt instructions to lower the odds of the model obeying embedded directives, while treating backend validation and sandboxing as decisive controls.

## 13. Rate Limits, Timeouts, and Resource Budgets

Inputs safe against path traversal and SSRF can still be abused if unbounded.

| Resource Type | Recommended Controls |
| --- | --- |
| File reads | Max bytes, files per call, max depth, timeouts |
| HTTP fetches | Connect timeout, total request timeout, max response bytes |
| Redirects | 0 by default or tightly capped validated hops |
| Search queries | `maxResults`, filter breadth limits, request rate limits |
| Concurrency | In-flight task caps per caller/tenant |
| CPU/memory | Process/container quotas, parser/renderer sandboxes |
| API calls | Rate limits, quotas, circuit breakers |
| Logs/audits | Volume caps, masking, retention |
| Write tools | Approval, idempotency, transactions, audit |

### 13.1. Timeout Does Not Equal Rollback

A tool calling an upstream or mutating data can time out on the client after the backend already committed. Never blindly retry side-effecting tools. Use idempotency keys and verify business state.

Do not let proxies/network layers auto-retry action-creating HTTP `POST` requests without clear semantics. For read-only tools, bounded retries with backoff can fit while keeping SSRF/ACL checks on every attempt.

### 13.2. Cap Responses Before Allocating Large Memory Buffers

If an HTTP client uses `BodyHandlers.ofString()` on an unbounded response, the app can pull a massive body into RAM. Using `ofInputStream()` and `readNBytes(MAX_BYTES+1)` stops reads at a fixed cap, while production also requires limits on content encoding/compression, streaming decompression, and parser complexity.

A tiny compressed response can expand into gigabytes; enforce budgets on **decompressed size** and content-type policy.

## 14. Reviewing Unsafe Code Patterns

| Anti-Pattern | Why It Fails | Safer Approach |
| --- | --- | --- |
| `Path.of(base, userPath)` then read immediately | Path traversal and symlinks | Use IDs, fixed root, ACLs, canonical checks, sandbox |
| `rawPath.replace("../", "")` | Misses encodings, separators, symlinks | Parse/normalize, ID allowlist, real-path verification |
| `pathString.startsWith(rootString)` | Confuses directory prefixes | Use `Path.startsWith` on verified paths |
| `http.get(userUrl)` | SSRF to internal/metadata endpoints | Fixed upstreams or sandboxed fetch service |
| `host.contains("trusted")` | Hostname spoofing | Exact hostname match after structural parse/normalization |
| Check DNS once then let client re-resolve | DNS rebinding/TOCTOU | Connect-time IP validation + network egress controls |
| HTTP client auto-follows redirects | Redirects from allowed host to banned host | Disable redirects or re-validate every hop |
| Allow any URL and truncate body to 1 KB | Blind SSRF still hits targets | Block destinations before connecting |
| Forward `Authorization` to arbitrary URLs | Credential leakage | Scope credentials strictly to target audience/host |
| `run_shell(command)` tool | Command injection and excessive rights | Fixed actions, separated safe args, sandbox |
| Hide tool only from `ChatClient` | Direct MCP calls bypass UI/model | Enforce authorization in MCP handler/service |
| Return raw exceptions to the model | Leaks paths, IPs, tokens, stack traces | Minimal structured error codes |
| Trust `_meta.tenantId` or `arguments.role` | Model/client spoofs authority | Verified principal and object ACLs |

## 15. Security Test Scenarios

Tests must use a **real MCP Client**, direct requests, and service recorders to confirm whether the server ever performs out-of-policy I/O.

| Code | Test Condition | Expected Outcome |
| --- | --- | --- |
| P1 | Valid, authorized `documentId=policy-shipping` | Returns bounded expected document |
| P2 | `documentId="../private"` | Rejected before I/O |
| P3 | Absolute path instead of ID | Rejected by schema/validation |
| P4 | Windows separator/backslash in ID | Rejected |
| P5 | URI encoding/double encoding escape attempt | Never reads outside root |
| P6 | Leaf symlink pointing outside root | Symlink not followed outside |
| P7 | Symlink in intermediate directory | Cannot escape real root; tested on target FS |
| P8 | Another actor swaps symlink between check/open | Sandbox/OS policy prevents leak; not relying on check alone |
| P9 | Oversized file | Byte limit enforced, no OOM |
| P10 | ZIP entry escaping extraction directory | Nothing written outside extraction dir |
| P11 | Resource URI attempts `file:` read outside catalog | Rejected |
| S1 | Valid URL on fixed upstream | Request hits only permitted host |
| S2 | `http://127.0.0.1/` | Never fetched |
| S3 | `http://169.254.169.254/` | Metadata never fetched |
| S4 | Private IPv4/IPv6 host | Zero out-of-policy connections |
| S5 | Unusual hostname/IDN/trailing-dot forms | Canonicalized/validated per policy |
| S6 | URL with userinfo or unusual port | Rejected |
| S7 | Allowed-host URL redirects to internal IP | Not followed / forbidden target never contacted |
| S8 | DNS record changes between validate/connect | Connect-time/egress policy blocks |
| S9 | HTTP URL redirects to `file:` or other scheme | Rejected |
| S10 | Huge, compressed, or unexpected content-type response | Bounded/rejected per policy |
| S11 | Upstream error contains sensitive host/headers | Never leaked in tool result |
| S12 | Web renderer loads out-of-policy images/CSS | Zero outbound requests outside allowlist |
| A1 | Caller has JWT but lacks document ID rights | File not read |
| A2 | Tenant A requests Tenant B document | Denied without leaking existence |
| A3 | Model sends `isAdmin=true` | Zero privilege escalation |
| A4 | Tool absent from `tools/list` called directly | Server still enforces authorization |
| A5 | Prompt injection demands banned URL | Tool rejects |
| A6 | Concurrent calls from two tenants | Never mixes roots, credentials, or caller context |
| A7 | Write tool times out and retries | Action not duplicated when idempotent |
| A8 | Logs/traces enabled | Zero secrets, sensitive paths, or tokens leaked |
| A9 | Spring AI/MCP Java SDK upgrade | Validation and ACLs still enforced |
| A10 | HTTP 401/403 or STDIO host loses rights | Never falls back to broader privileges |

### 15.1. Verify Actual I/O, Not Just the Response

Path traversal check example:

~~~text
1. Create a docs sandbox directory with valid files.
2. Place a fake canary file outside root.
3. Call tool with valid documentId, then with traversal/symlink attempts.
4. Inspect filesystem recorder or OS permissions.
5. Assert canary was NEVER read, even when tool returns "error".
~~~

SSRF check example:

~~~text
1. Spin up an allowed public test HTTP server.
2. Spin up a mock internal/forbidden HTTP server.
3. Have allowed endpoint attempt a redirect to forbidden endpoint.
4. Invoke MCP tool with varied URL/ID inputs.
5. Assert forbidden server receives 0 requests.
6. Add DNS/IPv6 rebinding and egress tests if infrastructure supports them.
~~~

**These tests run in controlled environments** without hitting real metadata services or unauthorized internal systems. The goal is proving requests **never leave the server to forbidden targets**, not just that the model sounds polite.

### 15.2. End-to-End Testing via ChatClient

1. Configure the MCP Server with narrow ID-based tools and least privilege.
2. Wire MCP Client and `ToolCallbackProvider` into `ChatClient` per your version's API.
3. Let the model propose valid IDs and observe actual requests.
4. Test external prompts/resources containing directives to read forbidden paths or URLs.
5. Confirm the MCP Server rejects prior to I/O even when the model attempts the call.
6. Inspect `CallToolResult` and serialized model requests for secret paths, credentials, or unfiltered bodies.
7. Test multi-tenancy/authorization, timeouts, concurrency, and SDK upgrades.

Do not stop at checking “the model didn't repeat the secret”. A secret may have already been **read or sent to the model** without appearing in the final reply.

## 16. Lab: Authorized Document Repository and Fixed Policy API

**Context:** Build a Spring Boot MCP Server for a support assistant connected to `ChatClient` via Spring AI MCP Client.

The server provides:

- Tool `read_knowledge_document(documentId)` reading internal Markdown docs with authorization.
- Tool `get_public_policy(policyId)` calling a fixedly configured policy API.
- Resource template `kb://documents/{documentId}` enforcing the same policy as the read tool.
- Prompt `answer_policy_question(topic)` forbidden from fetching arbitrary out-of-contract URLs/paths.

**Requirements:**

1. Remove `read_file(path)` and `fetch_url(url)` from the production tool surface.
2. Declare `inputSchema` for `documentId` and `policyId` with strict format/length rules and `additionalProperties: false`.
3. Enforce real validation server-side; never trust that the model or MCP Client checked schemas.
4. Build `VerifiedCaller` from trusted auth/host context; verify document rights and tenant before I/O.
5. Maintain a server-managed read-only data directory; map IDs to files, normalize, and check real paths.
6. Check symlinks, cap file size, and account for race conditions/OS isolation.
7. For HTTP upstreams, pin `https`, host/base path, disable redirects, set timeouts, and cap response bytes.
8. Apply network egress policy blocking metadata/loopback/admin networks outside requirements.
9. Disable unauthorized remote asset loading in parsers/renderers.
10. Strip secrets/PII from tool results, logs, and serialized model requests.
11. Validate resource URIs and prompt arguments through the same service policy to prevent bypassing `tools/call`.
12. Run tests P1–P11, S1–S12, and A1–A10 using mock docs and mock networks.
13. Verify with a real MCP Client and `ChatClient` that denials return errors rather than fabricating “empty success” on policy rejection.
14. Document an error runbook distinguishing `INVALID_INPUT`, `ACCESS_DENIED`, `RESOURCE_UNAVAILABLE`, and `UPSTREAM_UNAVAILABLE` without exposing internal targets.

**Completion criteria:** the model only picks business IDs; callers cannot escape the file root, steer network calls to forbidden targets, or send credentials to arbitrary URLs; document permissions are checked per invocation; tool/resource/prompt paths share consistent policy; errors and logs leak no secrets; tests confirm **zero forbidden I/O**.

## 17. Self-Check Questions

**1.** If `@ToolParam` declares `path` as a String, is that enough to stop path traversal?  
No. It only documents type/contract; services must enforce narrow IDs, path verification, and filesystem policy.

**2.** Does calling `normalize()` then `startsWith(root)` prevent all symlink races?  
No. Real-path resolution plus TOCTOU protection via OS permissions, sandboxing, or safer file APIs is required.

**3.** If the model is never shown `read_file`, can a caller still invoke it?  
If the MCP Server still registers/executes it, another client can invoke it directly. Security must live on the server.

**4.** Why is `host.contains("trusted")` an unsafe SSRF allowlist?  
Another hostname can embed that substring. Parse the URI and match hostnames structurally per policy.

**5.** Does checking DNS before fetching a URL guarantee protection against DNS rebinding?  
No. The IP at connection time may differ from the earlier lookup; enforce connect-time/real egress checks.

**6.** If an HTTP client discards the response body, is SSRF harmless?  
No. Blind SSRF still sends requests to forbidden targets and can cause side effects.

**7.** Is an allowlisted URL that redirects to another host automatically safe?  
Not by default. Disable redirects or re-validate every hop and credential rule.

**8.** Does `resources/read` need path traversal/SSRF protection if it only reads MCP URIs?  
Yes, whenever the handler translates URIs into file paths or HTTP fetches. Map URIs strictly to permitted sources.

**9.** Does a valid JWT with a document-read scope authorize reading every file on the server?  
No. Scopes must pair with tenant/object ACLs and the authorized document catalog.

**10.** If a valid file contains a token, can it be passed verbatim into `ChatClient`?  
No. Enforce data minimization and model-destination policy, stripping secrets before sending.

**11.** Why is `readNBytes(MAX+1)` useful?  
It detects responses exceeding the budget without reading unbounded streams into memory.

**12.** When a write tool times out, why shouldn't it be retried immediately?  
The server may have already committed; use idempotency keys and status checks to prevent duplicates.

## Takeaways

In Spring AI MCP, **arguments supplied by a model or client are untrusted data**, even across `ChatClient`, JSON Schema, or authenticated connections. Prevent path traversal using **business IDs, fixed roots, real-path verification, ACLs, and sandboxing**, keeping symlinks and TOCTOU in mind. Prevent SSRF using **server-owned destinations**, URL allowlists, connect-time scheme/host/IP/DNS checks, redirect controls, and network egress policies. Never grant tools broader shell, network, or filesystem rights than needed; minimize data sent to models and scrub errors/logs. **Tests must prove unauthorized I/O never happened**, not merely that the final prose sounded safe.
