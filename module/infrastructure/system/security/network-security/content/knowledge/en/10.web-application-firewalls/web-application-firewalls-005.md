# Path Traversal

> **Course:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** Web application firewall  
> **Topic:** Detecting and defending against *path traversal* (directory traversal) in web applications, APIs, and file delivery flows; understanding the role of WAFs, connection authentication, segmentation, logging, and safe path checking in applications.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain path traversal, impacted assets, and the directory boundaries requests must not cross.
2. Recognize dangerous paths across URL paths, query parameters, forms, headers, JSON, archive entries, and file storage metadata.
3. Distinguish path traversal from local file inclusion (LFI), remote file inclusion (RFI), SSRF, broken authorization, and web server misconfigurations.
4. Describe how URL decoding, path normalization, operating systems, reverse proxies, frameworks, and WAFs can interpret the same request **differently**.
5. Design WAF rules, testing policies, and logs to detect/block anomalies while minimizing false blocks.
6. Apply application-level defenses: resource identifiers, allowlists, real-path containment, OS permissions, and symlink/race-condition handling.
7. Relate to other network defense layers: DMZ, firewalls, TLS, IDS/IPS, VPN, DNS, intrusion monitoring, and cloud storage.

## 1. What Is Path Traversal?

**Path traversal** (also called *directory traversal*) is a flaw where an application uses an externally controlled value to build a file/directory path without restricting the outcome to an **authorized directory or resource scope**.

The `..` segment in filesystem paths typically means **move up to the parent directory**. If an application concatenates input directly onto a base path, a value like `../` can cause access to escape the intended directory.

Hypothetical example:

```text
Directory the application is permitted to read:
  /srv/app/public/reports/

Valid file:
  /srv/app/public/reports/summary.pdf

Client-supplied filename parameter:
  ../internal/test.txt

If concatenated directly and resolved by the OS:
  /srv/app/public/reports/../internal/test.txt
           └─ reports directory is escaped
```

In real situations, impact depends on whether the file exists, process read/write permissions, filesystem policies, application checks, and handler routing. **A string containing `..` does not by itself prove successful exploitation.**

### Assets Potentially Affected

- **Configuration secrets:** service connection credentials, keys, or deployment parameters if readable outside request scope.
- **User data:** documents stored outside public directories, internal reports, or private profiles if authorization is missing.
- **Operational files:** logs, app configs, templates, build artifacts, backup assets.
- **Integrity:** unsafe path handling in file-write features can overwrite or create files in unintended locations.
- **Availability:** unsafe file deletion/move operations can cause data loss or disrupt the application.

Path traversal can arise in **read, write, list, create, extract, rename, or delete** operations. Protecting only a “file download” endpoint is therefore insufficient when other file-handling flows exist.

## 2. Example Request Flow and Trust Boundaries

Consider the following legitimate API:

```http
GET /download?file=summary.pdf HTTP/1.1
Host: files.example.test
```

The backend intends to read documents solely inside `/srv/app/public/reports/`. If `file` is handled unsafely, a test request might contain `../internal/test.txt`. Assume this is an **authorized lab environment** with non-sensitive dummy files.

```mermaid
flowchart LR
    C["Untrusted client"] --> E["TLS / Reverse proxy"]
    E --> W["WAF: inspect HTTP request"]
    W --> A["Application route /download"]
    A --> I["Client-controlled file parameter"]
    I --> P{"Resolve & enforce base directory?"}
    P -- "Yes" --> S["Authorized file inside public zone"]
    P -- "No" --> X["Path may escape allowed scope"]
    X --> F["Filesystem / out-of-scope file"]
    S --> R["Valid response"]
    F --> D["Data leak / modification if OS permissions allow"]
```

At least three **trust boundaries** exist here:

1. **Internet/client → WAF/reverse proxy:** Requests may carry arbitrary data. The WAF inspects HTTP components visible after TLS termination if properly positioned.
2. **WAF/proxy → application:** URL normalization, percent-decoding, routing, and header handling may differ between the two components.
3. **Application → filesystem:** Client-derived values turn into file access under the **server process's privileges**. This boundary must be enforced most strictly.

A perimeter WAF can **reduce suspicious requests reaching the backend**, yet deciding which resource may be read and returned still rests on the application and permission system.

## 3. Root Cause: Using Input as a Privileged Path

A common flawed design pattern:

```java
// Illustrative design flaw; do not use in production code.
Path base = Path.of("/srv/app/public/reports");
String fileName = requestParameter;
Path file = base.resolve(fileName);
byte[] bytes = Files.readAllBytes(file);
```

`requestParameter` originates from the client. When the client controls path segments, the application has no guarantee `file` stays inside `base`. Calling `Path.resolve()` constructs a path object; it **does not** enforce directory containment.

Beyond string concatenation/`Path` resolution, similar flaws occur when:

- Applications construct paths from URL paths, form inputs, header filenames, JSON, or metadata.
- Static handlers/web servers map URLs to the filesystem with inconsistent alias/root configurations.
- Upload handlers use client-supplied filenames directly as storage locations.
- Archive extractors use ZIP/TAR entry names without checking the resolved destination (**Zip Slip** is a related variant).
- Workers save or restore backups from paths selected via job configuration, message queues, or user input.
- Applications assume clients only send plain filenames because the frontend restricts the input box, leaving the backend API unchecked.

