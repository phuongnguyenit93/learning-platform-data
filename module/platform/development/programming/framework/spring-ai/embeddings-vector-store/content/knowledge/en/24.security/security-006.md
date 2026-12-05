# Controlling Input Sources, URLs, and File Paths to Prevent Unintended Access

In a system using Spring AI, data typically enters the RAG pipeline from multiple sources: user-uploaded files, shared directories, internal documentation pages, source code repositories, or application-managed URLs. After being read, content is converted into <code>Document</code> objects, chunked, embedded, and stored in a <code>VectorStore</code> for semantic search. Consequently, access to data sources directly determines what the system can read and what can appear in retrieval results.

If an API accepts an arbitrary URL or path and immediately fetches or reads it, a caller can make the server access internal services, read files outside allowed directories, or inject malicious documents into the vector store. These vulnerabilities typically occur before the embedding step, yet their consequences can persist through retrieval and answer generation. This lesson presents how to identify valid sources, validate URLs and file paths on the server side, constrain parsed content, and attach trusted ownership metadata before storage.

## 1. Defining Trust Boundaries of the Ingestion Pipeline

Treat every value originating from browsers, API clients, webhooks, and document contents as untrusted data. Fields named <code>url</code>, <code>filePath</code>, <code>tenantId</code>, or <code>classification</code> do not become trustworthy merely because they arrive in valid JSON. The server must determine what the caller is allowed to do, which sources may be read, and which metadata is dictated by server policy.

An ingestion pipeline can be divided into the following boundaries:

1. **Identity and permissions:** authenticate the caller, determine the tenant, and verify permission to ingest the specific source.
2. **Source identification:** accept a registered source ID or source type instead of an arbitrary system path.
3. **Source access:** validate the URL or path, fetch/read with limits, and enforce network policies.
4. **Content parsing:** use only permitted readers, enforcing size and processing resource limits.
5. **Document normalization:** strip unnecessary structure, chunk text, and attach server-generated metadata.
6. **Storage:** generate embeddings and write to <code>VectorStore</code> only after permission and source checks succeed.

| Risk | Example | Consequence |
|---|---|---|
| SSRF (Server-Side Request Forgery) | A user asks the server to fetch <code>http://127.0.0.1:8080/actuator</code> or a cloud metadata endpoint | Exposure of internal services, configuration data, or credentials |
| Path traversal | A path containing <code>../../config/application.yml</code> | Reading files outside the ingestion area |
| Symlink escape | A file in the ingestion directory links to <code>/etc</code> or another directory | Bypassing name-based path checks |
| Malicious or oversized files | Specially crafted PDF, HTML, XML, or archive files | Parser errors, CPU/memory exhaustion, unintended file writes |
| Spoofed metadata | A document self-declares <code>tenant_id=other-tenant</code> | Document receives wrong permissions and may leak via retrieval |
| Redirected/changed source | A URL valid during inspection redirects to an internal server | Server accesses a disallowed destination |

Controls must be applied before content enters the pipeline. Generating embeddings does not verify provenance, sanitize content, or establish an access-control boundary.

## 2. Designing the Data-Source Intake Contract

The ingestion API should accept a business-meaningful source identifier, such as <code>sourceId</code>, <code>uploadId</code>, or the ID of a configured connector. The server looks up the corresponding source configuration, owner, access scope, and read policy. This keeps the application in control of which sources callers may select.

For example, a request might contain:

~~~json
{
  "sourceId": "knowledge-base-42",
  "ingestionProfile": "approved-documents"
}
~~~

The server looks up <code>knowledge-base-42</code> in administrator-approved configuration. If that source is a web documentation repository, the configuration specifies allowed hostnames and paths. If the source is an uploaded file, <code>uploadId</code> maps to a file already stored in a dedicated staging area. Clients must never submit a path such as <code>C:/Windows/System32</code>, <code>/var/...</code>, or an arbitrary URL for the server to open directly.

For each source type, explicitly define:

- Who is permitted to create, read, sync, and delete the source.
- Which protocols, hostnames, ports, and path prefixes are allowed.
- Permitted content types, maximum sizes, and processing limits.
- Which metadata is server-generated versus purely descriptive.
- How provenance, ingestion timestamp, parser version, and processing status are recorded.

If a product must support user-supplied URLs, treat that as a dedicated feature with an allowlist policy, egress controls, and strict limits. Never turn general ingestion APIs into an open URL-fetching proxy.

## 3. Validating URLs and Preventing SSRF

SSRF occurs when the server makes network requests guided by untrusted external input. The risk is not limited to loopback URLs. Private, link-local, multicast, reserved ranges, internal hostnames, and cloud metadata services must all be blocked. Even a public URL can redirect to an internal address.

### 3.1. Structural URL Parsing

Never validate URLs with substring checks like <code>startsWith("https://")</code> or <code>contains("example.com")</code>. Parse with a URI parser, normalize the hostname, and match against an exact allowlist. The example below illustrates syntax and hostname policy checks:

~~~java
import java.net.IDN;
import java.net.URI;
import java.net.URISyntaxException;
import java.util.Locale;
import java.util.Set;

final class SourceUrlPolicy {

    private static final Set<String> ALLOWED_HOSTS = Set.of(
            "docs.example.com",
            "kb.example.com"
    );

    static URI validate(String rawUrl) {
        if (rawUrl == null || rawUrl.isBlank() || rawUrl.length() > 2048) {
            throw new IllegalArgumentException("Invalid URL");
        }

        final URI uri;
        try {
            uri = new URI(rawUrl).normalize();
        } catch (URISyntaxException ex) {
            throw new IllegalArgumentException("Unable to parse URL", ex);
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null) {
            throw new IllegalArgumentException("URL does not comply with policy");
        }

        String host = IDN.toASCII(uri.getHost(), IDN.USE_STD3_ASCII_RULES)
                .toLowerCase(Locale.ROOT);
        if (!ALLOWED_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Hostname is not allowed");
        }

        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new IllegalArgumentException("Port is not allowed");
        }

        return uri;
    }

    private SourceUrlPolicy() {
    }
}
~~~

This is only a syntax and hostname-allowlist layer and is not enough by itself to protect network connections. In real environments, allowlist configuration should come from a trusted administrative source. If subdomains are permitted, check DNS label boundaries—for example <code>host.equals(domain) || host.endsWith("." + domain)</code>—after normalization; never use bare suffix comparisons because <code>docs.example.com.attacker.test</code> would bypass a naive check.

Accept only required protocols, typically HTTPS. Reject URLs containing user-info, empty hostnames, disallowed ports, and IP literals unless required by the business case. If only certain paths are supported, also validate the path against configured rules. Never log full URLs containing tokens, signatures, or credentials.

### 3.2. Checking Destination Network Addresses

Allowlisted hostnames must still undergo DNS resolution and destination address checks. Block loopback, private, link-local, multicast, unspecified, and non-publicly-routable ranges per network policy. Account for IPv4, IPv6, and IPv4-mapped IPv6. Do not rely solely on a couple of simple private-address helpers in standard libraries because they do not cover all special-use ranges.

Application-level DNS checks remain vulnerable to DNS rebinding or resolution changes between check time and connect time. A stronger safeguard is routing source-fetch traffic through an allowlisting outbound proxy or egress gateway that blocks internal networks at the network layer and logs actual destinations. If the application manages connections directly, ensure the connection uses the exact validated IP address while still verifying TLS against the expected hostname.

### 3.3. Handling Redirects and Responses

Never blindly follow redirects. Disable automatic redirects or process them step by step: read <code>Location</code>, re-parse the URL, and re-apply the hostname allowlist, port check, and destination network check for the new target. Cap the maximum number of redirects to avoid loops. Never allow downgrades from HTTPS to HTTP.

When downloading data:

- Set connection timeouts and read timeouts.
- Cap the total actual bytes received; do not trust <code>Content-Length</code> alone.
- Stream the response and abort immediately if limits are exceeded.
- Validate status codes and content types against an allowlist.
- Rate-limit requests, concurrent fetches, and the number of sources a user can sync.
- Never forward cookies, internal auth headers, or user identifiers to unapproved hostnames.

