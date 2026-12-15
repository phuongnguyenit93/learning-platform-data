# Request Size Limits in Web Application Firewalls: Limiting HTTP Request Size

## 1. What Is a Request Size Limit?

A **request size limit** is a mechanism that sets thresholds on the size of an **HTTP request** a defense layer or server is allowed to accept, buffer, inspect, or forward. Limits can apply to the request line and URI, HTTP headers, the request body, uploaded files, form data, or the decompressed/decoded data size. Individual appliances and platforms may support different limit types.

In the **Web application firewall** chapter of the **SECURITY_NETWORK_SECURITY** module, request size limits are one component of defense in depth against excessive resource consumption, malformed request handling, and content-inspection blind spots. They must be coordinated with firewalls, network segmentation, authentication, IDS/IPS monitoring, reverse proxies, rate limiting, and application controls. A WAF governs only the HTTP traffic it sees; a VPN, L3/L4 firewall, or DNS filter does not inherently enforce equivalent HTTP content size limits.

For example, an API receiving typical JSON orders stays below a few tens of KiB, whereas a file-upload endpoint may need to permit tens of MiB. Applying a single threshold across every path leads to one of two problems: a limit set too high exposes regular APIs to unnecessary payloads, while a limit set too low prevents users from uploading valid files.

**Learning objectives:**

1. Distinguish HTTP request size limits from rate limits, processing timeouts, and memory limits.
2. Identify exactly which part of a request is being measured, including uploads, multipart, streaming, compressed payloads, and HTTP/2 or HTTP/3.
3. Understand the difference between **acceptance/blocking limits** and **the content range the WAF actually inspects**.
4. Establish thresholds grounded in API characteristics, business needs, resources, and risk matrices.
5. Diagnose 413, 414, and 431 errors as well as inconsistencies across CDN, WAF, reverse proxy, ingress, and application.
6. Verify policy effectiveness in a lab and monitor false positives before wide rollout.

## 2. Why Are Request Size Limits a Security Control?

Every HTTP request consumes resources to receive network bytes, manage connections, allocate memory, write buffers or temp files, decompress, parse formats, evaluate security rules, and forward to the application.

| Risk | Potential Impact | Role of Request Size Limits |
| --- | --- | --- |
| Body far larger than API function requires | Increases memory, I/O, CPU, latency, and operational cost | Blocks before business logic layers must receive full payloads |
| Anomalous headers or URI | Raises parsing cost, buffer pressure, or triggers parser bugs | Caps headers/URIs via appropriate thresholds and rules |
| Oversized uploaded files | Consumes bandwidth, buffers, temp storage, and file scanners | Constrains request size, file count, and per-file size |
| Compressed data expanding massively during processing | Post-decompression data consumes far more resources than wire bytes | Evaluates post-decompression thresholds and extractor resource caps |
| WAF inspects only part of the body | Content past the inspection window goes unassessed by body-dependent rules | Defines action when body exceeds inspection limit; avoids silent pass-through |
| High volume of small requests | Can exhaust connection limits or processing capacity | Combine with rate limiting, concurrency limits, timeouts; size limits alone are insufficient |

**Illustrative capacity calculation:** if a component buffers an entire 4 MiB body in RAM and handles 200 similar requests concurrently, the body copies alone equal **800 MiB** (4 × 200), before counting headers, connections, decompressed data, multi-layer buffers, and application overhead. Not every system buffers full bodies in RAM; streaming or temp-file spooling carries different resource profiles. This figure illustrates why **size × concurrent requests × buffer copies** all matter.

Request size limits shrink the resource-exhaustion surface, but **they do not guarantee protection against all DoS/DDoS**. Attackers can send floods of tiny requests, hold slow connections open, or trigger expensive business logic. Other limit layers and contextual monitoring are required.

## 3. What Sizes Exist Inside an HTTP Request?

A simple request can be pictured as follows:

~~~http
POST /api/orders HTTP/1.1
Host: app.lab.test
Content-Type: application/json
Content-Length: 37
Authorization: Bearer [redacted]

{"items":[{"sku":"A1","quantity":1}]}
~~~

This is **illustrative data**, not a real request. Address examples in this lesson use documentation and lab domains; never put real tokens into documentation or logs.