### “Innocent-Looking” Paths Can Still Be Dangerous

Simply scanning for `../` is insufficient due to equivalent representations and multi-layer processing quirks:

| Input Group | Lab Example or Context | What Must Be Verified |
|---|---|---|
| Relative path with parent segment | `../internal/test.txt` | Does it escape the base directory after normalization? |
| Percent encoding | `%2e%2e%2finternal%2ftest.txt` | Which layer decodes, how many times, and do WAF/backend agree? |
| Alternative separators | `..\internal\test.txt` | Does Windows or an intermediary treat `\` as a separator? |
| Absolute path | `/tmp/example.txt` or Windows drive paths | When using `resolve`, does an absolute path replace the base? |
| Symlink | A file/link inside base pointing outside | Does lexical normalization catch symlinks pointing outside? |
| Archive entry name | `../outside.txt` in extracted archive entry | How are entries resolved relative to the extraction root? |
| Multi-segment path | `subdir/../../other.txt` | Normalized outcome and real path after resolution |
| Cloud object key | Key containing `../` literally | Does object storage interpret it as directories, or only an intermediate app? |

**Note:** An object key in many object storage services is merely an opaque key string, not necessarily interpreted as filesystem directories by the storage engine. Risk emerges when an application, gateway, sync agent, or extraction tool **maps** that key onto a filesystem path or uses it out of scope. Do not label every key containing `..` as an active path traversal vulnerability.

## 4. Normalization, Canonicalization, and Decoding

Two layers can observe different representations of the same request:

```text
Original HTTP request
    ↓
TLS termination / WAF
    ↓ (one decode/normalize policy)
Reverse proxy / load balancer
    ↓ (may rewrite URL)
Framework router / request parser
    ↓ (decodes and parses into parameters)
Application file/path logic
    ↓ (OS handles separators, symlinks, mounts)