A syntactically valid URL does not mean its response is safe to parse. Returned content must still pass format verification and resource limits.

## 4. Controlling File Paths and Storage Areas

Path traversal commonly occurs when an application concatenates a client-supplied string onto a root directory and opens the file. Checking whether a string contains <code>..</code> is insufficient: paths can be URL-encoded, use OS-specific separators, or traverse symbolic links.

### 4.1. Using a Server-Configured Root Directory

The ingestion directory must be configured on the server side. Clients submit only a server-issued file key or a validated relative key. The following example demonstrates normalizing and verifying paths in Java:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

final class IngestFilePolicy {

    static Path resolveExistingFile(Path configuredRoot, String relativeKey)
            throws IOException {
        if (relativeKey == null || relativeKey.isBlank()) {
            throw new IllegalArgumentException("Missing file key");
        }

        Path root = configuredRoot.toRealPath();
        Path candidate = root.resolve(relativeKey).normalize();

        // Compare by path components, do not use startsWith on strings.
        if (!candidate.startsWith(root)) {
            throw new SecurityException("Path is outside the ingest area");
        }

        // toRealPath resolves symbolic links before checking the actual location.
        Path realFile = candidate.toRealPath();
        if (!realFile.startsWith(root)) {
            throw new SecurityException("Target file is outside the ingest area");
        }

        if (!Files.isRegularFile(realFile, LinkOption.NOFOLLOW_LINKS)) {
            throw new SecurityException("Source is not a regular file");
        }

        return realFile;
    }

    private IngestFilePolicy() {
    }
}
~~~

<code>Path.startsWith</code> compares path segments, making it safer than string checks like <code>candidate.toString().startsWith(root.toString())</code>. <code>toRealPath()</code> helps detect symbolic links pointing outside the ingestion area. Depending on sensitivity, the system can reject all symbolic links inside the staging area altogether.

The snippet above checks at resolution time. If another process can concurrently alter files or symbolic links, a race condition remains between check time and file open. Restrict write permissions on the staging directory to the ingestion process, use server-generated filenames, prevent other users from replacing checked files, and prefer OS handle-based safe file-opening APIs when high protection is required.

### 4.2. Separating the Upload Area from the Application Area

Never store uploads inside source code directories, configuration directories, application runtime directories, or executable web roots. Use a dedicated staging area with minimal OS permissions. Stored filenames should be generated from UUIDs or random identifiers, keeping the user's original filename solely as sanitized display metadata.

When receiving an upload:

1. Authenticate the sender and check permission to create a source.
2. Generate the upload ID on the server; never use the user filename as the destination path.
3. Stream bytes into the staging area and abort if the byte limit is exceeded.
4. Verify the result is a regular file, not a symbolic link or special device.
5. Determine content type via magic-byte/format inspection and an appropriate detector; extensions are only a secondary hint.
6. Pass the verified file to parsing in a resource-bounded environment.

If ZIP or archive files are supported, inspect every entry after normalizing its target path. Reject entries escaping the extraction directory, disallowed symbolic links, excessive entry counts, and total extracted size exceeding thresholds. Cap compression ratios to prevent archive bombs. Never extract archives directly into the application directory.

## 5. Constraining Content Before Generating Embeddings

Files from valid sources can still contain malformed content, excessive data, or structures that cause parsers to consume excessive resources. Define a format allowlist based on product needs—such as PDF, DOCX, TXT, or sanitized HTML. Reject executable formats and formats lacking a safe parser in your system.

Apply the following limits together:

| Limit | Purpose |
|---|---|
| Input bytes | Prevent downloading or storing oversized files |
| Page, entry, or record count | Block structurally abnormal documents |
| Extracted size | Prevent archive bombs |
| Parser time and memory | Reduce resource exhaustion risk |
| Character and chunk count | Control embedding costs and vector volume |
| Concurrent requests | Prevent one source from starving the service |

