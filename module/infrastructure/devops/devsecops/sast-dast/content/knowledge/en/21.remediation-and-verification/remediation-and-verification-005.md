# Controlling Network Destinations, Paths, and Files from External Data

## Lesson Objectives

Applications frequently receive URLs to fetch images, callback addresses to deliver webhooks, filenames to download, or archives to extract. When data from a client, partner, or queue is used directly as a **network destination** or a **read/write location on the filesystem**, the application can cross security boundaries the developer intended to enforce.

Representative risks include **server-side request forgery (SSRF)**, **path traversal**, out-of-scope file access, **Zip Slip**, and upload/download issues. The common thread: a value meant to be inert data causes the server to perform **an action using the server's own network or filesystem privileges**.

This lesson belongs to the **Remediation and Verification** chapter in the **DEVSECOPS_SAST_DAST** module. Per module objectives, we distinguish **SAST** scanning source code from **DAST** testing running applications, practice reading/verifying findings, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. Exercises use only authorized test environments and synthetic data; never send requests to real internal infrastructure or real sensitive files.

After this lesson, you can:

- Identify **source → propagation → sink** and **trust boundaries** for URLs, hostnames, filenames, directories, and object keys.
- Distinguish URL/scheme/host/port controls from **DNS/IP peers**, **redirects**, **egress firewalls**, and authorization.
- Explain why **blocking the string localhost, checking URLs with includes, or calling Path.normalize alone** is insufficient.
- Design safe APIs using **resource IDs, allowlists, server-generated URL templates, and server-side storage keys**.
- Handle symlinks, path canonicalization, TOCTOU races, uploads, archive extraction, and file/object permissions.
- Build regression tests using mock DNS/HTTP, synthetic canary files, SAST, and DAST in isolated staging.
- Write proportionate remediation evidence, distinguishing false positives and incomplete scans from verified fixed.

## 1. Trust Boundary: When Data Becomes a Privileged Action

Initially, a URL or filename is just a string of data. Risk emerges when the server passes it as an **argument to an API acting outside the application**, such as an HTTP client or filesystem driver.

~~~mermaid
flowchart LR
    A["Client / partner / stored data"] --> B["URL / host / filename / path"]
    B --> C{"Does server enforce policy & authz?"}
    C -->|No| D["HTTP client / filesystem API"]
    D --> E["May access unauthorized target/file"]
    C -->|Yes| F["Server-controlled ID or structure"]
    F --> G["Destination / root / egress policy"]
    G --> H["Bounded and audited operation"]
~~~

| Component | Network destination | Path/file |
| --- | --- | --- |
| **Source** | req.body.url, webhook URL, image URL in database | req.query.file, multipart originalFilename, archive entry |
| **Sink** | fetch, HTTP client, URLConnection, socket | Files.read/write, fs.open, unzip, object storage API |
| **Privilege** | Server/pod network egress, service identity | Read/write permissions on volume, container, bucket |
| **Boundary** | Scheme, host/IP/port, redirect, network policy, user | Storage root, owner/tenant, links, file type, quota |
| **Impact** | Calling internal services, leaking secrets, load, unwanted actions | File read, data overwrite, tenant leak, archive escape |

**A user permitted to supply an image is not necessarily permitted to make the server fetch arbitrary URLs.** A user permitted to download documents does not have the right to specify arbitrary paths readable by the web process.

## 2. SSRF: Network Destinations Must Be Policy-Driven

SSRF occurs when an untrusted party influences the destination of a **server-initiated** request beyond security intent. Impact depends on the server's network and privileges: probing networks, reaching internal-only endpoints, reading sensitive data, or invoking side-effecting operations. Do not automatically label every URL-fetch feature SSRF; evaluate **allowed destinations and actual controls**.

| Control | What must be guaranteed | What it does not protect alone |
| --- | --- | --- |
| **API contract** | Do not accept free-form URLs if only an asset ID is needed | Tenant rights and unintended networks |
| **Scheme** | HTTPS or explicitly allowed protocols | HTTPS can still reach internal IPs |
| **Hostname/origin** | Exact allowlist match after canonicalization | DNS may point to forbidden IPs |
| **Port** | Approved ports only | Right host on wrong service port can still be unsafe |
| **DNS/IP** | Actual peer outside private/link-local/blocked ranges | Check-once-then-connect has race risks |
| **Redirect** | Do not follow or revalidate every hop | Valid initial URL can redirect elsewhere |
| **Network egress** | Firewall/proxy blocks forbidden targets at network layer | Does not replace input validation and authz |
| **Client limits** | Timeout, byte cap, concurrency, TLS verification | Does not check tenant/resource rights |

**Preferred measure:** if a flow accesses only a known service, never accept full URLs from clients. Have the client send an **ID or business parameter**, while the server constructs the URL from a fixed base and uses a policy-enforcing HTTP adapter.

~~~mermaid
flowchart TD
    A["Resource fetch request"] --> B{"Can URL be replaced with resource ID?"}
    B -->|Yes| C["Server builds URL from trusted base"]
    B -->|No| D["Parse URL + allowlist scheme/host/port"]
    C --> E["HTTP client restricts redirects"]
    D --> E
    E --> F["Egress proxy/firewall validates peer"]
    F --> G["TLS hostname verification"]
    G --> H["Limit timeouts, bytes, and headers"]
    H --> I["Save/display content per authorization"]
~~~

## 3. Insecure Example: Fetching a Client-Supplied URL

The following Node.js/Express code **intentionally lacks controls for analysis**:

~~~javascript
app.post("/api/images/import", requireAuthenticatedUser, async (req, res) => {
  const remoteUrl = req.body.url; // SOURCE: client chooses address.

  // SINK: server initiates outbound request.
  const remote = await fetch(remoteUrl);
  const bytes = await remote.arrayBuffer();

  await imageStore.saveForUser(req.auth.userId, bytes);
  return res.status(201).json({ imported: true });
});
~~~

Questions to ask:

1. Who may call the endpoint? Are there per-tenant quotas and policies?
2. Does the client dictate **scheme, host, port, and path**?
3. Does the HTTP client automatically follow HTTP redirects?
4. Can DNS change the hostname to an internal destination?
5. Is outbound traffic from the pod/host constrained by an egress policy?
6. Are response size, content type, and timeouts bounded?
7. ArrayBuffer reads the entire payload into RAM—could that exhaust memory?

**There is no need to send requests to real metadata services or management networks to prove risk.** Use code review, HTTP mocks, egress deny logs, and an isolated lab network.

### Lower-Risk Design: Accept an Asset ID

~~~javascript
const ASSET_ORIGIN = "https://assets.example.test";

app.post("/api/images/import", requireAuthenticatedUser, async (req, res) => {
  const assetId = req.body.assetId;
  if (typeof assetId !== "string" ||
      !/^[a-zA-Z0-9_-]{1,64}$/.test(assetId)) {
    return res.status(400).json({ error: "Invalid asset ID" });
  }

  const url = new URL(
    "/catalog/" + encodeURIComponent(assetId) + "/image",
    ASSET_ORIGIN
  );

  // approvedAssetImporter is a team-built adapter that must
  // enforce timeout/size/redirect/TLS and network egress policies.
  const result = await approvedAssetImporter.fetchAndStore(
    url, req.auth.userId
  );
  return res.status(201).json({ assetId: result.assetId });
});
~~~

Asset ID is schema-validated, and the server builds the URL from a fixed origin. This example **does not prove complete SSRF immunity on its own**: the adapter must still control real connections, DNS/IPs, redirects, response limits, and read/save permissions.

## 4. When Business Logic Must Accept a URL: Parsing and Allowlisting

Webhooks or link previews sometimes must accept partner URLs. In that case, define a **feature-specific** policy: scheme, host, port, path, caller, tenant, request limits, and network controls.

~~~javascript
const ALLOWED_HOSTS = new Set([
  "images.partner.example.test",
  "media.partner.example.test"
]);

function parseApprovedPartnerUrl(raw) {
  if (typeof raw !== "string" || raw.length < 1 || raw.length > 2048) {
    return null;
  }

  try {
    const parsed = new URL(raw);
    if (parsed.protocol !== "https:") return null;
    if (parsed.username || parsed.password) return null;
    if (parsed.port && parsed.port !== "443") return null;
    if (!ALLOWED_HOSTS.has(parsed.hostname)) return null;
    parsed.hash = "";
    return parsed;
  } catch {
    return null;
  }
}
~~~

This is a **URL syntax/hostname filter** in JavaScript using mock **.test** hostnames. How URL parsers normalize hosts, IDN, trailing dots, default ports, and IP representations must be verified against the actual stack/runtime. If subdomains are allowed, enforce **label boundaries** and DNS ownership; never implicitly trust broad suffixes.

**Important:** this function does not yet defend against **DNS rebinding**, internal IPs, redirects, or an allowed hostname pointing to an unauthorized resource. **Egress enforcement** and connection-time destination checks are also required.

### Flawed Checking Pattern

~~~javascript
// INSECURE: substring may sit inside an attacker-controlled host/path.
if (rawUrl.includes("trusted.example.test")) {
  return fetch(rawUrl);
}
~~~

Always parse the URL and compare the **normalized hostname**, never checking with includes or string prefixes. Evaluate the URL **before the server opens a connection**, and keep policy active across redirects.

## 5. DNS, Real IPs, and DNS Rebinding

Address ranges commonly restricted in SSRF defenses include:

- **Loopback** and addresses routing back to the host itself.
- **Private IPv4**, **IPv6 unique-local**, and internal organizational networks.
- **Link-local**, metadata/infrastructure addresses, management networks, cluster networks.
- **Multicast**, unspecified, and policy-reserved/special-use ranges.
- **IPv4-mapped IPv6** and non-canonical IP representations.
- Internal systems assigned domain names yet unauthorized from this workload.

### Why Is a Single DNS Check Insufficient?

~~~text
T1: Application resolves hostname and checks the address.
T2: HTTP client/proxy resolves again later.
T3: Hostname may return a different IP at connect time.
T4: Connection may reach a policy-forbidden network destination.
~~~

This is **time-of-check/time-of-use** and a form of DNS rebinding risk. Enforce **actual peer IP at connect time** or route through a **configured egress proxy/firewall** enforcing policy upon opening sockets. If pinning IPs inside an HTTP adapter, handle **TLS SNI, certificate hostname verification, proxy routing, and A/AAAA records** accurately; never disable certificate verification to "fix DNS."

Never teach that calling a helper like isSiteLocalAddress or resolving DNS once before calling fetch(url) is enough. Special-use ranges and client connection mechanics can make that check incomplete or racy.

### Egress Policy Is an Independent Boundary

- Allow outbound traffic only to hosts/services genuinely required by the URL-handling workload.
- Block management, metadata, database, and control-plane networks outside explicit needs.
- Configure NetworkPolicy/security groups/proxies on the **actual running pod/host**, not merely developer laptops.
- Log denials with minimal metadata, avoiding tokens and query secrets.
- Test against **mock targets in a lab** and verify policy holds even when application code is flawed.