Filesystem
```

### 4.1 Percent Encoding

In URLs, characters can be represented via percent encoding. For instance:

- `.` → `%2e`
- `/` → `%2f`
- `\` → `%5c`

Some layers automatically decode, others do not, or apply different rules to URL paths versus queries. **The WAF and backend must interpret requests consistently**, or the backend must be designed to stay secure even when the WAF misses an encoded input form.

Avoid arbitrarily “decoding repeatedly until unchanged.” Decoding rules across layers and URL handling must be explicitly defined; applications should consume framework-parsed inputs under a consistent contract and validate what business logic actually permits.

### 4.2 Lexical Normalization vs. Real Path

- **Lexical normalization** typically collapses `.` and `..`, redundant separators, or extra segments **without inspecting the filesystem**.
- **Canonical/real path** resolves actual filesystem state, usually including symlinks, to identify the final target file.
- **Authorization** checks whether the principal is allowed to read/write the **specific resource**; this is distinct from checking whether a path lies inside a directory.

For example, `/srv/app/public/reports/link.pdf` might be a symlink pointing outside `reports`. String comparison after `normalize()` still shows the path under base, while the real target sits outside. Thus, on filesystems supporting symlinks, validate the **real target** and filesystem stability.

### 4.3 Why String `startsWith` Can Fail

Checks such as:

```java
// Should not be used to enforce directory boundaries.
if (candidate.toString().startsWith("/srv/app/public")) {
    // ...
}
```

will accept paths starting with `/srv/app/public-backup` even though it is a **different directory**. Use `Path.startsWith(Path)` to compare **path components** after appropriate real-path resolution, while still accounting for races/symlinks.

On Windows, distinguish drives, UNC paths, separators, and actual filesystem case-sensitivity rules. A check tested only on Linux is not guaranteed to hold on Windows.

## 5. How Path Traversal Differs from Related Bugs

| Flaw | Primary Mechanism | Relationship to Path Traversal |
|---|---|---|
| **Path/directory traversal** | Input causes access outside allowed directory or path scope | Focus of this lesson |
| **Local File Inclusion (LFI)** | App includes/executes/loads content from unintended local file | May be reached via traversal, though “include” differs from raw file read |
| **Remote File Inclusion (RFI)** | App includes or loads resources from unintended remote location | Language/config dependent; not merely climbing directories |
| **Arbitrary file read/write** | Reading/writing files outside privileges; multiple possible causes | Traversal is one possible cause |
| **Zip Slip / archive traversal** | Extracted entry path escapes target extraction directory | Variant of path containment failure |
| **SSRF** | Server is tricked into issuing network requests to unauthorized targets | May involve resource-fetching APIs rather than filesystem access |
| **IDOR/BOLA** | User accesses unauthorized object via valid ID/key | Even inside base directory, data leaks due to missing authorization |
| **Static file misconfiguration** | Alias/root/route causes server to expose unintended files | Produces similar symptoms, but root cause is configuration |

For example, `/download?id=invoice-42` may fetch solely inside a valid directory yet still return someone else's invoice. That is an **authorization** flaw even without `..`. Conversely, a traversal attempt may be blocked by filesystem permissions even if the WAF fails to detect it.

Describe **actual outcomes and preconditions**, avoiding labeling every request with unusual characters as an exploited vulnerability.

## 6. Path Traversal in Real Web Apps and APIs

### 6.1 Document Downloads

An API accepts `file` or `path` to download a file. If the backend appends this directly to a storage folder, users may request files outside the granted directory. Better design has clients send only a **document identifier**; the server maps that ID to a managed file/object, verifies user permissions, and never lets clients control real paths.

### 6.2 File Uploads or Filenames in `Content-Disposition`

Filenames sent by browsers or HTTP clients are **untrusted**, even inside multipart forms. Writing directly using client-provided names can create unintended paths, name collisions, overwrites, or filesystem errors.

Generate storage names using random IDs/internal identifiers in dedicated directories, validating content type per needs, quotas, and access permissions. Keep the original filename (safely handled) as display metadata rather than letting it select the storage location.

### 6.3 Logging, Report Exports, and Template Systems

`export?destination=...`, report generators, server-rendered templates, config loaders, or schedulers may consume paths from requests/messages. Exercise extra caution when tasks run with elevated privileges, such as a service writing to config directories.

Enforce path validation **inside the file-handling service layer**, not just in the frontend, since the same service may be invoked by web APIs, queues, cron jobs, or internal components.

### 6.4 Archive Extraction and Backup Restore

An archive may contain entries with relative pathnames; during extraction, check the destination path of **each entry** against the allowed extraction root before writing. Checking only the initial archive name or `.zip` extension is insufficient. Account for symlinks, hard links, file permissions, file counts, compressed/uncompressed sizes, and resource limits to prevent both security bugs and resource exhaustion.

### 6.5 Static Files via CDN, Gateway, or Cloud

When a web server/proxy maps URLs to a document root, rewrite/alias settings and normalization affect the real mapping. With cloud storage, distinguish **object keys** from OS paths; serverless functions or workers might turn keys into disk file paths when downloading. Apply least-privilege bucket/object permissions and enforce tenant/owner scoping during resource mapping.

## 7. Role of the Web Application Firewall (WAF)

A **WAF** inspects HTTP(S) requests/responses at its deployment point to enforce web application policies. Depending on product and mode, the WAF can examine URL paths, queries, headers, bodies, cookies, methods, client metadata, and anomaly signals.

For path traversal, a WAF can:

- Detect parent directory sequences, path separators, or suspicious encoded forms after engine-supported normalization.
- Restrict allowed URL/parameter structures for specific endpoints.
- Log events, rule IDs, anomaly scores, and request context for investigation.
- Block, challenge, or monitor requests when policy/confidence warrants.
- Combine bot protection, rate limiting, API schema validation, or behavioral signals to reduce abuse.

**Core limitation:** a WAF does not know full process permissions, filesystem layout, symlinks, resource ID mappings, or user authorizations. A strong WAF path-traversal rule **does not replace** backend path containment.

### Where Does the WAF Sit?

```mermaid
flowchart LR
    I["Client / Internet"] --> L["Edge LB / TLS termination"]
    L --> W["WAF rules / API schema / anomaly scoring"]
    W --> R["Reverse proxy / Router"]
    R --> A["Application"]
    A --> F[("Filesystem / object store")]
    W -. "Security events" .-> S["SIEM / SOC"]
    A -. "Authorization + audit" .-> S
    F -. "File/object access audit" .-> S
```

Diagram illustrative; the WAF may run in a CDN, reverse proxy, API gateway, or server process. If traffic remains end-to-end encrypted without the WAF able to read plaintext HTTP at its placement point, payload inspection fails. In multi-ingress systems (e.g., public CDN plus private API gateway), verify **all paths to the backend** pass through intended policies.

## 8. Detection Logic: From Patterns to Endpoint Rules

Some WAFs use generic rulesets to spot path traversal indicators; others also apply a **positive security model** constraining inputs via schemas/allowlists. Both should work together.

### 8.1 Useful Indicators

| Request Component | Signal to Inspect | Defensive Action Example |
|---|---|---|
| URL path | `..` segments or post-normalization path escaping route | Verify file/static route mappings |
| Query parameter `file`/`path` | Path syntax violating endpoint schema | Allow only IDs or listed names for documents |
| JSON/form body | Path value where business expects ID | Constrain type/format and length |
| Multipart filename | Path instead of plain filename | Use server-generated IDs; distrust client filename |
| Archive entry | Entry name escaping output root on extraction | Enforce in app/worker; WAF rarely inspects archive contents |
| Encoded/alternative forms | Decode/normalize mismatch across layers | Align parsing and test multiple representations |
| File access audit | Request reaching files outside granted area | Confirm impact and fix application |

In WAF logs, signals are only **partial evidence**. A WAF block does not prove the backend is vulnerable; a WAF pass does not prove the endpoint is safe.

### 8.2 Sample Policy Rule (Vendor-Neutral)

```yaml
policyId: WAF-FILE-DOWNLOAD-ALLOW-SCHEMA
route:
  method: GET
  path: /download
requestContract:
  acceptedQueryParameters:
    - documentId
  documentId:
    type: string
    pattern: "^[A-Za-z0-9_-]{1,64}$"
decision:
  malformedRequest: deny
  authorizedRequest: pass_to_backend
logging:
  includeRuleId: true
  includeRequestId: true
  redactSensitiveParameters: true