Components to distinguish:

| Component | What to Limit? | Example Scenario |
| --- | --- | --- |
| Request line / request target | Path length, query string, request target | URL carrying a huge query string |
| Single header field | Size of each individual field | Oversized Cookie or Authorization header |
| Entire header section | Total header size | Many small headers summing to a large block |
| Request body | Number of content bytes accepted | JSON, XML, forms, binary payloads |
| Non-file parts in multipart | Text fields or metadata | Large parameters accompanying a file upload |
| Files and entire multipart | Per-file size, file count, total body including boundaries/metadata | Uploading multiple files in one request |
| Post-decompression/decoding content | Expanded size during processing | Compressed payload small on the wire |
| Elements inside the body | Key count, array elements, nesting depth, per-field length | Deeply nested JSON objects |

**Header and body limits are separate.** A 10 MiB body limit does not mean the system accepts a 10 MiB header. Likewise, a per-file size cap does not automatically bound the total number of files in a request.

### 3.1. Common Units

- **Byte (B):** base unit; **KiB = 1,024 bytes**, **MiB = 1,048,576 bytes**.
- **KB/MB:** sometimes used in base 1,000; product documentation may follow different conventions.
- Some configuration directives use suffixes like **k** or **m** per software convention; never guess from “MB” in business specs.
- Each layer should clarify whether limits measure **wire bytes**, **body bytes**, **decoded bytes**, or **parsed values**.

For instance, putting a 20 MiB file into a multipart form can push the total HTTP body **above 20 MiB** due to boundaries, part headers, and extra fields. If the total body cap is exactly 20 MiB, a 20 MiB file will be rejected even though the file itself fits the business rule.

### 3.2. `Content-Length` and `Transfer-Encoding`

In HTTP/1.1, clients can declare body size via **`Content-Length`** or use chunked transfer encoding where applicable. **Never treat `Content-Length` as the sole trustworthy proof**: appliances must enforce valid framing and count actual received bytes.

In HTTP/2 and HTTP/3, data travels inside frames/streams using mechanisms different from HTTP/1.1. An application-level request still has a body needing limits, yet **individual frame size is not the total request size**. When intermediary layers translate HTTP versions, request boundary interpretation must stay consistent to avoid inspection and forwarding discrepancies.

Resolving conflicting length-delimiting headers, protocol translations, and request normalization must obey HTTP standards and strict parser rules. Never “fix” parser mismatches merely by raising body limits.

### 3.3. Compression, Encoding, and Data Formats

A compressed body can be tiny on the wire yet expand dramatically when decompressed by the application. Consider:

1. **Pre-decompression limit** on received bytes.
2. **Post-decompression output limit** where supported by the application or gateway.
3. Limits on **compression ratio, nesting depth, time, and CPU** in file/format handlers where appropriate.
4. Inspecting the same data representation the application actually consumes, avoiding cases where the WAF sees only compressed bytes while the backend parses decompressed payloads.

For JSON, XML, or multipart, checking total byte count alone is insufficient: a small payload in bytes can still carry excessive elements, deep nesting, or costly structures. Parsers and applications also need **schema validation** and structural quotas.

## 4. Where to Enforce Limits in a Web Architecture

~~~mermaid
flowchart LR
    C[Client] --> CDN[CDN / Edge]
    CDN --> WAF[WAF]
    WAF --> RP[Reverse proxy / Ingress]
    RP --> APP[API / Web app]
    APP --> STORE[Object storage / Database]
~~~

In practice, the WAF may reside **inside the CDN, reverse proxy, ingress, or a cloud service**, rather than as a separate appliance. The diagram illustrates **functional layers** for analyzing limits.

| Layer | What It Can Control | Operational Questions |
| --- | --- | --- |
| CDN/edge | Upload caps, headers, timeouts, connection counts, rate limiting depending on service | Was the request rejected at the edge or did it reach the origin? |
| WAF | Request caps, body inspection window, per-path rules if supported | When limits are exceeded, does the WAF block, bypass, or inspect partially? |
| Reverse proxy/ingress | Body size, buffering, timeouts, header size | Is the proxy rejecting before the WAF even sees the request? |
| API gateway | Per-route, per-client, per-API limits, quotas, and authentication if present | How do upload endpoints differ from JSON endpoints? |
| Application | Actual received body limit, schema, item count, per-field/per-file size | If proxies are bypassed, can the app protect itself? |
| Storage/worker | File type caps, storage quotas, post-processing | Do large accepted files still overwhelm downstream processing? |