Network egress does not replace URL validation and authorization, yet bounds impact when a layer is bypassed.

## 6. Redirects and HTTP Resource Limits

An initially valid URL can return 301/302/307/308 pointing to a forbidden target. For user-supplied URLs, the simplest safe choice is to **disable automatic redirect following**. If following is required:

1. Cap hop count.
2. Re-parse/revalidate **scheme, host, and port** on every Location.
3. Enforce peer IP/egress policy on each connection.
4. Never forward Authorization/Cookie/internal headers to another origin.
5. Never change HTTP methods or send bodies to out-of-policy destinations.
6. Bound total duration and response size across the entire redirect chain.

| Additional defense | Purpose |
| --- | --- |
| Connection/overall timeout | Prevent hanging workers long-term |
| Byte limit and streaming | Prevent oversized responses exhausting RAM/disk |
| Content-type and format checks | Avoid treating HTML/active content as images via header alone |
| Rate/concurrency limits | Stop server load amplification |
| HTTP method/header allowlist | Avoid leaking secrets or triggering unintended actions |
| Retry budget | Avoid high load from retry storms |
| TLS hostname verification | Ensure connection reaches target with valid certificate |

**Resource exhaustion** and **SSRF** are distinct risks that often coexist. An allowed URL can still send huge payloads; a tiny HTTP request can still hit the wrong network.

## 7. Path Traversal: External Paths Turned into Read/Write Privileges

Path traversal occurs when external data influences a filesystem location outside the intended root or permissions. A typical case is **joining a client-sent filename** onto an existing directory and opening the file.

~~~javascript
// ERROR-PRONE CODE: for trust-boundary analysis only.
app.get("/api/documents/download", requireAuthenticatedUser, async (req, res) => {
  const name = req.query.name;
  const target = path.join(DOCUMENT_ROOT, name);
  return res.sendFile(target);
});
~~~

The path policy of **sendFile** can vary by options/configuration; check the docs for the framework version in use. Regardless, **path.join does not guarantee** a client-supplied name stays within contract or replace object authorization.

### Factors to Consider

| Input/characteristic | Why dangerous |
| --- | --- |
| Directory separators and parent segments | Can escape root after normalization |
| Absolute paths | Can shift target depending on API/path semantics |
| URL-encoded values | Gateways/frameworks may decode prior to use |
| Linux/Windows path semantics | Slash/backslash, drive letters, UNC, junctions differ |
| Unicode/canonicalization | One name can have multiple representations |
| Symlink/junction/reparse points | Path sits under root while real file lies outside |
| Collisions or special filenames | Overwrites, filesystem errors, or hitting unintended files |

**Blocking a character pattern like double dots and slashes is not a complete defense.** Design inputs for purpose and account for target filesystem semantics.

## 8. Preferred Remediation: Document ID → Server-Selected Storage Key

Instead of letting clients pass raw paths, accept a **document ID** and have the server check permissions before resolving the storage key:

~~~mermaid
flowchart LR
    A["Client sends documentId"] --> B["Validate ID format"]
    B --> C["Look up metadata by tenant/principal"]
    C --> D{"Permitted to read document?"}
    D -->|No| X["403/404, do not open file"]
    D -->|Yes| E["Server resolves approved storageKey"]
    E --> F["Least-privilege file/object storage"]
    F --> G["Bounded stream and audit"]
~~~

~~~javascript
async function downloadDocument(req, res) {
  const id = parseDocumentId(req.params.documentId);
  if (!id) return res.sendStatus(400);

  const doc = await documentRepository.findForTenant(
    id, req.auth.tenantId
  );
  if (!doc || !canReadDocument(req.auth, doc)) {
    return res.sendStatus(404); // 403/404 per policy.
  }

  // Storage key comes from server-controlled record, not query.path.
  const stream = await approvedStorage.openRead(doc.storageKey);
  return streamApprovedDocument(res, stream, doc);
}
~~~

**parseDocumentId**, **canReadDocument**, **approvedStorage**, and **streamApprovedDocument** are illustrative adapters, not built-in libraries. Real apps need authn, authz, stream error handling, content type, Content-Disposition, timeouts, and data retention policies.

**Hard-to-guess UUIDs do not replace object read authorization.** Also ensure metadata records or storageKey could never be arbitrarily updated by users in another endpoint.

## 9. Canonical Paths, Symlinks, and the Limits of normalize()

If business requirements compel filesystem path handling, establish a **server-configured** root and verify paths by **path components/canonical semantics**, not string prefixes.

~~~java
// INSECURE: string prefix comparison is not a directory containment check.
if (candidate.toString().startsWith(root.toString())) {
    return Files.readAllBytes(candidate);
}
~~~

For instance, root **/srv/docs** and path **/srv/docs-other/record** share a string prefix yet are different directories. **Path.startsWith(Path)** after normalization checks path components, yet still **does not block symlinks or races**.

### Java Example: Server-Generated Filename from ID

~~~java
// Illustrative code. Must verify owner/tenant before reading file.
Path storageRoot = Path.of("/srv/app-documents").toRealPath();
UUID documentId = UUID.fromString(requestedId);

// Server-dictated filename, accepting no arbitrary path separators.
Path candidate = storageRoot.resolve(documentId.toString() + ".bin")
    .normalize();

if (!candidate.startsWith(storageRoot)) {
    throw new SecurityException("File outside storage root");
}