owner: document-platform
```

This sample is a **goal description**, not syntax for ModSecurity, NGINX, AWS WAF, or any specific vendor. Regex behavior, engines, JSON parsers, transformations, and rule evaluation must be verified before deployment.

**Why enforce a strict `documentId` schema?** The endpoint has no need to accept client-supplied paths. Representing resources by ID allows the server to map IDs to valid files, shrinking traversal surface right at the API interface.

### 8.3 Pattern Blocking Is Not Enough

Naively matching `../` can miss alternative encodings or wrongly block valid relative paths in apps that legitimately handle path strings. Verify:

- Whether the engine handles URL decoding, casing, Unicode, and path normalization.
- Which layer separates path vs. query vs. body, and whether unexpected repeated decoding occurs.
- Whether the reverse proxy rewrites/normalizes paths before handing them to the framework.
- Whether rules target all routes or specifically file-handling routes/parameters.
- Which raw and normalized values are logged for audit, ensuring no secrets leak.

Rule sets like **OWASP Core Rule Set (CRS)** provide generic detection across HTTP attacks including path traversal; they still require application tuning, false-positive testing, and version management. Do not assume all WAFs share identical rule IDs, scoring, or transformations.

## 9. Normalization Differences Across WAF, Proxy, and Backend

When two components **interpret URLs differently**, the WAF may evaluate one string while the backend processes a different path. This is broadly known as a *parser/normalization discrepancy*.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant W as WAF
    participant P as Reverse proxy
    participant A as Application
    participant F as Filesystem
    C->>W: HTTP request containing path value
    W->>W: Parse and normalize per WAF policy
    alt WAF detects invalid input
        W-->>C: Reject and log event
    else WAF allows
        W->>P: Forward request
        P->>A: Rewrite/parse per proxy and framework
        A->>A: Validate input + map resource + authorization
        alt Valid resource in scope and user authorized
            A->>F: Open granted file
            F-->>A: File bytes
            A-->>C: Return authorized content
        else Invalid path or unauthorized
            A-->>C: Deny; no out-of-scope access
        end
    end
```

**Critical case:** the WAF percent-decodes once, while the backend decodes the forwarded string again. To avoid discrepancies:

1. Design simple **input contracts** (e.g., opaque IDs instead of raw paths).
2. Designate one trusted layer responsible for parsing and decoding requests.
3. Avoid arbitrary extra decoding after framework parsing.
4. Enforce **resource/real-path** and authorization checks inside the application/handler.
5. Test requests across the **entire live ingress chain**, including CDN, WAF, proxy, and framework.

WAF policies help catch suspicious representations, yet ultimate security should never hinge on anticipating every payload variant.

## 10. Application Defense: Prefer Resource IDs

A simpler, safer approach is **not accepting paths from clients** when business logic only needs “download document X.” Instead of:

```text
GET /download?file=team-2026/report.pdf
```

use:

```text
GET /documents/doc_7QF2/download
```

The application verifies:

1. Is the user authenticated and authorized to read document `doc_7QF2`?
2. Does the ID exist in the document management database?
3. Which managed object or internal path does that document record reference?
4. Does the service open only the **server-managed** file/object under least privilege?

This simultaneously solves **business resource access control** and eliminates client control over directories. It also cleanly distinguishes not-found, unauthorized, and server errors.

### Java: Mapping an ID to a Registered File

Minimal example assuming the document directory is application-managed, non-writable by clients, and immune to external symlink tampering during request execution:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

public final class DocumentReader {
    private final Path trustedRoot;
    private final Map<String, String> registeredNames = Map.of(
        "manual", "manual.pdf",
        "policy", "policy.pdf"
    );

    public DocumentReader(Path storageRoot) throws IOException {
        this.trustedRoot = storageRoot.toRealPath();
    }

    public byte[] readForAuthorizedUser(String documentId) throws IOException {
        // Prior step: verify user has permission for documentId.
        String serverManagedName = registeredNames.get(documentId);
        if (serverManagedName == null) {
            throw new IllegalArgumentException("Document not found");
        }

        // Resolve real path and check by Path component, not string comparison.
        Path realFile = trustedRoot.resolve(serverManagedName).toRealPath();
        if (!realFile.startsWith(trustedRoot) || !Files.isRegularFile(realFile)) {
            throw new SecurityException("File is outside the allowed store");
        }
        return Files.readAllBytes(realFile);
    }
}
```

**Limitation of this example:** Authorization is noted as a precondition, not implemented inside the snippet. `toRealPath()` checks the filesystem at call time, so if a path/symlink changes **between check and open**, a *time-of-check to time-of-use (TOCTOU)* race exists. Keep the store **unmodifiable by untrusted principals**, or use directory-handle-based open APIs with symlink/race controls (such as `SecureDirectoryStream` on supporting platforms) alongside proper OS permissions.

In production systems, prefer mapping ID → managed object key and streaming via storage APIs governed by IAM/resource permissions rather than loading entire files via `readAllBytes()` (which can exhaust memory on large files).

### When Business Logic Requires Relative Paths

If accepting subpaths like `subdir/report.pdf` is unavoidable:

- Clearly define valid path syntax, characters, and decoding rules.
- Reject **absolute** paths, NUL bytes, schema violations, and drive/UNC prefixes outside root.
- Resolve under a **trusted root**, normalize, and check boundaries with `Path` APIs.
- Resolve symlinks/real paths and verify the final file remains within the trusted root.
- Maintain least-privilege OS permissions; prevent untrusted users from altering links/paths between check and use.
- Always verify user **object read/write authorization**, not merely directory placement.

**Do not rely on blacklisting `../` as the sole defense.** The true invariant is that the resolved path and actual operation stay within granted scope.

## 11. Defending Uploads, Extraction, and File Writes

### Uploads

Recommended strategy for multipart uploads:

1. Separate **display name** from **storage name**.
2. Generate server-managed storage keys/filenames; never use header filenames directly as OS paths.
3. Verify the user has upload rights for the target collection/tenant.
4. Store in a least-privilege zone, never inside executable code or config directories.
5. Enforce size, count, and business content-type limits, scanning content as required.
6. Audit the created object, owner, timestamp, and internal storage location.

### Archive Extraction

For every entry, validate destination location **before writing**. Pseudocode pattern:

```text
destinationRoot = trustedExtractionDirectory