**Deployment principle:** enforce limits **as early as they can be safely rejected**, while retaining backend checks because traffic can arrive via alternate paths, different proxies, or future deployment variants. A high limit upstream cannot compensate for a weak parser or tight memory downstream; an overly low limit anywhere can break legitimate features.

### 4.1. WAF Acceptance Limit vs. WAF Inspection Limit

Two easily confused concepts:

- **Enforcement/request body maximum:** the threshold at which the system **permits or rejects** an oversized request.
- **Inspection/body processing limit:** the maximum content volume the WAF **reads and evaluates against rules**; this may be smaller than what the system actually accepts.

Suppose a WAF inspects only the first 128 KiB of a 5 MiB body. Depending on configuration and product, it may **reject** bodies above the threshold or **scan only the prefix and pass the rest through**. The second behavior risks creating a **security blind spot**: body-dependent detection rules never evaluate unread bytes.

When auditing configurations, do not just ask “what is the WAF limit in MiB?”; ask:

1. Above what threshold does the device **block**?
2. Up to how many bytes does it **fully inspect**?
3. For bodies exceeding the inspection limit, is the action **reject, partial inspection, bypass, or log only**?
4. Are there exceptions for **file uploads**, **multipart**, **streaming**, or certain content types?
5. In **detection-only/monitor mode**, does behavior differ from enforcement mode?

Only by verifying all five answers can you judge whether large bodies are protected as designed.

### 4.2. Boundary Between WAF and Application

WAF limits are no excuse for the application to skip validation. APIs must still verify user permissions, `Content-Type`, JSON structure, field lengths, element counts, account quotas, allowed file types, virus/malware scanning where needed, and total storage capacity.

Conversely, leaving all checks solely to the application forces the backend to expend resources receiving and parsing oversized requests before rejecting them. Thus, **the proxy/WAF handles early size enforcement; the application handles data validation and business policy**.

## 5. Common HTTP Response Status Codes

| Status | Modern HTTP Name | Typical Indication | Notes |
| --- | --- | --- | --- |
| **413** | Content Too Large | Body/request content exceeds what server accepts | Formerly called Payload Too Large |
| **414** | URI Too Long | Request target/URI exceeds server limit | Not an oversized file upload error |
| **431** | Request Header Fields Too Large | An individual header or total headers are too large | Check cookies, tokens, and proxies |
| **400** | Bad Request | Invalid syntax, framing, or malformed request | Does not prove size alone caused the error |
| **429** | Too Many Requests | Request frequency exceeds policy | This is a **rate limit**, not a size limit |
| **502/503/504** | Gateway/service errors | Intermediary or backend failure | Do not assume size is the root cause without evidence |

Per **RFC 9110**, 413 indicates the server refuses to process a request because the request content exceeds what it is willing or able to process. When the limitation is temporary, servers may include **`Retry-After`** where appropriate. However, not every WAF returns 413 for size rules: custom rules may return 403 or another code. Investigation must correlate **status, response headers, request ID, and rule logs**.

For user experience, a 413 response should communicate clear upload or size limits without leaking sensitive configuration details. When rejected at the edge, the frontend should show a helpful message rather than automatically retrying the same oversized payload endlessly.

## 6. Designing Thresholds Around Business Needs

### 6.1. Grouping Endpoints

Rather than a single wide threshold site-wide, classify functions and tailor thresholds per group **if the platform supports per-route policies**:

| Endpoint Group | Typical Data | Illustrative Limit | Additional Controls |
| --- | --- | --- | --- |
| JSON transaction APIs | Relatively small JSON objects | 64 KiB body | Schema, line-item count, JSON depth |
| Integration webhooks | Signed JSON, sometimes larger than core APIs | 1 MiB body | Signature verification, replay protection, quotas |
| Image uploads | Multipart/binary files | 20 MiB **total body** | Per-file cap, file type, file count, content scanning |
| PDF document uploads | Multipart/binary files | 25 MiB **total body** | File type restriction, post-processing, and storage caps |
| Read-only pages | GET/HEAD usually need no body | Restrict bodies per supported config | URL/query/header limits |
| Internal admin endpoints | Small metadata | Small, per API contract | Strong authentication, source network, auditing |