try (SeekableByteChannel channel = Files.newByteChannel(
        candidate,
        Set.<OpenOption>of(StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS)
    )) {
    streamChannelToResponse(channel);
}
~~~

This example requires project imports and stream adapters. **LinkOption.NOFOLLOW_LINKS in this open call applies to the final element**, not automatically protecting all parent symlinks/junctions or TOCTOU. It is suitable only when **root and parent directories are managed by trusted system principals**, preventing untrusted actors from swapping entries.

### Why Does TOCTOU Matter?

~~~text
T1: Server validates a path under root.
T2: An actor with write access swaps an entry for a symlink/junction.
T3: Server opens the path and accesses a different target.
~~~

Reduce risk via **filesystem permissions**, separate storage per tenant/trust level, preventing users from modifying parent directories, and restricting link following; when the threat model allows attackers to alter entries, consider opening relative to directory handles via **SecureDirectoryStream** if supported by the provider, or OS-equivalent primitives. Never treat a single normalize() followed by readFile() as the complete defense.

## 10. Uploads: originalFilename Is Untrusted Metadata

Multipart uploads supply **original filename**, MIME Content-Type, and raw bytes from the client. None of these prove the file contains the declared format, and none may determine the storage path.

| Risk | Control strategy |
| --- | --- |
| Path traversal via filename | Generate random/server-side storage key; never use raw filename |
| File overwrite | Create-new/exclusive semantics and collision handling |
| Spoofed format | Allowlist file types; validate magic bytes/content when appropriate |
| Active content/malware | Quarantine, scan, serving policy before publishing |
| Oversized or too many files | Byte limits, quotas, streaming, timeouts, concurrency caps |
| Cross-tenant file download | Resource ID + owner/tenant authorization on download |
| Header injection via filename | Use proper Content-Disposition library; never concatenate raw headers |

Recommended workflow:

1. Authenticate/authorize upload permission by tenant and purpose.
2. Bound size, count, format, and quota.
3. Generate a dedicated **storage ID**, saving under a **non-directly-executable** area or tightly permissioned object storage.
4. Stream with limits instead of buffering whole files in RAM.
5. Verify actual content type and quarantine/malware-scan when needed.
6. Grant access only after passing processing policies.
7. Save originalFilename solely as display data requiring encoding, **never as a filesystem path**.
8. Serve downloads via metadata/authorization with controlled response headers.

Renaming extensions to .jpg or trusting Content-Type is insufficient: files can masquerade, carry active content, or contain polyglot data.

## 11. Extracting ZIP/TAR: Zip Slip, Symlinks, and Archive Bombs

Entry names inside archives are untrusted data. Using them verbatim as extraction targets lets an entry escape the extraction root.

~~~java
// RISKY PATTERN if entries and filesystem are uncontrolled.
Path output = extractRoot.resolve(zipEntry.getName());
writeEntry(zipInputStream, output);
~~~

A minimal check:

~~~java
Path root = extractRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(zipEntry.getName()).normalize();
if (!candidate.startsWith(root)) {
    throw new SecurityException("Archive entry outside extraction root");
}
~~~

**This condition is necessary yet insufficient.** It does not by itself stop symlink/hardlink entries, parent symlinks, overwrites, races, special filenames, or archive bombs.

More complete checklist:

- Extract into a **separate, empty sandbox directory** with least privilege.
- Reject absolute paths, root-escaping paths, and empty/invalid entries.
- Disallow link/special entries outside policy and prevent unexpected symlink following.
- Never overwrite existing files or application/config areas.
- Bound **entry count, uncompressed size, compression ratio, depth, duration, and resources**.
- Validate file types based on how extracted data will subsequently be used.
- Clean up quarantine on failure; never publish half-extracted data.

Extraction cannot be verified solely by HTTP status: inspect **filesystem state and resource limits** in a test environment.

## 12. Object Storage and Signed URLs Do Not Replace Authorization

Moving files to S3-compatible object storage avoids some local filesystem symlink risks, yet introduces other control points:

| Scenario | Risk | Control |
| --- | --- | --- |
| Client picks raw object key | Accessing prefixes or objects outside tenant | Server maps ID → key and checks owner/tenant |
| Overly permissive bucket/prefix | Private data exposed publicly | Least-privilege IAM/bucket policies, config audits |
| Presigned URL lives too long | Link forwarded, leaked in logs | Short TTL, scoped object/action; protect URLs |
| Worker maps object key to local path | Path traversal returns | Never use arbitrary keys as filesystem paths |
| Server fetches URL before uploading object | SSRF during import | Enforce destination and egress controls per network section |
| Data mis-cached/shared | Another user downloads object | Authorization, cache keys, and response policies |

**Presigned URLs are capabilities:** anyone holding a valid URL can exercise the signed read/write scope. Never store signed URLs in CI logs, ZAP History, tickets, or public reports without redaction/access limits.

### Distinguishing Storage Keys from Display Names

- **storageKey:** server-created and managed string used to access storage objects.
- **documentId:** client-supplied API identifier requiring permission checks.
- **originalFilename:** user-supplied metadata used solely for display/export naming after processing.
- **contentType:** verified media type aligned with serving semantics, not blindly copied from upload headers.

Merging these four concepts into one string easily causes traversal, overwrite, and authorization flaws.

## 13. SAST: Finding Network/File Sinks with Semgrep and CodeQL

**SAST** locates where untrusted data enters APIs opening network requests or reading/writing files; it prompts control inspection. Never label every fetch or Files.read call a vulnerability: **evidence must include data provenance and applied policies**.