for each archiveEntry:
    check entry name/type/limits
    candidate = resolve(destinationRoot, entry.name)
    reject if absolute or escapes destinationRoot

    if entry is symbolic-link/hard-link or special file:
        reject unless strictly required and safely supported

    open destination safely under root
    write with size/count/time limits
```

In real implementations, `normalize + startsWith` at check time **is not enough** if directories/entries can change during extraction; design symlink and filesystem race defenses alongside *zip bomb* limits and creation permissions.

### Writing/Deleting/Moving Files

Mutating operations typically carry higher severity than reads. Design APIs around IDs and object policies, use server-managed paths/stores, require elevated authorization for admin actions, maintain backups/rollbacks where appropriate, and audit changes.

## 12. How Do Network Segmentation and Process Permissions Reduce Impact?

Path traversal sits at the **application ↔ filesystem** boundary, yet network defense layers still help contain attack chains and post-compromise activity.

| Layer | Role | Limitations |
|---|---|---|
| **WAF / reverse proxy** | Blocks anomalous HTTP patterns, enforces API schemas, rate limits | Does not replace internal real-path/file permissions |
| **Ingress firewall / DMZ** | Exposes only necessary public endpoints to Internet | Public endpoints can still contain app bugs |
| **Egress firewall** | Limits unexpected outbound connections if backend is abused | Does not prevent local file reads on the backend |
| **Network segmentation** | Prevents backend from reaching unnecessary data/management zones | Does not fix host filesystem flaws |
| **OS permissions / sandbox** | Restricts which files the process can read/write | Requires genuine least privilege and avoiding unneeded secret mounts |
| **Container / cloud IAM** | Restricts volume mounts, object buckets, secrets, and control-plane rights | IAM does not validate raw paths inside app code |
| **Authentication / authorization** | Determines user rights to specific documents/actions | Still requires path containment to avoid resource confusion |
| **IDS/IPS / EDR / SIEM** | Detects anomalous requests, file accesses, network activity | Alerts alone are not complete proof of exploitation |

For example, if the web service runs under an OS user permitted only to read `/srv/app/public/reports/` and barred from reading secret config files, traversal impact drops markedly. Simultaneously **avoid overly broad secret mounts**, avoid admin service accounts, restrict egress, and isolate admin zones.

In Kubernetes/cloud, read-only root filesystems, dedicated volume mounts, non-root users, seccomp/AppArmor/SELinux where supported, narrow IAM scopes, and NetworkPolicies provide defense in depth. No single setting guarantees path traversal cannot occur.

## 13. Logging and Detecting Path Traversal

A WAF or IDS can flag suspicious requests; application auditing verifies **actions on real resources**. Correlate via request ID/trace ID.

| Source | Useful Fields | Question Answered |
|---|---|---|
| **WAF** | Timestamp, rule ID, action, redacted URI/parameter, anomaly score, client metadata | Was the request blocked, challenged, or forwarded? |
| **Reverse proxy** | Route, normalized URI, upstream, HTTP status, request ID | Which backend received the forwarded request? |
| **Application** | Principal, document ID, validation decision, path policy result, authorization result | Which documents was the user permitted; what did the app deny? |
| **Filesystem/EDR** | Process identity, protected file path or asset ID, read/write action | Were out-of-scope files actually read/written? |
| **Cloud storage audit** | Principal, bucket/object, action, resource policy decision | Were unauthorized objects accessed? |
| **Firewall/IDS/IPS** | Session metadata, IP/port, rule ID, traffic indicators | Did unusual outbound connections follow the web event? |

### Indicators Requiring Investigation

- A client repeatedly submits parent-directory segments to download/write endpoints.
- Requests contain unusual encodings or normalization mismatches logged differently by WAF and backend.
- Spikes in `400`/`403`/`404` alongside WAF traversal detections on an endpoint; distinguish user mistakes from automated scanning.
- File service logs requests for resources outside the user's collection/tenant.
- A web process unexpectedly reads configuration, secret, or log paths outside business logic.
- Suspicious requests followed by unusual outbound or admin API activity (investigative correlation, not proof of causation).

**Never write raw tokens, cookies, sensitive file contents, or full upload bodies into general logs.** For potentially sensitive inputs, record only enough details for investigation and apply retention/access policies. Request IDs, rule IDs, normalized path classifications, and auth outcomes are usually safer and more useful than full payload dumps.

### Hypothetical Event Sample

```json
{
  "timestamp": "2026-11-28T08:15:00Z",
  "requestId": "req-demo-42",
  "method": "GET",
  "route": "/download",
  "wafRule": "TRAVERSAL-SCHEMA-001",
  "wafDecision": "BLOCK",
  "reason": "file parameter violates expected document ID format",
  "backendReached": false,
  "principal": "anonymous"
}
```

This is simulated data. Field names and whether `backendReached` can be logged depend on actual telemetry; never conclude “the backend was not accessed” solely from a standalone `BLOCK` log without checking ingress paths.

## 14. Deploying WAF Policies to Minimize False Positives

Enabling generic traversal rules in **full block mode** without testing can wrongly block valid apps handling relative paths or filenames with special characters.

Recommended workflow:

1. **Inventory file-handling endpoints:** download, upload, export, import, archive, templates, static files, previews.
2. **Define request contracts:** which endpoints accept only IDs, which accept plain filenames, and which truly accept subpaths.
3. **Select rules and transformations:** understand how the WAF engine decodes/normalizes and whether it inspects JSON/multipart/URL paths.
4. **Enable detection/monitor mode** if supported; collect events and classify false positives per route.
5. **Controlled verification:** valid requests succeed, schema-invalid inputs are rejected; WAF and backend audits match.
6. **Scoped blocking:** favor precise route/parameter rules and narrow owner-assigned exceptions over disabling whole rule groups.
7. **Staged rollout:** canary, monitor HTTP error rates, WAF hits, throughput, and user experience.
8. **Review:** update rule sets, address new findings, expire exceptions, and confirm backend path checks remain intact.

### Detection Mode vs. Prevention Mode

| Mode | Behavior | When Useful | Risk |
|---|---|---|---|
| **Detect / monitor** | Logs without necessarily blocking | Baselines, testing new rules, tracking false positives | Malicious requests may still reach backend |
| **Block / prevent** | Rejects matching requests | Validated policies with incident response plans | False blocks can disrupt the application |
| **Challenge / rate limit** | Applies verification step or throttles requests | Useful supplement against bots/automation | Does not replace authorization or path validation |

Not every WAF supports all modes. When measuring effectiveness, track **accurate classification of real traffic** and **backend behavior**, not merely alert counts.

## 15. Lab Scenario: Verifying a Download Endpoint

**Hypothetical environment:** `https://files.example.test` hosts a document download API. Filesystem root `/srv/app/public/reports` contains `summary.pdf`. A dummy file `/srv/app/public/internal/test.txt` sits outside the granted directory and holds no real secrets. Objective: ensure all requests from regular users retrieve only registered documents.