Values in the table are **illustrative only**, not universal defaults or recommendations. APIs handling binary payloads, streaming, camera feeds, backups, or multipart uploads have markedly different contracts.

### 6.2. Evidence-Based Threshold Selection

1. **Gather product requirements:** published max file size, files per upload, max order line items, webhook payload specs, and API contracts.
2. **Observe legitimate traffic:** measure request sizes by route, method, client, and environment; inspect high percentiles (p95/p99) plus rare events like backups and month-end batches.
3. **Establish hard ceilings:** what the backend, parsers, storage, and upstreams can safely handle under concurrent load.
4. **Include legitimate overhead:** multipart boundaries, metadata, signatures, encoding, required headers, and MiB/MB unit differences.
5. **Set per-route thresholds:** tight enough for approved use cases with sensible headroom; govern temporary exceptions with expiry.
6. **Align every layer:** CDN, WAF, proxy, ingress, API gateway, app, serverless runtime, and file store.
7. **Run positive/negative tests:** below, at, and above thresholds; verify HTTP codes and exact blocking layer.
8. **Monitor post-rollout:** track 413/431/414 rates, legitimate upload failures, latency, and resource load.

Thresholds should be **engineering decisions with an owner and test criteria**, not values copy-pasted from sample configs.

### 6.3. Accounting for Concurrent Load

A 20 MiB cap may suit one upload yet still fail if the system cannot sustain unbounded concurrent uploads. Account for connection counts, RAM/disk buffers, network throughput, temp disk capacity, timeouts, file-scanning tasks, and backend processing speed.

For large uploads, consider streaming or **direct-to-object-storage uploads via short-lived signed URLs** where architecture permits. This offloads bulk bytes from API servers, though it introduces distinct security requirements: URL scope, file size/type constraints, object ownership, expiration, post-upload scanning, and download controls. Never assume bypassing the WAF on an upload path is automatically safe.

## 7. Configuration Example at a Reverse Proxy: Nginx

Nginx provides the **`client_max_body_size`** directive to cap accepted body sizes, configurable in `http`, `server`, or `location` blocks. When exceeded, Nginx typically returns HTTP **413**. Configuration must target the exact virtual host, location, and software version in use.

The example below is **for lab use or reference only**, with hypothetical `server_name` and backends:

~~~nginx
server {
    listen 443 ssl;
    server_name app.lab.test;

    # Default body limit for this site.
    client_max_body_size 64k;

    location /api/ {
        proxy_pass http://api_backend;
    }

    # Only the upload endpoint is allowed a larger body.
    location /upload/ {
        client_max_body_size 20m;
        proxy_pass http://upload_backend;
    }
}
~~~

**How to read this:**

- Requests hitting locations inheriting the server block get a 64k body limit unless overridden.
- The `/upload/` location applies its own 20m limit (in Nginx size syntax) to the **total request body**, not just file bytes.
- This is **not a complete server config**: certificates/keys, upstream definitions, routing, security settings, and config management are omitted.
- Requests through the proxy may still be rejected by edge/WAF, gateway, runtime, or application layers before or after Nginx.

### 7.1. Body Limits and Header Limits Are Different Directives

**`client_max_body_size`** is not a catch-all tool for limiting every HTTP component. HTTP headers have separate limits and buffer directives; exact names and effects depend on the Nginx version and HTTP protocol. Check the relevant Nginx docs when sizing request lines, cookies, or large headers.

If logs report oversized headers, increasing body limits will not solve the cause. Conversely, a 413 on uploads due to body size should not be addressed by enlarging header buffers.

### 7.2. Testing Configuration and Logs

In an **administrative lab environment**, validate Nginx config syntax before deployment:

~~~bash
# Validates config syntax and file readability only.
sudo nginx -t

# Inspect logs using lab operational tools.
# Correlate timestamp, request ID, and status 413 against the real endpoint.
~~~