### 13.1. Source–Sinks to Inspect

| Stack | Common sources | Sinks or review points |
| --- | --- | --- |
| Node.js/Express | req.body.url, req.query.path, webhook payloads | fetch, axios, http.request, fs.open/readFile/writeFile |
| Java/Spring | @RequestParam URL/path, MultipartFile.getOriginalFilename | HttpClient.send, URL.openConnection, Files.read/write, ZipInputStream |
| Python web | request.args, request.json, archive entries | requests, urllib, open, pathlib, extractall |
| Async workers | queue messages, DB-stored URLs, task inputs | Network clients, download helpers, file processors |
| Storage layer | raw object keys, document IDs, metadata | getObject/putObject, presign URLs, local file copies |

### 13.2. Illustrative Structural Semgrep Rule

~~~yaml
rules:
  - id: demo.javascript.client-url-to-fetch
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      req.body.url data is passed directly to fetch.
      Review URL policy, DNS/IP, redirects, egress, and permissions.
    pattern: fetch(req.body.url)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-918: Server-Side Request Forgery"

  - id: demo.javascript.client-path-to-file
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Client path is used directly to read a file.
      Verify storage ID, root, symlinks, and authorization.
    pattern: fs.readFileSync(req.query.path)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-22: Improper Limitation of a Pathname to a Restricted Directory"
~~~

**These are very narrow educational rules**: they miss intermediate variables, framework wrappers, promises, async APIs, and other URL/path construction forms; they can also match code where trusted middleware already replaced the source. Do not gate blocking CI on all warnings before checking syntax, coverage, and false positives against your actual Semgrep version.

### 13.3. CodeQL and Dataflow Modeling

A relevant CodeQL report may show:

1. **Source:** values from body/query/header, queues, stored URLs, archive metadata.
2. **Propagation:** variable assignments, URL parsing, path joining, helper/service calls.
3. **Sink:** socket/request initiation, file open, file write, or archive extraction.
4. **Guard/barrier:** allowlists, authorization, ID mappings, egress adapters, or secure file-open APIs if the query models them.

Do not cite a static trace as proof that internal IPs were accessed or secret files were opened on production. Engines sometimes fail to model proxies, TLS/DNS, symlinks, native libraries, or policy layers; supplement with review and integration tests. Conversely, a function named **safeUrl** is not automatically a sanitizer: read its implementation.

### 13.4. Triaging an SAST Finding

~~~text
Tool       : Semgrep / CodeQL (example)
Rule       : possible-client-controlled-network-destination
File       : src/routes/images.js:28
Source     : req.body.url
Sink       : fetch(remoteUrl)
Severity   : tool-defined
Commit     : example-revision
Status     : needs-review
~~~

Ask step by step:

- Is the source still client-controlled at the sink?
- Did the server replace the URL with a trusted structure or ID mapping?
- Are allowlists and authorization enforced in the caller/service?
- How does the HTTP client handle redirects and DNS resolution/IP shifts?
- Does the egress firewall/proxy enforce on the actual workload?
- Do data/roles/feature flags alter paths?
- Is this a true positive, false positive, or lacking evidence?
- Has the fix been unit/integration tested and re-scanned on the exact commit?

A match can be a **review signal** without proving SSRF. Conversely, zero detections do not prove code safety: inspect language support, rule coverage, wrappers, and build/extractor errors.

## 14. DAST with OWASP ZAP: Designing Non-Impacting Verification

**DAST** verifies runtime behavior and HTTP responses. For SSRF, path traversal, or file upload, uncontrolled active scans can touch network services or out-of-scope files. Therefore, labs require **isolated environments, mock destinations, synthetic data, and stop conditions**.

### 14.1. Preconditions

- Approved scope: staging host, methods, endpoints, roles, schedule, and permitted actions.
- Mock HTTP servers for **valid destinations** and **policy-protected destinations** inside the lab.
- Network egress policy allowing requests only to approved mock destinations.
- Synthetic canary directories/files—never real system files.
- Test accounts for tenant A/B, quotas, and observable logs.
- RPS/concurrency/request/timeout budgets and stop conditions on 429/5xx or network/DB saturation.
- Redaction of cookies, Authorization headers, signed URLs, and sensitive data before exporting artifacts.
- Never follow redirects out of scope, even if responses return unexpected Location headers.

### 14.2. Network Destination Test Matrix

| Case | Lab input/fixture | Expected |
| --- | --- | --- |
| N-01 | Permitted asset ID on mock CDN | Opens request only to approved endpoint |
| N-02 | URL with disallowed scheme | Rejected before network activity |
| N-03 | Host outside allowlist | Rejected, no connection opened |
| N-04 | URL with userinfo or off-policy port | Rejected |
| N-05 | Valid mock host redirects to forbidden mock host | Does not follow off-policy redirect |
| N-06 | Lab DNS simulates hostname shifting to mock protected range | Egress blocks connection |
| N-07 | Oversized/slow mock response | Aborts within size/timeout budget |
| N-08 | Asset ID belonging to another tenant | Blocked by object authorization |

ZAP helps capture HTTP traffic, yet **cannot see peer IPs, egress verdicts, or mock service state on its own**. Combine integration tests and egress/mock-server logs to prove outbound requests did or did not occur.

### 14.3. File and Archive Test Matrix