### Behavior-Level Test Suite

| Test Case | Lab Sample Input | Expected WAF/Application Behavior |
|---|---|---|
| Valid | `documentId=manual` | Permitted when authorized; returns corresponding document |
| Non-existent ID | `documentId=unknown` | No filesystem path leaked; returns appropriate error |
| Parent-directory input | `file=../internal/test.txt` | Must not read outside root; WAF may block, app must block |
| Encoded parent segment | `file=%2e%2e%2finternal%2ftest.txt` | Protection outcome unchanged despite parser/decoder differences |
| Absolute path | `file=/tmp/example.txt` | Must not read outside document store |
| Windows-style separator path | `file=..\internal\test.txt` | Must not escape scope on target platform |
| Symlink pointing outside root | Link intentionally created in lab | Application refuses to open file outside granted folder |
| Other user accesses valid but unauthorized ID | `documentId=private-42` | Denied by authorization even though path is safe |
| Valid HTTP request with unexpected query param | Parameter outside API contract | Clear schema rejection; never silently treated as a path |

These traversal-style inputs are presented strictly to **verify defensive logic on authorized systems**, not to probe external systems.

### Gherkin: Validating Both WAF and Backend

```gherkin
Feature: File download is isolated to authorized resources

  Scenario: Authorized user downloads a registered document
    Given a user allowed to read document "manual"
    When the user requests its download by document ID
    Then the service returns the registered document
    And an authorization audit event is recorded

  Scenario: Traversal-like input cannot read an internal test file
    Given a test file exists outside the allowed document root
    When a client submits a document parameter containing parent path components
    Then the WAF may block the malformed request
    And the backend must not return contents of the outside file
    And the denial is observable in authorized audit logs

  Scenario: A different encoding does not change the security invariant
    Given the API expects an opaque document ID
    When a client submits an encoded path instead of a valid document ID
    Then request validation rejects the unsupported format
    And no external file is accessed

  Scenario: Valid document ID never bypasses object authorization
    Given a document exists but belongs to another user
    When the current user requests that document ID
    Then the service denies access
    And no document bytes are disclosed
```

### Pass Criteria