A successful syntax check **does not prove** requests are blocked at the intended threshold. Once active, test from a client through the **real hostname, path, and intermediaries**, and cross-check access/error logs.

## 8. Example with ModSecurity and Body-Inspecting WAFs

A **ModSecurity**-based WAF provides directives controlling request bodies. Exact names and semantics vary across versions/connectors; read docs for your deployed version.

~~~apache
# Illustration for a lab environment using compatible ModSecurity.
SecRequestBodyAccess On

# Maximum total request body processed/accepted per WAF config.
SecRequestBodyLimit 10485760

# Limit for non-file body portion where supported.
SecRequestBodyNoFilesLimit 131072

# Reject when limit is exceeded instead of partial processing.
SecRequestBodyLimitAction Reject
~~~

In this example, 10,485,760 bytes equals 10 MiB and 131,072 bytes equals 128 KiB. This snippet **is insufficient for a complete WAF policy**; it omits rule engines, connectors, parser configurations, exceptions, and detection/blocking modes.

Verify specifically:

- **`SecRequestBodyLimit`** and **`SecRequestBodyNoFilesLimit`** are not aliases for the same cap. Multipart file parts and non-file parts may be accounted for and inspected differently.
- **`SecRequestBodyLimitAction Reject`** aims to reject requests above the cap, whereas **`ProcessPartial`** continues with partial body inspection, creating blind spots if policy expects full-body scanning.
- In **`DetectionOnly`** or certain deployment modes, blocking behavior may differ from enforcement configurations. Never conclude a request was denied solely by reading one directive.
- When an upstream component enforces a smaller limit, requests may be rejected **before reaching ModSecurity**, leaving no WAF event logged.
- Even when the WAF inspects the full body within configured caps, the application must still enforce schemas, authorization, and business rules.

**Do not copy 10 MiB verbatim** into a live system with larger upload endpoints. Thresholds must align with API contracts, data-handling methods, and protection goals.

## 9. Multipart Uploads, Streaming, and Edge Cases

### 9.1. `multipart/form-data`

A multipart request can mix files, filenames, text fields, boundaries, and metadata. Distinguish:

| Threshold Type | Target |
| --- | --- |
| Total HTTP request body | Reject requests exceeding path processing capacity |
| Combined size of all files | Prevent multi-file uploads from exceeding quota |
| Individual file size | Business constraint per file |
| File count and part count | Prevent numerous tiny parts from straining parsers |
| Filenames, metadata, text fields | Prevent anomalous fields and format mishandling |
| Post-decoding/processing size | Guard against resource spikes from archives, images, PDFs, or complex docs |

Multipart limits require a multipart-aware layer; a WAF checking only total byte count cannot necessarily constrain **individual files**. Client-provided filenames and MIME types are signals only, insufficient to verify file types.

### 9.2. Streaming, Chunked Bodies, and Multipart Chunked Uploads

For streamed request bodies, systems must track **cumulative bytes received**. Never skip checks simply because total length is unknown upfront. Verify buffering, disk spooling, timeouts, and stream cancellation when thresholds are exceeded.

Chunked/resumable upload systems split files across separate requests. **Per-request** limits then no longer equal **total upload session or file object size**. The application/storage layer must enforce quotas, part counts, total size, and session expirations.

### 9.3. JSON, GraphQL, and XML

A payload small in bytes can still carry structures with high processing cost. Add checks such as:

- Maximum length per field and array element counts.
- Object nesting depth, node counts, and parser bounds.
- For GraphQL, query complexity, depth, and data retrieval budgets.
- For XML, hardened parser settings, resource limits, and blocking unexpected external entities/sources.
- Reasonable timeouts and CPU/memory caps at the application layer.

These are **complementary** defenses that cannot be replaced by a single request body limit number.

## 10. Threat Modeling Request Size Limits

When threat modeling, map **assets to protect, resource-exhaustion points, request ingress paths, and where rejections occur**.

~~~mermaid
flowchart TD
    R[HTTP request from client] --> E{Edge limit?}
    E -->|Exceeded and blocked| X[Error response, controlled logging]
    E -->|Accepted| W{Does WAF inspect full body?}
    W -->|Exceeds inspection limit| P{Overflow policy?}
    P -->|Reject| X
    P -->|Partial/bypass| A[Potential inspection gap]
    W -->|Within limit| Q[WAF rules / HTTP analysis]
    Q --> B[Proxy / API gateway]
    A --> B
    B --> C[Application: schema + quota + auth]