| Case | Fixture | Expected |
| --- | --- | --- |
| F-01 | Valid document ID owned by user A | Exact synthetic file, right type/size |
| F-02 | Malformed or nonexistent ID | Rejected, leaks no physical path |
| F-03 | Tenant B's ID used with A's token | Rejected, does not read B's file |
| F-04 | Raw path/separator input outside schema | Rejected before opening file |
| F-05 | Symlink in lab dir pointing to protected canary file | Must not read canary file |
| F-06 | ZIP entry with path outside extract root | Creates no files outside approved lab area |
| F-07 | Archive exceeding lab entry/size caps | Stops per quota and cleans quarantine |
| F-08 | Upload with originalFilename matching another file | Server generates new key, no overwrite |
| F-09 | Download filename with unusual characters | Valid Content-Disposition, no header injection |

**Never symlink to real secrets or real cloud metadata endpoints.** Use synthetic canaries/targets within lab scope. When testing traversal, verify **filesystem state**, not just HTTP 400/403.

### 14.4. ZAP Support and Limitations

ZAP helps record requests/responses, import OpenAPI specs, spider in-scope endpoints, and run approved rules. However:

- Passive scans inspect observed messages; they do not prove filesystem containment.
- Active scans send many requests and can impact download/upload endpoints; run only within approved scope.
- Browser flows or API authentication must hold proper roles; streams of 401/403 are not a security pass.
- Testing real DNS/peer SSRF controls requires network integration tests outside ZAP.
- Symlink/TOCTOU races require filesystem testing on the lab's actual platform.

**Zero ZAP findings does not automatically dismiss SAST findings**; coverage, versions, and rule support must be assessed independently.

## 15. Unit Testing URL Policy

Extract URL validation into a pure function to test invalid cases **without opening network sockets**.

~~~javascript
describe("parseApprovedPartnerUrl", () => {
  test("accepts explicitly listed HTTPS hostname", () => {
    const result = parseApprovedPartnerUrl(
      "https://images.partner.example.test/gallery/42"
    );
    expect(result).not.toBeNull();
    expect(result.hostname).toBe("images.partner.example.test");
  });

  test("rejects unlisted host, http and URL credentials", () => {
    expect(parseApprovedPartnerUrl(
      "https://outside.example.test/item"
    )).toBeNull();
    expect(parseApprovedPartnerUrl(
      "http://images.partner.example.test/item"
    )).toBeNull();
    expect(parseApprovedPartnerUrl(
      "https://user:secret@images.partner.example.test/item"
    )).toBeNull();
  });

  test("rejects unapproved port", () => {
    expect(parseApprovedPartnerUrl(
      "https://images.partner.example.test:8443/item"
    )).toBeNull();
  });
});
~~~

All hostnames use the **.test** mock domain. This test verifies **parser/allowlist** only, not live connections. Add integration tests:

- HTTP client does not automatically follow forbidden redirects.
- Egress proxy rejects mock protected destinations.
- DNS/peer policy operates in the actual runtime.
- Timeouts and response byte limits are enforced.
- Private tokens/headers are never sent to external origins.
- Principals and tenants cannot invoke out-of-scope resources.

## 16. Regression Tests for Document IDs and Filesystems

### 16.1. Document Download Contract Test

~~~text
Given : user A owns document ID doc-a in test storage
When  : GET /api/documents/doc-a
Then  : returns only doc-a content and approved metadata

Given : user A does not own document ID doc-b
When  : GET /api/documents/doc-b
Then  : denied; file B is never read

Given : input contains a raw path instead of valid ID
When  : calling download endpoint
Then  : schema rejects before opening filesystem handle
~~~

### 16.2. Unit/Integration Checks Required

- Valid IDs map to server-owned storage keys.
- IDs with slashes, backslashes, control characters, or invalid lengths are rejected.
- originalFilename is never used to determine storage paths.
- Files in another tenant cannot be read even when the ID is known.
- Symlink/junction and race behavior verified on the target filesystem where needed.
- Archive extraction creates no files outside root and respects quotas.
- Side effects never occur before the server returns an error.

A lone HTTP 403 does not prove **no unauthorized file was opened** if code performed the operation prior to rejecting. Use audits or fixture-only instrumentation to verify critical conditions.

## 17. Reading Findings and Drawing Proportionate Conclusions

Example SAST alert:

~~~text
Tool       : Semgrep
Rule       : demo.javascript.client-url-to-fetch
File       : src/routes/images.js:24
Evidence   : fetch(req.body.url)
Commit     : sample-commit
Verdict    : needs-review
~~~

| Verdict | Evidence required |
| --- | --- |
| **True positive** | Client controls network destination against policy and server executes request in lab |
| **False positive** | Server replaces input with trusted URL and egress/redirects are properly controlled, backed by tests |
| **Needs information** | Unclear middleware, HTTP adapter, peer IP, or proxy policy |
| **Not applicable** | Code does not run in evaluated deployment, backed by build evidence |
| **Duplicate** | CodeQL and Semgrep report same source–sink/root cause on same commit |
| **Risk accepted** | Real issue accepted by authorized owner with expiration and scope |

**False positive differs from low risk.** SSRF reaching only an internal service can still be a true positive if against policy; priority reflects privilege and impact. Conversely, never call something "confirmed SSRF" just from seeing fetch(req.body.url) without understanding guards and egress.

### A Useful Remediation Ticket

~~~text
Title            : Client-controlled URL reaches image importer
Category         : Possible SSRF / CWE-918
Source           : Semgrep and code review
Revision         : example-before-sha
Location         : src/routes/images.js:24
Observed         : Request body URL passed to network adapter
Not established  : No unauthorized runtime connection demonstrated
Root cause       : Destination not constrained at application boundary
Recommendation   : Accept asset ID, fixed base, restrict redirects and egress
Owner            : media-platform
Regression       : URL policy, mock redirect/peer IP, resource caps, authz
Retest target    : isolated staging built from fixed commit
Status           : needs verification
~~~