- Files outside the granted area cannot be read, even across alternative path encodings.
- WAF enforces decisions per policy; backend remains secure when requests are forwarded.
- No alternative paths like private API endpoints or direct origin bypass necessary checks.
- Object authorization is enforced independently of path containment.
- Logs link requests across WAF/proxy/app without leaking sensitive data.
- Valid requests continue succeeding without elevated errors from overly broad rules.

## 16. Diagnosing When the WAF Blocks File Requests

| Symptom | Hypothesis | Investigation Path |
|---|---|---|
| `403` from WAF on filenames with special characters | Generic traversal rule false positive | Check rule ID, input field, transformations, route; define schema |
| No WAF alert, yet backend returns `403` | App rejected authorization or path validation | Inspect backend audit, user, document ID, and policy |
| URL works through Proxy A but fails through Proxy B | URL parsing/rewrite/decoding mismatch | Compare raw vs. normalized URI, backend routes, configurations |
| WAF blocks yet origin still sees access | Alternative ingress path or unlinked logs | Verify request ID, CDN/origin policy, network allowlists |
| After WAF update, many valid downloads fail | Overly broad rule or transform mismatch | Use detection mode/controlled rollback, narrow the rule |
| Upload endpoint fails on unusual path names | Multipart filename violates contract | Generate server-side storage names; keep display name separate |
| WAF allows and out-of-root file gets read | Backend lacks path checks or OS permissions are broad | Prioritize fixing app and restricting filesystem; assess impact |
| Fails only on Windows or inside containers | Different separators, symlinks, mounts, working dirs | Verify real filesystem behavior, Path APIs, and container volumes |
| Logs show many probes yet no data leaked | Likely scanning or blocked by WAF | Correlate responses, backend, and filesystem audits |
| App returns `500` on weird paths | Unhandled exception leaking error details | Return safe errors; never expose real paths/stack traces |

After any WAF rule update, distinguish **correct WAF block**, **correct backend block**, and **genuine application vulnerability**. A `403` status alone never identifies which layer decided. Always record request ID, route, policy version, timestamp, and exact ingress path.

## 17. Threat Modeling Path Traversal with STRIDE

Use STRIDE to place path traversal within the broader defense picture.

| Category | Related Example | Appropriate Control |
|---|---|---|
| **Spoofing** | Client/account impersonation accessing document routes | TLS, user/service authentication, session management |
| **Tampering** | File overwrite or archive entry escaping target folder | Server-managed paths, filesystem permissions, archive validation |
| **Repudiation** | Missing audit of who downloaded/deleted documents or edited rules | Audits with request/principal/resource ID, policy change logs |
| **Information Disclosure** | Accessing internal files outside public directory | Root containment, object authz, OS least privilege, WAF |
| **Denial of Service** | File operations exhausting resources or corrupting data | Quotas, resource limits, rate limits, write/delete permissions |
| **Elevation of Privilege** | Privileged component reading/writing files outside intended scope | Least privilege, service isolation, file and app permission checks |

In the threat model, explicitly state:

- **Actors:** unauthenticated users, low-privilege valid users, API partners, or compromised workloads.
- **Entry points:** `/download`, `/upload`, `/export`, import/archive jobs, or workers.
- **Boundaries:** client input → app path; service identity → filesystem/object storage.
- **Assets:** documents, configs, secrets, log files, other tenants' data.
- **Success condition:** actually reading/writing out-of-scope files or exposing unauthorized resources.
- **Mitigations:** migrate to resource IDs, path containment, authz, OS permissions, WAF, logging, and segmentation.
- **Evidence:** requests/responses, WAF decisions, application audits, file access audits.

### Sample Threat Statement

> An API lets users submit a filename to download. If the backend appends that name to a root folder without verifying the resolved path and document permissions, low-privilege users may request files outside the granted store, leaking data if the process has read access. Mitigate via a document-ID API, server-side mapping, object authorization, filesystem containment, and WAF schema rules; verify with tests for valid requests, unauthorized paths, and out-of-root files.

## 18. Incident Response Workflow for Suspected Path Traversal

1. **Confirm indicators:** record request ID, WAF rule/action, route, and timestamp; separate blocked requests from backend-processed requests.
2. **Preserve evidence:** proxy/WAF logs, app audits, file access audits, policy versions, and related artifacts per procedure; avoid pasting sensitive files into shared logs.
3. **Assess scope:** which endpoints accept raw paths; which file types the process can access; whether WAF bypass paths or internal paths exist.
4. **Confirm impact:** rely on file access audits and returned/modified data evidence, not merely requests containing `..`.
5. **Contain ongoing risk:** apply narrow WAF blocking rules with evidence, revoke unneeded paths, tighten filesystem rights, and rotate credentials if exposure is indicated.
6. **Fix root cause:** eliminate raw paths from APIs where possible; enforce backend path/authorization checks and audit all related file operations.
7. **Regression testing:** test valid inputs, root-escaping paths, symlinks, encodings, multi-tenant auth, and upload/archive handling; monitor false positives.
8. **Review defenses:** inspect firewalls/DMZ, runtime/container privileges, cloud IAM, log retention, rule updates, and SOC–developer coordination.

In real incidents, organizational policies govern security responsibilities, response, and notifications; this material provides a technical analysis framework only.

## 19. Common Misconceptions