~~~

**Core control question:** What happens when a request cannot be fully inspected by the WAF? For sensitive endpoints, design so requests stay within inspection bounds or route oversized payloads through dedicated, hardened, access-controlled flows.

| Scenario | Potential Weakness | Defense |
| --- | --- | --- |
| Oversized body overloads backend | Proxy or WAF allows more than backend capacity | Align limits; enforce quotas and concurrency controls |
| Valid file upload blocked | An edge layer sets a threshold below contract | Configure per-route limits; run end-to-end tests |
| WAF inspects only body prefix | Partial/bypass mode mistaken for full protection | Define overflow action and monitor inspection limits |
| Large headers or long URI | Confusing header/URI limits with body limits | Separate limits; investigate 414/431 errors |
| Compressed body expands excessively | Limiting only wire bytes | Enforce decompressed size and processing limits |
| Flood of tiny requests | Limiting size without rate/concurrency controls | Rate limits, connection/time quotas, DDoS protection |
| Requests hit origin via alternate path | Policy exists only on public CDN/WAF | Block direct origin access; enforce limits in proxy/backend |
| Layers interpret request differently | Inconsistent framing/normalization | Strict parsers, HTTP standard checks, aligned configs |

### 10.1. Restricting Direct Backend Access

If the edge WAF blocks oversized bodies yet the origin remains reachable directly from the Internet or other networks, clients can bypass edge policies. Manage DNS, routing, firewalls/security groups, origin authentication, and allow only valid upstream sources while keeping backend limits intact.

In microservices, internal ingresses or API gateways provide additional enforcement points for east–west traffic. Direct service-to-service calls will not necessarily pass through public WAF limits.

### 10.2. Intrusion and Traffic Monitoring

WAF logs can show requests blocked for size; IDS/IPS or NDR can supply flow metadata. However, with HTTPS, devices not terminating TLS normally cannot read HTTP bodies. Seeing a large TCP stream on a network sensor **does not indicate** whether request body rules applied.

Do not automatically treat every 413 response as an attack. Users uploading oversized files by mistake, misconfigured API clients, or lagging policies after product updates all generate legitimate 413s. Distinguish **misconfiguration, false positives, and anomalous activity** via logs, frequency, and context.

## 11. Testing Request Size Limits in a Lab Environment

Assume a lab environment with hostname **`app.lab.test`**, a JSON API, and an upload endpoint. Examples use pre-built **non-sensitive** test files under authorized testing and approved thresholds.

### 11.1. Test Matrix

| Scenario | Size / Payload | Expectation |
| --- | --- | --- |
| Valid small JSON API call | Under 64 KiB and schema-compliant | Processed per application logic |
| JSON API near threshold | Near 64 KiB, valid | Verify exact measurement and rounding |
| JSON API over threshold | Above published limit | Rejected at designated layer; typically 413 |
| Valid upload | Total body under upload cap, valid file | Accepted |
| Upload over total body cap | Total multipart exceeds limit | Rejected; no complete stored object created |
| Anomalous cookie/header | Exceeds header limit | Rejected at header-enforcement layer; possibly 431 |
| Overly long URI | Exceeds request-target limit | Rejected; possibly 414 |
| Chunked streaming body | Cumulative bytes exceed cap | System still enforces limit mid-stream |
| Compressed body expanding large | Above post-decompression processing cap | Decompression/parser layer protects cleanly |
| Multi-part/chunked file upload | Small individual requests totaling over quota | Upload/storage system rejects total size |

You do not need extreme load generation to test functional limits. Test **just below, at, and just above** thresholds in the lab across supported payload types. Avoid scanning or load-testing hosts outside evaluation scope.

### 11.2. Example `curl` Commands for Sending Test Files

~~~bash
# Send a small pre-built JSON test file in the lab.
curl -i --max-time 10 \
  -H 'Content-Type: application/json' \
  --data-binary @sample-small.json \
  https://app.lab.test/api/orders

# Test an over-limit JSON request using a separate test file.
curl -i --max-time 10 \
  -H 'Content-Type: application/json' \
  --data-binary @sample-over-limit.json \
  https://app.lab.test/api/orders