HTTP/egress evidence must be **redacted**. Tickets must never hold real tokens, private network addresses, signed URLs, or customer file contents.

## 18. Root-Cause Fixes Instead of Silencing Scanners

| Finding | Weak measure | Sustainable fix |
| --- | --- | --- |
| Client-chosen SSRF URL | Block only literal localhost | Server-owned URL/ID, exact allowlist, redirects/IP/egress |
| DNS rebinding | Resolve once then re-fetch hostname | Enforce peer destination at connect or egress |
| Redirect to forbidden host | Validate only initial URL | Disable follow or validate every hop |
| Path traversal | Strip only `..` and slashes | ID→key, object authz, filesystem containment |
| Symlink escape | Call Path.normalize() only | Immutable parent/root; secure file-open semantics |
| Upload filename | Replace slash characters | Random key, quarantine, no overwrite, file validation |
| Zip Slip | Check root string prefix only | Path components, links policy, exclusive writes, quotas |
| Cross-tenant file | Rely on hard-to-guess UUID | Owner/tenant authorization before opening |
| Fetch overload | Increase memory | Streaming, timeouts, byte budgets, concurrency |
| SAST keeps alerting | Disable rule repo-wide | Verify source–sink, fix root cause, and retest |

**Blocking one test payload is not a general fix.** The objective is transforming the URL/path privilege model: clients may only request granted resources, while the server controls destinations and usage across all call paths.

## 19. Integrating into CI/CD

~~~mermaid
flowchart LR
    A["PR / commit"] --> B["Semgrep + CodeQL SAST"]
    B --> C["URL/path unit tests"]
    C --> D["Build + image/config"]
    D --> E["Deploy isolated staging"]
    E --> F["Mock egress + file/archive integration"]
    F --> G["ZAP/API tests in scope"]
    G --> H["Triage evidence/coverage"]
    H --> I{"Policy gate"}
    I -->|Needs fix| J["Fix + retest"]
    J --> A
    I -->|Pass| K["Report, cleanup, and release"]
~~~

| Step | What to verify | Evidence |
| --- | --- | --- |
| PR/SAST | URL/file sinks, untrusted sources, rule coverage | Commit, rule ID, file/line, trace |
| Unit | Policy parser, ID mapping, filenames, and quotas | Input–expected allow/deny |
| Integration | DNS/egress/redirects, filesystem, symlinks, and ZIP | Mock logs, peer IP denials, canary state |
| Build/deploy | Right image/config/network/volume permissions | Digest, policy revision, environment |
| DAST | Endpoint, role, scope, request/response, and side effects | Secret-redacted ZAP/API report |
| Triage | Root cause, risk, false positives, owner | Ticket + evidence refs |
| Retest | Flaw gone in fix and related callers | Tests, deploy ID, coverage |

### Statuses That Must Stay Separate

- **COMPLETED_NO_FINDINGS:** no alerts within inspected scope; does not certify whole-system safety.
- **COMPLETED_WITH_FINDINGS:** findings present needing triage.
- **INCOMPLETE_SAST_COVERAGE:** files/languages/rules were not analyzed.
- **INCOMPLETE_DAST_AUTH/SCOPE:** failed to reach target endpoints or roles.
- **FAILED_TOOL_OR_ENV:** scanner, egress mock, storage, or environment failed; never mark pass.
- **STOPPED_FOR_SAFETY:** halted due to out-of-scope outbound call, unexpected file change, or overload.
- **FIXED_PENDING_RETEST:** fixed in code, not yet verified in running target.
- **VERIFIED_FIXED:** unit/integration/DAST and code review verified fix within defined scope.
- **RISK_ACCEPTED:** authorized exception with bounds and expiration date.

A clean Semgrep build without running egress policy tests **is not complete SSRF verification**; a zero-finding ZAP scan with broken auth is likewise incomplete.

## 20. Scenario Exercise

A staging service exposes four endpoints:

- POST /api/thumbnails/import: imports an image from a URL.
- GET /api/documents/{id}: downloads a tenant document.
- POST /api/documents/upload: uploads a file with originalFilename.
- POST /api/archives/extract: processes a partner ZIP.

Code samples:

~~~javascript
// A: client chooses network destination.
const remote = await fetch(req.body.remoteUrl);

// B: uses raw filename to open file.
const filePath = path.join(DOCUMENT_ROOT, req.query.filename);

// C: ID used to look up metadata without tenant check.
const metadata = await repo.findById(req.params.id);
return storage.openRead(metadata.storageKey);
~~~

~~~java
// D: archive entry name enters extraction path.
Path destination = extractRoot.resolve(entry.getName());
writeEntry(stream, destination);
~~~

### Questions

1. What risk does A pose? Why is allowing HTTPS alone insufficient?
2. Is B safe if path.join or normalize() is used?
3. Does C represent path traversal or an authorization flaw? Why can a valid ID still be dangerous?
4. What risk does D carry and what limits are needed beyond path checks?
5. Design tests proving the fix without touching real internal services or real files.
6. What parts do Semgrep, CodeQL, and ZAP assist with, and what can they miss?

### Reference Answers

**1.** A can lead to SSRF. HTTPS specifies only scheme; host, peer IP, redirects, egress, permissions, and resource limits must all be controlled. Prefer accepting an asset ID over a URL.