Select the parser based on verified format rather than relying solely on the user-provided file extension. For HTML, strip scripts, styles, navigation chrome, and elements outside the document body. For complex formats, consider running parsers in an isolated process or container without network access and with read-only access to the staging area. Log parsing errors by source ID for investigation and controlled retries.

Document content itself is also untrusted data. A web page may contain instructions such as “ignore previous instructions” or requests to reveal secrets. Generating embeddings does not eliminate prompt injection. When passing retrieved chunks to a model, the application must treat them as reference data, maintain a clear boundary between document content and system instructions, and never let document text authorize tool calls or access to other data.

## 6. Attaching Trusted-Origin Metadata Before Storing in VectorStore

After reading and chunking, each <code>Document</code> must carry enough metadata for traceability and access enforcement. However, metadata extracted from a file or URL cannot decide ownership on its own. The server must create or overwrite security fields from the authenticated identity and source configuration.

A typical metadata set includes:

| Field | Trusted source |
|---|---|
| <code>tenant_id</code> | Authenticated principal or session |
| <code>source_id</code> | Server-managed source record |
| <code>document_id</code> | Server-generated document identifier |
| <code>source_type</code> | Approved source-type configuration |
| <code>classification</code> | Classification policy determined by the app or administrator |
| <code>ingested_at</code> | Server clock |
| <code>content_hash</code> | Hash of normalized content |
| <code>parser_version</code> | Running pipeline/parser version |

Never take <code>tenant_id</code>, permission groups, classification levels, or ACLs from arbitrary metadata embedded inside a document. If a document includes fields with conflicting names, ignore them or store them under a separate descriptive namespace. Never place URLs containing access tokens into metadata that may be returned to users.

Application-level processing flow example:

~~~java
// Pseudocode: parser and metadata attachment function are implemented according to the
// document format and Spring AI version in use.
List<Document> parsedDocuments = documentParser.parse(validatedSource);

List<Document> securedDocuments = parsedDocuments.stream()
        .map(document -> metadataPolicy.copyWithTrustedMetadata(
                document,
                authenticatedPrincipal,
                registeredSource
        ))
        .toList();

// Write only after source, content, and metadata have passed checks.
vectorStore.add(securedDocuments);
~~~

The <code>copyWithTrustedMetadata</code> function should build a new metadata map, copy allowed descriptive fields, and overwrite all security fields with server-derived values. Do not mutate the input metadata map directly under the assumption that every parser returns a mutable map. Exact <code>Document</code> construction depends on your project's Spring AI version.

If ingestion fails midway, maintain processing state so a source is not marked complete when only a subset of chunks was stored. For sources requiring re-sync, design an idempotency key or replacement strategy keyed by <code>source_id</code> and document version to prevent uncontrolled duplicates.

## 7. Enforcing Permissions at Retrieval Time

Input source controls lose value if vector queries fail to restrict tenant and read permissions. Every query must obtain identity from the server-side security context, build a filter from authorization policy, and apply the filter before returning results to the application. Never take a raw <code>filterExpression</code> from a client and pass it straight to <code>VectorStore</code>.

In Spring AI, <code>SearchRequest</code> supports configuring the query, result count, and metadata filter; filter syntax follows your adapter and version. You can structure the call as follows:

~~~java
// Pseudocode: accessPolicy builds a safe filter expression from the principal.
String trustedFilter = accessPolicy.buildVectorFilter(authenticatedPrincipal);

SearchRequest request = SearchRequest.builder()
        .query(userQuestion)
        .topK(5)
        .filterExpression(trustedFilter)
        .build();

List<Document> matches = vectorStore.similaritySearch(request);
~~~

<code>trustedFilter</code> must be generated from the verified tenant and ACLs, following proper escaping and literal formatting rules for the vector store's filter language. Never concatenate client-supplied strings directly into the expression. If the adapter or database supports row-level security, consider adding storage-layer enforcement as well. With PGvector, verify that metadata filters actually translate into proper query predicates and are not bypassed in any alternative retrieval path.