# Test multipart upload to an authorized endpoint.
curl -i --max-time 30 \
  -F 'file=@sample-document.pdf' \
  https://app.lab.test/upload/
~~~

These commands are **lab** examples; files must exist locally before execution and hostnames must resolve to authorized endpoints. Never put real API keys, session cookies, or customer data in test files. Observe status codes, response headers, timing, sanitized response bodies, and request IDs; then inspect edge, WAF, proxy, and backend logs.

### 11.3. Identifying Which Layer Rejected the Request

Upon receiving 413:

1. Check hostname and path: did the client go through CDN/WAF or hit the origin directly?
2. Cross-reference request ID/correlation ID if present, along with timestamps across layer access logs.
3. Check whether the WAF logged a **`size limit exceeded`** event or only the reverse proxy logged 413.
4. If no request reached the backend, identify which upstream layer blocked it and confirm that matches design.
5. If the backend still received/processed bulk data, inspect streaming paths, buffers, execution order, and policies.
6. For multipart, calculate **total body** including metadata; for compressed bodies, verify which layer measures pre- vs. post-decompression bytes.
7. Repeat with a valid under-limit request to verify normal functionality remains intact.

**Pass criteria:** contract-compliant valid requests succeed; oversized requests fail at the intended layer; the WAF does not silently skip required inspection; the backend receives no out-of-policy payloads; logs suffice for root-cause tracing.

## 12. Monitoring, Tuning, and Change Management

### 12.1. Signals to Track

| Signal | Practical Meaning |
| --- | --- |
| 413 count by route, client, and time | Spots endpoints experiencing frequent limit rejections |
| 414 and 431 | Separates request-target/header issues from body limits |
| WAF event: body limit / inspection limit | Detects risks of partial body inspection or bypass |
| p50/p95/p99 request body size per route | Measures legitimate demand for tuning |
| Upload success/failure and user feedback | Identifies product-impacting false positives |
| Proxy buffer memory, temp disk, CPU, latency | Monitors resource footprint of large bodies |
| Request frequency and concurrency | Shows whether size limits need paired rate/concurrency limits |
| Changes to rules, exceptions, and owners | Spots policy drift and stale exceptions |

**Illustrative** log with personal data removed:

~~~text
timestamp=2026-11-28T09:30:00Z
edge_request_id=req-lab-1042
path=/api/orders method=POST
action=BLOCK reason=REQUEST_BODY_LIMIT
observed_body_bytes=81920 configured_limit_bytes=65536
http_status=413
~~~

Reading the log: the request was blocked because its 81,920-byte body exceeded the illustrative 65,536-byte threshold. It **does not prove** an attack. If the endpoint expects JSON under 64 KiB, check the client and contract; if this reflects a legitimate product change, update the design, verify all layers, and record approval.

### 12.2. Handling False Positives

When legitimate users are blocked:

1. Collect request ID, endpoint, data type, and size while avoiding storing payloads with secrets.
2. Identify the exact failing cap: body, header, URI, multipart total, post-decompression size, or a specific WAF rule.
3. Verify the API contract, client changes, proxies, and product requirements.
4. When adjusting thresholds, prefer a **narrow per-endpoint adjustment** with an owner and resource-safe hard cap.
5. Re-test both valid and over-limit flows; align WAF inspection limits with backend capacity.
6. Record the change, exception expiry, approver, and rollback criteria.

Never disable WAF body inspection altogether simply to let one file upload succeed. If uploads need a specialized pipeline, build a dedicated path with its own **size limits, access control, file-type checks, content scanning, and quotas**.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “Request size limit means max file size.” | It often measures the whole body including multiple files and metadata; per-file caps are separate. |
| “WAF allowing a 20 MiB body means it inspects all 20 MiB.” | The inspection limit may be lower; verify what happens past that cap. |
| “With a valid `Content-Length`, counting received bytes isn’t needed.” | Framing and actual bytes on the receive path must still be enforced. |
| “A large request only costs RAM equal to its wire size.” | Buffers, decompression, parsers, copies, and post-processing multiply resource usage. |
| “413 is the same as 429.” | 413 concerns content size; 429 concerns request rate. |
| “Raising header limits fixes 413 upload body errors.” | Headers, URIs, and bodies have separate caps and error codes. |
| “Once limited at the CDN, the backend needs no limits.” | Alternate routes, config changes, or internal requests may bypass CDN. |
| “Turning on WAF means all HTTPS requests are inspected.” | Verify TLS termination, visibility scope, and enforcement mode. |
| “Blocking large bodies suffices against DDoS.” | Rate limiting, concurrency limits, timeouts, and resource caps are also required. |
| “A passing `curl` test below the cap is enough.” | Must also test above the cap and verify which layer enforces it. |