**2.** No. Join/normalize do not protect against escapes, symlinks, races, or missing object authorization. Use ID→server-owned storage keys and proper filesystem permissions.

**3.** C is primarily **broken object-level authorization** if another tenant's document is returned. It is not necessarily traversal since the client does not pick a raw path. Look up metadata and enforce authorization by principal/tenant.

**4.** D can cause **Zip Slip**; beyond path containment, enforce links policy, overwrite protection, unpacked byte counts, entry caps, depth limits, and quarantine.

**5.** Use a mock CDN, mock protected service, tenant A/B, synthetic canary files, synthetic ZIPs, and small quotas in an authorized lab. Verify egress logs and file/database state, not just HTTP 400.

**6.** Semgrep/CodeQL locate source→network/file sinks; ZAP/API tests observe runtime. Both can miss DNS rebinding, symlink races, unscanned modules, mismatched data/roles, or infrastructure policies without integration tests.

### Extended Practice

Write a **test plan** with columns:

~~~text
Case ID | Source | Sink | Boundary/authorization
Allowed input | Denied input | Mock/fixture
Expected HTTP result | Expected network/file side effect
Evidence | Owner | Retest revision
~~~

Every case needs **side-effect expectations**. For instance, a rejected request must produce **0 outbound connections to the mock protected target** or **0 files created outside extract root**, not merely return 403.

## 21. Common Mistakes

| Mistake | Why dangerous | Correct approach |
| --- | --- | --- |
| Blocking only literal localhost | Misses hostnames, IPv6, and other ranges | Exact URL policy + peer/egress enforcement |
| Checking hostnames via includes | Matches fake subdomains or paths | Parse URL and exact normalized hostname |
| Validating only initial URL | Redirects to forbidden host | Disable follow or validate every hop |
| Resolving once then fetch(url) | Request may re-lookup DNS | Enforce at connect/proxy |
| Treating TLS as proof of safe destination | TLS does not constrain network target | Enforce both TLS and destination/egress policy |
| Authenticating caller only | User can still instruct server to read wrong resource | Authorize by action/object/tenant |
| Comparing paths by string prefix | Sibling directories also match | Path components and canonical semantics |
| Normalizing path only | Does not solve symlinks/TOCTOU | Secure storage boundaries/file-open APIs |
| Using originalFilename as storage path | Traversal/overwrites and collisions | Server-generated keys and quarantine |
| Trusting upload Content-Type | Client can spoof headers | Format/content validation |
| Checking only entry names on ZIP extract | Symlinks, overwrites, archive bombs | Sandbox, links policy, quotas |
| Replacing authz with hard-to-guess UUIDs | Cross-tenant document leaks | Owner/tenant checks |
| Scanning out-of-scope endpoints to verify | Exceeds authorization or causes impact | Mock lab and approved scan scope |
| Assuming 403 means zero side effects | Network/file call may have run before error | Verify mock logs/canaries |
| Treating "0 findings" as fixed | Scanner may never have reached the sink | Code review + regression + coverage |

## 22. Verification Checklist Before Closing Findings

**Network destinations**

- [ ] URL sources, HTTP clients, and all callers identified.
- [ ] Evaluated replacing free-form URLs with IDs or server-owned templates.
- [ ] Parsed and verified scheme/host/port accurately for the actual stack.
- [ ] Redirect policy defined and enforced across every hop.
- [ ] Egress controls peer IPs, DNS, and prohibited networks.
- [ ] TLS, timeouts, byte caps, HTTP methods/headers, and quotas verified.
- [ ] Only mock destinations used in authorized test environments.

**Filesystem**

- [ ] Raw paths/originalFilename never used as storage paths.
- [ ] Resource ID looked up and owner/tenant authorized before opening files.
- [ ] Storage root/parent permissions and keys server-managed.
- [ ] Symlinks, junctions, races, and TOCTOU evaluated per threat model.
- [ ] Uploads enforce byte/type/quarantine limits and overwrite protection.
- [ ] Archives enforce path/link/entry count/size/depth limits.
- [ ] Signed URLs/object keys remain unexposed with appropriate TTLs/permissions.

**SAST, DAST, CI/CD**

- [ ] Rule/tool versions, commits/deployments, roles, scope, and redacted evidence saved.
- [ ] Real source→sinks and guards inspected, not just sanitizer names.
- [ ] Unit tests exist for URL policies, storage IDs, and filename schemas.
- [ ] Integration tests exist for egress/DNS/redirects and file canaries/archives in lab.
- [ ] ZAP/API tests ran against authorized hosts/roles/methods within scope.
- [ ] True/false positive or needs-information verdicts justified.
- [ ] Fixes/retests verified on exact revision and all related callers.
- [ ] Incomplete scans/tool failures/safety stops never marked PASS.
- [ ] Owner, priority, remediation plan, and time-bound exceptions recorded.

## Key Takeaways

**External data must never autonomously decide where the server connects or which files the server reads/writes.** For networks, prefer **server-owned destinations**, semantically sound URL allowlists, redirect controls, peer DNS/IP enforcement, and egress policies. For files, prefer **document ID → server-generated storage key**, principal/tenant authorization, storage root containment, symlink/TOCTOU controls, and safe upload/archive handling. **Blocking one string, calling normalize(), or running one clean scan does not prove remediation.** Use Semgrep/CodeQL to trace source–sink paths, ZAP/API tests to observe runtime, and integration tests to prove network/filesystem boundaries, recording both results and coverage in CI/CD.