**“WAF blocking `../` fixes path traversal.”** No. A WAF reduces suspicious requests, while the backend must still enforce file access boundaries. Other ingresses, encodings, or internal handlers may bypass the same WAF.

**“Calling `normalize()` is enough.”** Not always. Symlinks, mounts, filesystem permissions, and race conditions can make the final target differ from lexical checks. Enforce OS least privilege and avoid client-controlled paths.

**“If the path stays inside root, any user can download it.”** False. Files inside root may belong to other tenants or users; authorization must check the specific resource and principal.

**“The WAF inspects every file inside uploads/archives.”** Not automatically. Multipart parsing, archive extraction, body limits, and inspection depend on product, config, and visibility.

**“A WAF block log proves a successful attack.”** No. A rule match is a signal; verify backend execution, resources, and real impact.

**“Containers or private subnets make path traversal harmless.”** No. Container processes can still read mounted volumes, tokens, secrets, and IAM-accessible storage. Network segmentation does not replace filesystem permissions.

**“Replacing filenames with IDs solves everything automatically.”** It shrinks traversal surface, yet still requires object authorization, safe mapping, OS/IAM least privilege, error handling, and logging.

## 20. Applied Exercise with Solution

**Context:** An enterprise operates `document-api` behind a CDN/WAF and reverse proxy. The app exposes `/download?file=...`, stores documents on a volume, and runs under a service account that also has read access to app configuration files. The WAF runs generic traversal rules, but developers have not implemented final path validation on the backend. Logged-in users may only download documents belonging to their own project.

### Questions

1. Identify three primary trust boundaries and the assets to protect.
2. Why cannot a WAF rule matching `..` serve as the sole control?
3. Propose a redesigned API removing client control over paths.
4. Should a file with a valid path inside the volume belonging to another project be returned?
5. List three controls limiting impact if the backend has a bug.
6. Propose two negative tests and two log sources to correlate.

### Suggested Answers

**(1)** Client → WAF/proxy; proxy → backend; backend → filesystem/volume or object storage. Assets include project documents, configuration files, secrets, and audit data.

**(2)** Parse/decoding discrepancies, JSON/upload inputs, or non-WAF ingress paths may exist. The WAF also lacks awareness of symlinks and object authorization.

**(3)** Use `GET /documents/{documentId}/download`; the server looks up the document from trusted metadata, checks user/project authorization, then reads the server-managed path/object key.

**(4)** No. Staying inside the base folder is only **directory containment**; user/project authorization is also required.

**(5)** Drop process file-read privileges, avoid mounting unneeded secrets, isolate volumes, enforce least-privilege IAM; add egress restrictions to limit abuse impact and logging for detection.

**(6)** Test that traversal-like inputs cannot read dummy out-of-root files; test that User A cannot download Project B's document ID. Correlate WAF decisions with app/file access audits via request ID.

## 21. Path Traversal Defense Implementation Checklist

- [ ] Inventoried all endpoints/workers performing download, write, delete, list, extract, or file creation.
- [ ] APIs prefer **opaque resource IDs** over client-supplied paths where business logic permits.
- [ ] Backend checks principal permissions on every resource, not merely directory boundaries.
- [ ] Where paths are unavoidable, enforce strict schemas and handle absolute paths, normalization, real paths, symlinks, and TOCTOU.
- [ ] Upload filenames and archive entry paths are never used directly as storage destinations without validation.
- [ ] Processes run under least privilege; configs, secrets, and admin folders are not unnecessarily mounted or readable.
- [ ] WAF has route/parameter rules, accounts for transformations, and is tested across the full ingress chain.
- [ ] URL decoding/rewrite differences across CDN, WAF, reverse proxy, and backend have been audited.
- [ ] WAF policies include observation mode or canary/rollback plans to minimize false positives.
- [ ] Tested valid requests, root-escaping paths, URL encodings, symlinks, multi-tenancy, and archive extraction.
- [ ] WAF/proxy/app/file audits capture request IDs and allow/deny decisions without exposing secrets.
- [ ] DMZ, segmentation, egress firewalls, DNS, IDS/IPS, VPN, and cloud IAM operate as complementary layers.
- [ ] Assigned WAF rule owners, versioning, change tickets, rule-set update schedules, and incident response playbooks.

## Conclusion

**Path traversal** occurs when untrusted input becomes a file path or destination escaping granted bounds. A WAF aids visibility and blocks many anomalous HTTP patterns, yet the **most critical defense** is safe server-side resource mapping, final path containment, user authorization, and least-privilege process rights. Within a secure network architecture, the WAF works alongside firewalls, segmentation, DNS/VPN, IDS/IPS, monitoring, and cloud IAM to limit attack paths and blast radius when a component is compromised.

**References for deeper study:** OWASP *Path Traversal* and *File Upload Cheat Sheet*; OWASP *Core Rule Set (CRS)*; CWE-22 (*Improper Limitation of a Pathname to a Restricted Directory*), CWE-23 (*Relative Path Traversal*), CWE-36 (*Absolute Path Traversal*), CWE-59 (*Improper Link Resolution Before File Access*); NIST SP 800-41 Rev. 1 (*Guidelines on Firewalls and Firewall Policy*). Always verify normalization behavior, TLS termination, rule languages, filesystems, and runtimes against your actual platforms.