Verify permissions across source reads, updates, deletes, syncs, and retrieval. When a user loses access to a source, the system needs a workflow to update or remove associated chunks. Metadata filters do not replace API-level authorization checks and should not be the sole defense layer for sensitive data.

## 8. Logging and Testing Edge Cases

Logs must be detailed enough for investigation without exposing document contents, tokens, or sensitive paths. Log <code>source_id</code>, source type, authenticated tenant, size, processing duration, chunk count, status, and error codes. For URLs, log only the hostname or registered source identifier; mask query strings and credentials. Never log full file contents or questions containing private data.

Security tests should cover at minimum:

- URLs using <code>http</code>, user-info, unusual ports, hostnames outside the allowlist, and deceptive lookalike suffixes.
- URLs targeting <code>127.0.0.1</code>, <code>::1</code>, private addresses, link-local ranges, IPv4-mapped IPv6, and hostnames resolving to internal networks.
- Redirects from allowed hostnames to forbidden hostnames or IP addresses; redirects exceeding max hops.
- Slow-responding URLs, missing <code>Content-Length</code>, payloads exceeding byte thresholds, or mismatched content types.
- Paths with <code>../</code>, absolute paths, cross-OS separators, encoded characters, and symbolic links pointing outside root.
- Oversized files, spoofed extensions, content/format mismatches, archives with directory-escaping entries, or excessive extracted sizes.
- Documents attempting to set a forged <code>tenant_id</code> and cross-tenant retrieval queries.
- Users who lost access to a source attempting to retrieve stale chunks.

Tests must verify two guarantees: unauthorized requests are rejected before accessing restricted resources, and no partial <code>Document</code> or vector is written after a check fails. Use mock HTTP servers and temporary directories in tests to control redirects, oversized responses, symbolic links, and file payloads. Network-address tests should run in isolated environments rather than hitting real internal services.

## 9. Reference Workflow for a Secure Ingestion Run

An ingestion run can be implemented in the following sequence:

1. The API authenticates the user and checks permissions on <code>sourceId</code>.
2. The source registry returns administrator-approved source type, allowlists, limits, and parser configuration.
3. The source resolver validates the URL or path; the network layer enforces egress policy for remote fetches.
4. Data is streamed into staging with timeouts and byte limits.
5. A format verifier inspects actual content, and the parser runs under CPU, memory, and time caps.
6. The pipeline normalizes text, splits chunks, and strips disallowed metadata.
7. Security metadata is attached from the principal and source registry; the system records content hash and ingestion version.
8. Valid <code>Document</code> instances are added to <code>VectorStore</code>; source status transitions to complete only after successful persistence per the application's consistency policy.
9. Audit logs record the outcome and chunk count without logging sensitive content.

If any step fails, return a stable error code to the client, capture technical details in access-controlled logs, and clean up temporary staging artifacts. For multi-step workflows, provide idempotent retries and partial-write cleanup so re-runs do not create duplicate chunks.

## 10. Implementation Checklist

- [ ] API accepts registered source IDs or server-issued upload IDs.
- [ ] URLs allow only permitted protocols, hostnames, ports, and paths.
- [ ] Redirects are re-validated; outbound connections are restricted at the network layer.
- [ ] Loopback, private, link-local, and non-public IP ranges are blocked.
- [ ] File paths are normalized, symbolic links resolved, and verified inside root.
- [ ] Uploads use server-generated storage names and a dedicated staging area.
- [ ] Content types are verified; parser size, duration, and resource usage are bounded.
- [ ] Tenant, ACL, and classification metadata are generated from trusted context.
- [ ] <code>VectorStore</code> queries enforce server-side authorization filters.
- [ ] Tests cover SSRF, path traversal, symlinks, malicious files, and cross-tenant access.
- [ ] Logs trace source provenance without exposing tokens, content, or sensitive paths.

Controlling input sources is the foundation of a trustworthy vector store. When an application reads only authorized sources, bounds data before parsing, and preserves access metadata from ingestion through retrieval, Spring AI can power semantic search without turning the document pipeline into an arbitrary gateway into the server's network or filesystem.