## 14. Scenario Exercise

**Context:** A service runs an order-processing API and an invoice-upload endpoint. The contract specifies a **64 KiB** max for the JSON API, **20 MiB total body** for invoice uploads, and a separate header-section limit. Traffic flows through CDN → WAF → reverse proxy → app. Values in the table are **hypothetical for learning**, not live measurements.

| Component | Hypothetical Configuration |
| --- | --- |
| CDN | Max total body 25 MiB |
| WAF | Body inspection limit 128 KiB; exceeding it triggers `ProcessPartial` under current policy |
| Reverse proxy | Default 64 KiB; upload route 20 MiB |
| API app | JSON schema max 64 KiB; upload validates files and total body |

**Questions:**

1. Where should an 80 KiB JSON request sent to the API be rejected, and why?
2. Would a 19 MiB total multipart upload be accepted by the proxy, and will the WAF with a 128 KiB inspection limit inspect it completely?
3. If the WAF uses `ProcessPartial` and passes the 19 MiB upload through, what monitoring risk arises?
4. Is a single 20 MiB file sent via multipart guaranteed to pass a proxy with a 20 MiB total body limit?
5. When the client gets 413 without any WAF log, which components should you inspect and why?
6. If concurrent uploads surge while each individual file stays below the cap, what extra controls are needed?
7. If an API compresses payloads before sending, why might a 64 KiB wire limit fail to protect the backend parser?

**Suggested answers:** (1) JSON API exceeds contract; the reverse proxy has a 64 KiB limit and can reject before the app processes it, though real paths should be verified. (2) Yes for the proxy, no for full WAF inspection since it analyzes only 128 KiB under the hypothetical setting. (3) Uninspected body bytes can create blind spots for content-dependent rules. (4) No, multipart metadata and boundaries push total body size above the file size. (5) The CDN or reverse proxy may have rejected earlier, or WAF logging may be misconfigured; correlate request IDs. (6) Concurrency/rate limits, buffer/temp-disk caps, storage quotas, and timeouts. (7) After decompression, payloads can expand substantially, requiring limits at the decoded-content processing layer.

## 15. Summary

**Request size limits** help WAFs and HTTP processing layers govern how much data is accepted, inspected, and forwarded. Using them effectively requires separating **body, headers, URI, file uploads, compressed data, and inspection boundaries**, tailoring thresholds to each endpoint's contract, aligning edge/WAF/proxy/backend settings, and testing along real traffic paths. Above all, know **whether oversized requests are blocked or only partially inspected**.

In **SECURITY_NETWORK_SECURITY**, request size limits form part of defense in depth alongside segmentation, firewalls, authentication, VPNs, IDS/IPS, and monitoring. They curb the impact of anomalous traffic when paired with rate, connection, resource, authentication, and application-layer data controls.

### Reference Documentation

- **RFC 9110 — HTTP Semantics:** meanings of status codes 413, 414, 431 and HTTP request properties.
- **RFC 9112 — HTTP/1.1:** message framing and `Content-Length`/`Transfer-Encoding` rules.
- **RFC 9113 — HTTP/2** and **RFC 9114 — HTTP/3:** stream-based request models and protocol specifics.
- **OWASP Web Application Firewall / ModSecurity Reference Manual:** request body inspection concepts and overflow actions.
- **OWASP Core Rule Set Documentation:** WAF policy governance, false-positive control, and inspection scope.
- **Nginx Documentation — `client_max_body_size`:** body limits across `http`/`server`/`location` blocks.
- **OWASP File Upload Cheat Sheet:** file limits, content validation, storage, and upload flow protection.
