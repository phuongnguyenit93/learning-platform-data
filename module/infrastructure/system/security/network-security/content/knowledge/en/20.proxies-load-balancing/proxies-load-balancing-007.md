# Request Size Limits at Proxies: Policy, Enforcement, and Protecting Backend Services

## 1. Overview and Learning Objectives

**Request size limits at a proxy** control how much data a **forward proxy, reverse proxy, API gateway, or Layer 7 load balancer** accepts from a client before processing or forwarding it to backends. For an HTTP reverse proxy, this typically centers on **request body** size, yet a complete defense also constrains **request line/URI length, headers, individual uploaded files, decompressed payload sizes, and concurrent requests or connections**.

Within the **Proxies, Reverse Proxies, and Load Balancing** chapter of **SECURITY_NETWORK_SECURITY**, request size limits form a key defense-in-depth boundary. A client can send a syntactically valid yet oversized request that exhausts proxy memory, temporary disk, bandwidth, upstream sockets, or backend worker pools. Well-placed limits **reject early**, shed downstream load, and emit clear errors for legitimate callers to adjust.

**Practical example:** a small JSON API takes tiny payloads, an image-upload route accepts several MiB, and a bulk-import endpoint processes larger files. A blanket 1 MiB limit across all routes breaks valid uploads with 413; a blanket 500 MiB limit exposes the login endpoint to unnecessary massive payloads. **Route- and operation-specific policies** are far safer than a single global threshold.

### After This Lesson, You Will Be Able To

1. Distinguish limits for **request body**, **request line/URI**, **HTTP headers**, **file uploads**, **post-decompression size**, and **aggregate resource consumption**.
2. Explain how reverse proxies enforce bounds across **Content-Length**, **chunked transfer**, HTTP/2, HTTP/3, and body streaming.
3. Contrast **early rejection before receiving the body** with **threshold detection mid-stream or mid-forward**.
4. Configure and accurately interpret Nginx directives including **`client_max_body_size`**, **`proxy_request_buffering`**, **`client_body_buffer_size`**, and **`client_body_timeout`**.
5. Coordinate limits across **CDN/WAF → ingress/proxy → API gateway → application/storage** without leaving bypasses or confusing error codes.
6. Design controlled boundary tests, diagnose HTTP **413**, monitor proxy resources, and distinguish false blocks from abusive traffic.

## 2. Which Proxies Can Actually Enforce Request Size Limits?

A **proxy** receives, processes, or forwards traffic between clients and services. Its ability to measure request size depends on whether it **parses the application protocol and sees the relevant bytes**.

| Component | Role | Ability to enforce request size limits |
| --- | --- | --- |
| **HTTP reverse proxy** | Handles HTTP(S) ahead of backends; routes/load balances; terminates TLS if configured | Can enforce HTTP body, header, and URI caps per policy |
| **API gateway** | Auth, API routing, quotas, transformations, request controls | Supports per-API/route, schema, size, and parser limits |
| **WAF** | Inspects HTTP against application protection rules | Inspects bodies/sizes, though **inspection limits differ from hard enforcement** |
| **CDN / edge HTTP service** | Edge ingestion, caching, offloading | Can drop oversized bodies before reaching origin networks (tier-dependent) |
| **L7 load balancer** | Distributes requests by HTTP host/path/headers | Often provides HTTP caps or filter-based policies |
| **L4 load balancer / TCP passthrough** | Forwards TCP/UDP by IP/port | Typically **cannot enforce HTTP body limits** without L7 decryption/parsing |
| **Forward proxy** | Mediates client outbound traffic | Can cap outbound upload bodies per policy if HTTP is visible |
| **Backend application** | Parses, decompresses, stores, and runs business logic | Must enforce its own body, structure, and processing-cost caps |

**Core takeaway:** a device performing TLS passthrough without decrypting/parsing HTTP **cannot accurately enforce JSON body or URI limits** from packet sizes alone. It can cap connections, packet rates, bandwidth, or per-flow bytes at lower layers, which is not an HTTP request body limit.

### 2.1. Size Limits Are Not Rate Limits

- **Size limit:** maximum bytes allowed in a single request per counter rules.
- **Rate limit:** maximum requests per second or minute per identity.
- **Connection limit:** maximum simultaneously open connections.
- **In-flight request limit:** maximum requests concurrently executing.
- **Bandwidth limit:** maximum bits/bytes transferred per unit time.
- **Timeout:** maximum duration allowed for each phase (headers, body, upstream wait).

One client sending **a single 100 MiB request** can tie up heavy proxy resources without exceeding a 10 RPS rate limit. Conversely, 10,000 tiny 100-byte requests breach rate limits while staying far below size limits.

## 3. Understanding Different "Sizes" Accurately

### 3.1. Conceptual HTTP/1.1 Structure

~~~http
POST /api/orders HTTP/1.1
Host: api.lab.example
Content-Type: application/json
Content-Length: 37

{"items":[{"sku":"A1","quantity":1}]}
~~~

The ASCII JSON body above is **37 bytes**. That is not the total bytes on the wire: the request line, headers, CRLFs, and framing add more. **Content-Length: 37** describes body length per HTTP framing rules; it does not mean the proxy allocates only 37 bytes of RAM or that the entire request totals 37 bytes.

### 3.2. Distinguishing Limit Types

| Quantity | Measured data | Risk if omitted |
| --- | --- | --- |
| **Request target / URI** | Path and query string in request-target | Oversized queries, bloated logs, heavy parser overhead |
| **Header line/field** | Individual header line or field | Giant cookies/tokens exhausting header buffers |
| **Aggregate headers** | Total headers or decoded header block | Many small headers or one huge block |
| **Request body** | HTTP message body received by proxy | RAM/disk/bandwidth exhaustion pushing load downstream |
| **Per-file upload** | Individual file size inside `multipart/form-data` | One huge file slipping under an overall cap or skewing storage |
| **Total multipart body** | Sum of all parts, fields, boundaries, and part metadata | Multiple parts or small files accumulating |
| **Per-field / field count** | Size and count of form fields | Parser/schema and app memory exhaustion |
| **Compressed/encoded size** | Wire bytes in compressed encoding | Small compressed payloads bypassing wire-byte caps |
| **Decoded/decompressed size** | Unpacked size after decompression/decoding | Decompression bombs exhausting CPU/RAM |
| **Parsed object / workload cost** | JSON item count, XML depth, GraphQL complexity, DB cost | Tiny payloads triggering expensive computation |
| **Concurrent buffered bytes** | Total payload buffered across all active requests | RAM or disk exhaustion even when each request is within cap |

**Counter definitions vary by product and layer.** A proxy may check the **HTTP message body** before the app decodes `Content-Encoding: gzip`, while another tier bounds decompressed bytes. Never assume a proxy's body limit covers compressed expansion variants.

### 3.3. Bytes, KiB, and MiB

Throughout this lesson:

~~~text
1 KiB = 1,024 bytes
1 MiB = 1,048,576 bytes

128 KiB = 131,072 bytes
1 MiB   = 1,048,576 bytes
20 MiB  = 20,971,520 bytes
~~~

Some tools display **KB/MB** in base-10 or interpret `k`/`m` suffixes differently. Before finalizing limits, read product docs and **test exact byte boundaries** rather than guessing from unit labels.

### 3.4. Multipart Overhead

In **multipart/form-data**, total body size equals **file bytes + other form fields + boundaries + per-part headers**. A 20 MiB file wrapped in multipart **exceeds 20 MiB total body size** and will fail if the proxy caps bodies at exactly 20 MiB.

Example:

~~~text
File:                   10,000,000 bytes
Form fields:                   500 bytes
Multipart boundaries/
per-part metadata:             700 bytes (illustrative)
Total HTTP message body: 10,001,200 bytes
~~~

Overhead varies with field names, filenames, Content-Types, and form fields. If business rules specify "files up to 20 MiB," enforce a **20 MiB per-file limit at the app/storage** and set a **proxy total request limit with reasonable headroom** for framing/fields, while also capping part counts.

### 3.5. Header Limits Differ from Body Limits

A request with a 100-byte body can carry an enormous cookie or JWT header. Nginx's **`client_max_body_size`** does not govern oversized headers. **Request line, header field, and decoded header block limits** use separate directives and produce **HTTP 400, 414, or 431** depending on failure type and implementation.

## 4. Threat Model for Oversized Requests at Proxies

### 4.1. Exhaustible Resources

| Resource | How oversized requests add pressure | Complementary controls |
| --- | --- | --- |
| Proxy RAM | Body buffering, parsing, metadata retention | Size limits, tuned buffers, concurrency caps |
| Temporary disk | Buffers spilling from RAM to temp files | Free-disk alerts, quotas, temp paths, cleanup |
| Sockets and FDs | Slow uploads or long-held connections | Timeouts, concurrency/connection limits |
| CPU | Decompression, WAF inspection, JSON/XML parsing | Decoded/parsed size caps, parser depth/count limits |
| Network bandwidth | Large payloads crossing CDN, proxy, upstream | Edge enforcement, bandwidth controls, upstream sizing |
| Backend workers | Large requests tying up threads/tasks | In-flight caps, bounded queues, backpressure |
| Database/storage | Persisting oversized files/objects | Quotas, schema/object caps, lifecycle cleanup |
| Logs/observability | Logging raw headers/bodies inflates storage and leaks secrets | Log safe metadata only; never log full bodies |

**A body limit alone cannot stop DoS.** Floods of small requests can saturate CPU or connection pools, while volumetric link saturation requires mitigation **upstream at CDN/ISP**, not solely at origin reverse proxies.

### 4.2. Policy Failure Scenarios

1. **JSON API:** clients send tens of MiB to an endpoint expecting KiB, burning parser RAM/CPU.
2. **Legitimate upload blocked:** user uploads a 12 MiB file while proxy caps at 1 MiB and backend allows 20 MiB; proxy rejects prematurely.
3. **Multi-file multipart:** each file is small, yet combined body or part count overwhelms capacity.
4. **High compression ratio:** small wire payload expands enormously during decompression.
5. **Slow upload:** slow sender holds sockets open indefinitely without tripping byte caps.
6. **Origin bypass:** CDN enforces limits while the origin remains publicly reachable directly.
7. **Unbounded streaming:** proxy streams chunks to backend before total size is known; backend partially writes/commits state.

### 4.3. Design Goals

A sound policy simultaneously:

- **Rejects early** on oversized requests, ahead of bottlenecks.
- **Permits legitimate workflows**, including uploads with framing overhead.
- **Eliminates bypass paths** across hostnames, routes, methods, alternate ingresses, or direct origins.
- **Pairs with complementary caps** for decoded size, parser complexity, timeouts, concurrency, and storage.
- **Remains observable**, pinpointing exactly which layer returned 413 or failed.
- **Stays operable**, with versioned configs, boundary tests, rollouts, and rollbacks.

## 5. Multi-Layer Control Architecture

~~~mermaid
flowchart LR
    C["Client / Browser / SDK"] --> E["CDN / Edge WAF<br/>Early filtering, service caps"]
    E --> LB["L7 Load Balancer<br/>TLS/HTTP routing"]
    LB --> P["Reverse proxy / Ingress<br/>Body, header, timeout, buffer"]
    P --> G["API Gateway<br/>Route, auth, quota, schema"]
    G --> A["Application<br/>Decoded/parsed/body/file checks"]
    A --> ST["Storage / Database<br/>Object quota, cleanup"]
    P -. "413 on body limit exceeded" .-> C
    A -. "400/413/422 per error" .-> C
~~~

This is a **functional diagram**: in reality, CDN and WAF may be one service, gateway and ingress may share a proxy, or apps may sit directly behind an LB. You do not need extra hops just to have layers—simply know **which component enforces which limit**.

### 5.1. Which Layer Should Do What?

| Layer | Typical size policies | Rationale |
| --- | --- | --- |
| CDN/Edge | Platform-supported max HTTP request/body caps | Stops giant payloads before origin networks |
| WAF | Body inspection / rejection limits per product | Blocks oversized or malicious payloads |
| Reverse proxy/Ingress | Global/per-route body caps; header/URI caps; buffer/timeout settings | Shields backends; coordinates upload buffering |
| API gateway | Route/method-specific sizes, schema/quotas | Aligns with API contracts and auth |
| Application | Decoded bytes, multipart file/field counts, JSON/XML depth | Protects parsers and business logic |
| Storage / DB | File/object size, quotas, access policies, lifecycle | Protects durable storage and long-term capacity |

**Never expect an L7 proxy to understand full application semantics.** A proxy can count body bytes, not validate whether an uploaded file is a genuine image or whether JSON nests a million objects. Enforce structural checks in components that actually parse the data.

### 5.2. Bypass Paths Must Be Blocked

When HTTP traffic must pass through CDN/WAF/proxies, lock down direct origin access via approved firewalls/security groups, private connectivity, or hop authentication. Also check:

- Do IPv4 and IPv6 enforce identical policies?
- Are there secondary hostnames/APIs, admin ports, or alternate ingresses?
- Do VPNs, internal peering, or service meshes bypass limit-enforcing proxies?
- Do proxy routes match the exact expected locations/virtual hosts?
- Are all load balancer nodes synchronized on the latest config?

**Seeing a 413 on the primary public hostname does not prove every backend entry point is protected.**

## 6. Designing Route-Based Limits Aligned with API Contracts

Values below **illustrate tiered policies only**, not production defaults.

| Route / business group | Example body cap | Additional controls |
| --- | --- | --- |
| **POST `/auth/login`** | 16 KiB | Rate limits, lockout protections, JSON validation |
| **POST `/api/orders`** | 128 KiB | JSON schema, max line items, idempotency |
| **POST `/api/search`** | 64 KiB | Query cost/complexity caps, timeouts, concurrency |
| **POST `/hooks/payment`** | 1 MiB | Webhook signature verification, anti-replay, queueing |
| **POST `/upload/avatar`** | 8 MiB request | Per-file 5 MiB, MIME/content validation, malware scan |
| **POST `/upload/document`** | 24 MiB request | Per-file 20 MiB, file count, format checks, scan, storage quota |
| **POST `/reports/import`** | 32 MiB or out-of-band upload | Streaming/batch parser limits, job quotas |
| **GET `/health`** | 0 or minimal per contract | Reject unexpected bodies where supported |

If an upload accepts **multiple files**, size total caps accordingly; a 24 MiB request limit obviously will not permit two 20 MiB files in one request.

### 6.1. Method for Setting Thresholds

1. Measure valid **p50/p95/p99 and maximum** body sizes per route/tenant over a representative period.
2. Check API contracts, encodings, multipart overhead, and client SDK limits.
3. Size proxy RAM/disk, workers, upstream links, and storage quotas.
4. Set **hard limits** slightly above legitimate maximums—never unbounded.
5. Add **decoded/parsed/field-count limits** at data-parsing layers.
6. Grant exceptions strictly per approved route/identity with an owner and expiration date.
7. Re-evaluate when products raise file limits, export larger reports, or change upload flows.

Never mechanically set limits equal to "p99 = 2 MiB so pick 2 MiB": rare valid tasks may legitimately exceed p99. Combine telemetry with **business contracts and capacity margins**.

### 6.2. Benefits of Separating Upload Endpoints

Instead of raising limits app-wide, split:

- Small, tightly capped JSON API routes.
- Dedicated upload routes with higher caps and isolated worker/storage pools.
- Lightweight status/job polling endpoints.
- Direct-to-object-storage uploads via **scoped, short-lived pre-signed URLs/tokens** where supported.

Direct-to-storage uploads offload reverse proxies, yet still require enforcing **upload permissions, object keys, content-size/type policies, malware scanning, completion state, and lifecycle cleanup**. Issuing a pre-signed URL alone does not guarantee file size or content safety.

## 7. HTTP Framing: How Proxies Know Request Size

### 7.1. Content-Length Enables Early Rejection

In HTTP/1.1 with a valid **Content-Length**, the proxy sees the **declared** body size before reading all bytes. If `Content-Length` exceeds the active limit, a compliant proxy can **reject immediately**, sparing memory and temporary disk.

However:

- **Content-Length is sender-declared**, not an independent guarantee of total bytes sent.
- Proxies must enforce standard framing rules, detecting missing, malformed, inconsistent, or conflicting lengths.
- When total length is unknown upfront, proxies must **count actual received bytes** and cut off mid-stream if exceeded.
- When an oversized body arrives on a reusable connection, the proxy must handle unread trailing bytes safely so leftover body data is never parsed as the next request.

Never enforce size limits via naive regex matching on headers without **proper framing parsing and live byte counting**.

### 7.2. HTTP/1.1 with `Transfer-Encoding: chunked`

In HTTP/1.1, **`Transfer-Encoding: chunked`** streams chunks without declaring total length upfront. The proxy must **parse chunk framing properly**, accumulate content bytes, and enforce the limit while reading.

~~~text
Illustration:
  Request body limit = 128 KiB
  Received chunk payload bytes:
    60 KiB + 50 KiB + 30 KiB
  Total content = 140 KiB > 128 KiB

Takeaway:
  Never rely solely on Content-Length presence.
  Proxy must trip the cap dynamically as cumulative bytes grow.
~~~

The arithmetic above counts payload bytes; **chunked framing** also adds chunk-size lines, CRLFs, and trailers subject to framing/trailer limits. Check product docs on whether chunk overhead counts toward the configured cap.

**Security note:** conflicting `Content-Length`/`Transfer-Encoding` or inconsistent framing across proxy and backend causes **HTTP request smuggling/desynchronization**. Keep parsers standards-compliant, reject ambiguous framing, and align proxy–backend behavior; **size limits do not replace strict framing validation**.

### 7.3. HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 frame requests as **streams**, without HTTP/1.1 chunked transfer coding. One connection multiplexes **many concurrent HTTP requests/streams**, so enforce limits **per request/stream** per proxy semantics alongside aggregate connection caps.

**Content-Length**, when present, must still match actual stream payload bytes per protocol, and one connection never equates to one request. Beyond body caps, HTTP/2 and HTTP/3 enforce separate limits on **decoded header blocks, concurrent streams, flow control, buffering, and connection resources**.

**HPACK/QPACK** compress headers on the wire, meaning a **small encoded header block** can expand into a large decoded header structure. Monitor **post-decode HTTP stack header limits** independently of body limits.

### 7.4. Content-Encoding and Decompression

~~~text
Client sends:
  Content-Encoding: gzip
  Wire body:               200 KiB
  Decompressed body:        12 MiB

Proxy enforcing 1 MiB on received body bytes:
  May pass the 200 KiB payload if it does not decompress/check decoded size.

Application or decompressing WAF:
  Must enforce decoded byte caps, CPU limits, expansion ratios, and timeouts.
~~~

**Transfer-Encoding** and **Content-Encoding** are distinct concepts: `Transfer-Encoding` governs hop framing in HTTP/1.1, while `Content-Encoding` transforms payload representation (e.g., gzip). Limits on **received HTTP body bytes** and **decompressed content** often live at different layers.

### 7.5. Request Line, Headers, and Trailers

These limits are usually independent:

- URI/request-target and query string length.
- Individual header field size and header count.
- Total decoded header size in HTTP/2 and HTTP/3.
- Trailer fields where supported by protocol and proxy.
- Request body size.

Receiving a 413 does not prove headers and URIs are capped. For APIs carrying large cookies or Authorization tokens, verify **separate header limits**; raising body limits will not resolve header-size rejections.

## 8. Early Rejection, Buffering, and Streaming

### 8.1. Buffered Request Processing

With **request buffering** enabled, the proxy typically reads part or all of the request body into memory or temp disk per config before forwarding upstream.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant A as Backend
    C->>P: Headers + body
    Note over P: Check Content-Length / count bytes
    alt Body within limit and valid
        Note over P: Buffer in RAM/disk as needed
        P->>A: Forward received request
        A-->>P: Response
        P-->>C: Response
    else Body exceeds limit
        P-->>C: HTTP 413 / close connection per policy
        Note over A: Shielded from receiving full blocked body
    end
~~~

**Pros:** shields backends from oversized payloads and slow clients while verifying size prior to upstream dispatch. **Cons:** higher proxy RAM/temp-disk usage and upload latency, especially under concurrent uploads.

Whether a proxy buffers the **entire body**, spills to temp files, or forwards incrementally varies by request type, config, version, and module. Never assume every proxy buffers 100% of every body before touching upstreams.

### 8.2. Streaming Request Processing

With **streaming**, the proxy forwards body chunks upstream as they arrive from the client. This fits large uploads, stream processing, low-latency pipelines, and avoiding temp-disk overhead.

**Key trade-off:** if total size is unknown upfront and the proxy trips the limit mid-transfer, the backend **may already have received and processed partial chunks** before termination. Therefore:

1. Backends must enforce their own size limits and tolerate mid-stream aborts cleanly.
2. Never commit irreversible state from early chunks alone.
3. Use upload sessions, transaction boundaries, or **temporary staging objects finalized after validation** where needed.
4. Clean up orphaned temp files and incomplete uploads.
5. Monitor forwarded bytes, durations, and abort rates.

**Enabling streaming does not disable request size limits.** Nor does disabling buffering automatically make backends safe without partial-failure cleanup and validation.

### 8.3. Comparison Summary

| Scenario | Buffered | Streaming |
| --- | --- | --- |
| Body size known via `Content-Length` | Proxy can reject early | Proxy can also reject early if parser/checker supports it |
| Size unknown upfront | Counts full body before forwarding | May forward partial bytes before hitting cap |
| Proxy RAM / temp disk | Scales with concurrent buffered uploads | Typically avoids buffering whole bodies |
| Backend sees bytes before upload finishes | Minimal with full buffering | Receives chunks progressively |
| Slow upload | Ties up client connection and buffers | Ties up upstream connection as well |
| Mid-stream failure | Rejected before backend execution | Requires partial-state cleanup |

### 8.4. Backpressure and Concurrent Uploads

A **20 MiB** body cap with 1,000 concurrent uploads does not require only 20 MiB of RAM/disk. Total **working set** across buffered payloads, headers, connection state, and backend buffers grows rapidly.

~~~text
Illustrative upper bound on concurrent payload data:
  100 simultaneous requests × 20 MiB/request = 2,000 MiB

Not an exact RAM forecast:
  Bytes sit across sockets, RAM, temp disk, or upstreams
  depending on buffering vs. streaming config.
~~~

Pair body limits with **concurrent upload caps, bandwidth shaping, queue bounds, temp-disk budgets, and timeouts**, monitoring utilization actively rather than raising limits blindly.

### 8.5. Slow Uploads and Timeouts

Size limits measure **byte volume**, not **elapsed time**. A trickle upload holds sockets open long before tripping byte caps. Pair size limits with header/body read timeouts, stream concurrency caps, and minimum throughput floors where supported.

Overly short timeouts, however, drop legitimate mobile clients or slow uploads. Check exact semantics: many **body read timeouts** measure **gaps between consecutive reads** rather than total upload duration.

## 9. Nginx Config Example: Per-Route Body Caps

In Nginx's HTTP module, **`client_max_body_size`** sets the **maximum allowed client request body size**. When exceeded, Nginx returns **HTTP 413 Content Too Large**. Per Nginx documentation, it applies in **`http`**, **`server`**, or **`location`** contexts, commonly defaults to **`1m`**, and **`0`** disables checking via this directive.

**Never set `0` service-wide** as a quick fix for 413 errors. Understand business needs, raise limits strictly on the right routes, and preserve controls across all other layers.

### 9.1. Illustrative Lab Configuration

Assume a lab backend at **127.0.0.1:8080** and lab Nginx listening on **127.0.0.1:8088**:

~~~nginx
# Example snippet for an http{} block inside nginx.conf.
# Do not nest a second http{} block inside an existing http{} block.
http {
    upstream lab_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 127.0.0.1:8088;
        server_name proxy.lab.example;

        # Baseline cap for routes without a specific override.
        client_max_body_size 1m;

        # JSON API: tighter cap than the server default.
        location /api/ {
            client_max_body_size 128k;
            proxy_pass http://lab_backend;
        }

        # File uploads: higher cap with request buffering enabled.
        location /upload/ {
            client_max_body_size 24m;
            proxy_request_buffering on;
            proxy_pass http://lab_backend;
        }
    }
}
~~~

**Interpreting the numbers:**

- **`128k`** caps the body for requests matching **`/api/`**—not 128,000 requests or 128 KB/s.
- **`24m`** illustrates a **`/upload/`** cap leaving margin for multipart overhead when per-file max is 20 MiB.
- **`1m`** acts as the server default for un-overridden locations.
- **`proxy_request_buffering on`** controls how Nginx reads/buffers the body before proxying—it does **not** set the maximum total size.
- If Nginx sits behind a CDN or outer LB, an **upstream tier may return 413 first** before Nginx sees the request.
- This snippet binds loopback only and omits TLS, logging, upstream resilience, and authn/authz required in production.

### 9.2. Streaming Upload Location Variant

When backends handle streamed uploads and clean up aborted transfers:

~~~nginx
location /stream-upload/ {
    client_max_body_size 24m;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://lab_backend;
}
~~~

This is an **additional location block** placed inside a server with an upstream; not a standalone config. With **`proxy_request_buffering off`**, Nginx forwards bytes as received, so backends must survive **aborted streams if the size cap trips mid-upload**.

**Easy-to-miss caveat:** Nginx still forces buffering under certain conditions—for example, certain **HTTP/1.1 chunked body combinations when proxying over mismatched upstream HTTP versions**. Check docs for your exact version, **`proxy_http_version`**, traffic patterns, and live behavior rather than assuming `off` guarantees zero temp files.

### 9.3. Commonly Confused Directives

| Directive / Group | Actual function | What it is NOT |
| --- | --- | --- |
| **`client_max_body_size`** | Caps client request body bytes | Rate limit or multipart file-count limit |
| **`client_body_buffer_size`** | Buffer size for reading body before spilling to temp files | Hard request body cap |
| **`client_body_temp_path`** | Temp file directory when Nginx spills request bodies | Request size limit |
| **`client_body_timeout`** | Inactivity read timeout when reading client body per Nginx rules | Total end-to-end upload deadline in all cases |
| **`proxy_request_buffering`** | Controls buffering client request bodies before upstream | Response buffering or enabling/disabling size caps |
| **`proxy_buffering`** | Buffers **upstream responses** per config | Client request size control |
| **`limit_req`** | Limits request rate | Per-request body byte cap |
| **`limit_conn`** | Limits concurrent connections/requests per module rules | Per-request byte limit |
| **`large_client_header_buffers`** | Buffers for oversized request lines/headers per Nginx rules | Body size limit |
| **`proxy_read_timeout`** | Timeout reading upstream responses | Request body cap |

Each directive has context scoping and version-specific behavior. **Never inflate limits arbitrarily to silence errors** without sizing backend and temp-disk capacity.

### 9.4. Validating Nginx Configuration

In a lab with Nginx installed and authorized privileges:

~~~bash
# Checks syntax/config validity only; does not deploy.
nginx -t

# After change approval, follow your environment's reload runbook.
~~~

**A passing `nginx -t` does not prove body-cap policies work**: verify location matching, proxy chains, successful reloads, route exceptions, and actual byte limits via boundary testing.

## 10. Nginx Is Not the Only Option

| Platform | Approach | Key notes |
| --- | --- | --- |
| **Apache HTTP Server (`httpd`)** | Directives like **`LimitRequestBody`** cap HTTP request bodies in supported scopes | Distinct from request line/header limits; verify module, version, and scope |
| **HAProxy** | L7 HTTP ACLs/rules and buffering | **`tune.bufsize`** sets HTTP parsing buffer size, NOT a full hard body size limit |
| **Envoy** | HTTP buffer filters or gateway/route policies | Verify filter placement in HTTP filter chain and memory effects of full buffering |
| **Kubernetes Ingress controller** | Controller-specific annotations / ConfigMaps / CRDs | **Ingress is an API spec**; no single size-limit annotation works across all controllers |
| **Cloud API gateway / managed L7 LB** | Fixed platform hard limits plus user-configurable policies | Some hard platform limits cannot be raised via app config |
| **CDN/WAF** | HTTP/body inspection caps and separate enforcement rules | **Inspection limit** does not always equal **rejection limit** |

Across multi-tier architectures, consult documentation for your **exact platform, version, TLS mode, and route**. Never assume terms like "buffer size," "max payload," "request body," or "max inspection" count the same bytes or trigger the same action.

### 10.1. HAProxy's Buffer Is Not a Full Body Cap

A buffer size of tens of KiB bounds how much HTTP data HAProxy holds while evaluating ACLs/filters, yet **streaming bodies can exceed the buffer mid-transfer**. To enforce a hard 20 MiB cap, use platform-supported **full-body byte counting/rejection** or enforce it at another gateway/backend—never write ACLs inspecting only buffered bytes and claim full protection.

### 10.2. Envoy's Buffer Filter

An L7 buffer filter bounds **request body bytes held in memory** per parameters, buffering the full payload before forwarding—which raises memory and latency with concurrency. Check where the filter sits in the HTTP filter chain, per-route overrides, and impact on streaming APIs, gRPC, or long uploads.

Never assume buffering is active just because Envoy serves as ingress; it is an **explicit policy that must be configured and tested**.

## 11. HTTP Status Codes When Requests Are Rejected

### 11.1. HTTP 413 Content Too Large

Under modern HTTP semantics, **413 Content Too Large** indicates the server refuses or cannot process a request because **its content exceeds the server's limit**. This is the standard response when a reverse proxy enforces a request body cap. Legacy reason phrases **Payload Too Large** or **Request Entity Too Large** still appear in logs/UIs, while status code **413** carries the protocol meaning.

Simulated response:

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/json
Cache-Control: no-store

{"error":"request_body_too_large","max_bytes":131072}
~~~

**Not every proxy automatically emits JSON stating `max_bytes`.** This snippet illustrates a controlled **API error contract**. If displaying limits, ensure the value stays synced with the active policy rather than misleading clients.

### 11.2. Distinguishing 413 from Similar Errors

| HTTP status | Common meaning | Relation to size limits |
| --- | --- | --- |
| **413** | Content Too Large | Request body exceeded layer's allowed limit |
| **414** | URI Too Long | Request target/URI too long (distinct from body size) |
| **431** | Request Header Fields Too Large | Headers exceeded limit (emitted only if implementation chooses this code) |
| **400** | Bad Request | Malformed framing or syntax; some proxies return 400 on header errors |
| **408** | Request Timeout | Client failed to send request within timeout policy |
| **415** | Unsupported Media Type | Content type/encoding rejected by app |
| **422** | Unprocessable Content | Syntactically valid body rejected semantically |
| **429** | Too Many Requests | Rate or time-window quota exceeded, not per-request bytes |
| **502** | Bad Gateway | Invalid upstream response or proxying failure |
| **503** | Service Unavailable | Service overloaded or temporarily unavailable |
| **504** | Gateway Timeout | Proxy timed out waiting for upstream response |

Never blame every 413 on the WAF or every 502 on the backend: **any response-capable hop** can generate these codes. Pinpoint the enforcing tier via **logs, controlled response metadata, and correlation IDs**.

### 11.3. Behavior After Partial Body Transmission

When an oversized body trips a limit mid-stream:

- The proxy may send 413 and **stop reading / close the connection** depending on protocol and state.
- Uploading clients may observe network resets or 413 depending on timing and client stack.
- Under streaming, backends may already hold partial body chunks before the proxy cuts the stream.
- Do not assume HTTP/1.1 keep-alive connection reuse is safe if unread rejected body bytes remain without clean framing closure.

**Applications must handle partial uploads and cleanup.** For non-idempotent operations, distinguish "server never received request," "server received partial data," and "server committed while response dropped."

### 11.4. `Expect: 100-continue`

An HTTP/1.1 client may send **`Expect: 100-continue`** to wait for server approval after sending headers before transmitting a large body. If `Content-Length` or policy trips a limit, the proxy can return a final error like 413 upfront without transferring the payload.

However, client, proxy, and backend handling of `Expect` varies widely. Treat it as a **conditional optimization**, never the sole security boundary, and test end-to-end if relying on it in upload flows.

## 12. Testing Request Size Limits in an Authorized Lab

You do not need gigabyte payloads or DDoS-scale traffic to verify policies. A few **small boundary payloads around the threshold** catch most misconfigurations. Ensure all test endpoints are owned/authorized, logged, and backed by rollback plans.

### 12.1. Prerequisites

Assume a lab Nginx config:

~~~text
Proxy:             http://127.0.0.1:8088
Route:             /api/test-upload
Body cap:          128 KiB = 131,072 bytes
Backend:           Authorized test endpoint accepting octet-stream
Expected behavior: Requests <= 131,072 bytes are NOT blocked by size limit
                   Requests >  131,072 bytes receive 413 from proxy
~~~

**Note:** an under-limit request might still receive **400, 401, 403, 404, or 415** for other reasons. Success here means **not blocked by the size-limit rule**, not necessarily HTTP 200 on every payload.

### 12.2. Generating Small Boundary Fixtures

On Linux/macOS with **`dd`** inside a lab workspace:

~~~bash
# Create two zero-byte files straddling the threshold.
# Total disk usage is only a few hundred KiB.
dd if=/dev/zero of=body-128k.bin bs=1024 count=128
dd if=/dev/zero of=body-129k.bin bs=1024 count=129

# Verify exact byte counts.
wc -c body-128k.bin body-129k.bin
~~~

Expected output:

~~~text
body-128k.bin = 131072 bytes
body-129k.bin = 132096 bytes
~~~

These are **octet-stream** payloads, not valid JSON. If testing a JSON endpoint or binary-blocking route, generate fixtures matching the **lab endpoint's Content-Type and schema** so you do not mistake an app 415/400 for a size cap.

### 12.3. Sending Exact-Size Requests

~~~bash
# At threshold; proxy should allow through to backend.
curl -i --max-time 10 \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @body-128k.bin \
  http://127.0.0.1:8088/api/test-upload

# 1 KiB over threshold; expect 413 from proxy.
curl -i --max-time 10 \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @body-129k.bin \
  http://127.0.0.1:8088/api/test-upload
~~~

**Never conclude from status code alone.** Inspect access/error logs to verify which layer generated 413—a backend can independently return 413, masking a missing proxy rule.

### 12.4. General Boundary Test Suite

For a hypothetical limit **L bytes**:

| Test case | Body size | Expected under "at most L bytes" policy |
| --- | --- | --- |
| T0 | 0 bytes | Passes size check if endpoint permits empty bodies |
| T1 | L − 1 bytes | Passes size check |
| T2 | **L bytes** | Passes size check |
| T3 | **L + 1 bytes** | Rejected by size check |
| T4 | L + small margin | Rejected with matching log/metric |
| T5 | Chunked/streamed reaching L + 1 | Rejected even without upfront total length |
| T6 | Multipart: file ≤ per-file, total body > L | Rejected by total body cap |
| T7 | Compressed body ≤ L, decoded > app limit | Caught by decoded-size/app layer |
| T8 | Tiny body, oversized header/URI | Caught by dedicated header/URI limit |
| T9 | IPv4 and IPv6, alternate hostnames | Consistent policy enforcement; zero bypasses |
| T10 | Multiple proxy nodes | Identical policy, logging, and error contract |

Proxies vary in edge-case counting, so **live boundary testing** is essential after reading platform docs.

### 12.5. `Content-Length`, Chunked, and Streaming Tests

To test chunked or streaming paths cleanly, use an **authorized standards-compliant HTTP test suite** or controlled integration harness—never send conflicting framing headers or malformed protocol packets to production.

Record:

1. Does the proxy return 413 immediately upon seeing `Content-Length > L`?
2. Without `Content-Length`, does the proxy count bytes and cut off past L?
3. Was the request blocked before reaching the backend, or did the backend see partial chunks?
4. Are temp files cleaned up when clients disconnect?
5. Do intermediate hops alter `Content-Encoding` or framing before the proxy checks size?
6. Do HTTP/2 and HTTP/3 requests/streams enforce the same limits and error responses?

### 12.6. Common Pitfalls When Testing Out of Context

- Sending **invalid JSON** and mistaking a 400 validation error for a size test.
- Testing **multipart** while comparing raw file size instead of total body bytes with overhead.
- Hitting the **backend hostname directly**, bypassing the proxy under test.
- Testing only one ingress node and missing out-of-sync replicas.
- Forgetting to reload Nginx after an approved config edit.
- Receiving 413 from an outer CDN/LB and assuming inner Nginx enforced it.
- Using payloads too small to reach the active threshold.
- Raising **body** limits when the real failure is a **header or URI** cap.

## 13. Monitoring Logs and Identifying the Blocking Layer

### 13.1. Useful Fields to Record

A proxy/gateway should log:

- Standardized **timestamp**, request/correlation ID, and service/site.
- Host, route, HTTP method, and **HTTP version**.
- Applied policy: body cap, scope, rule ID, and version.
- Declared `Content-Length` (if safe), **actual bytes received**, and forwarded bytes where tracked.
- HTTP status returned by this layer, plus upstream status if an upstream was called.
- Request duration, upstream duration, buffering/temp-disk usage where monitored.
- Body/encoding type, verified client identity or trusted-chain source IP.
- RAM/temp-disk/connection/queue metrics and per-route 413 rates.

**Never log raw request bodies, Authorization/cookies, or sensitive tokens** just to debug 413s. Metadata suffices in nearly all cases; enforce retention, access control, and masking.

### 13.2. Simulated Event Sample

~~~text
time=2026-11-28T11:00:00Z
service=api-lab
component=reverse-proxy-01
route=/api/test-upload
method=POST
body_limit_bytes=131072
declared_content_length=132096
observed_body_bytes=0
action=REJECT_EARLY
http_status=413
upstream_status=-
request_id=req-lab-0042
~~~

Here, the proxy **rejected on headers before reading the body**, making `observed_body_bytes=0` completely normal. This is an **illustrative format**, not a guaranteed native schema across proxies. Never confuse **declared `Content-Length`** with **actual bytes forwarded upstream**.

### 13.3. When the Upstream Returns 413

A request within the proxy's limit can still trip the backend's limit:

~~~text
Client → Proxy:
  POST /upload, 12 MiB
Proxy limit:
  24 MiB, request forwarded
Backend limit:
  10 MiB, backend returns 413

Client sees 413,
but raising client_max_body_size on the proxy WILL NOT fix it.
~~~

Distinguish **proxy-generated 413** from **upstream-generated 413** using per-hop logs; outer layers may rewrite or mask error bodies, making response-body inspection unreliable alone.

### 13.4. Alerting Metrics

| Metric | Question answered | Notes |
|---|---|---|
| Total 413s by host/route/layer | What is blocked and where? | Never assume all 413s are attacks |
| 413 ratio / total requests per route | Is policy causing widespread false blocks? | Correlate with traffic mix and deploy times |
| Max/p95/p99 received body size | Are limits aligned with real usage? | Reflects observed/accepted portions only |
| Temp disk usage and write errors | Is buffering filling disk? | Full disk triggers failures beyond 413 |
| Peak concurrent uploads | Do per-request caps protect total resources? | Combine with concurrency caps |
| Upload duration and transfer rate | Slow clients or queued backlogs? | Separate poor mobile links from abuse |
| Upstream latency / 5xx | Is backend overloading despite proxy caps? | Check route cost, rate, and buffer mode |
| CDN/WAF inspection/truncation events | Does inspection cap differ from enforcement? | Partially inspected payloads may pass unrejected |
| False-positive support tickets | Are legitimate users blocked? | Correlate with user journeys and product changes |

### 13.5. Do Not Confuse "Partially Inspected" with "Completely Blocked"

A WAF or proxy may **inspect only the first N KiB** of a body while letting larger bodies pass through to the app. In **partial inspection / process-partial** mode, oversized payloads are not automatically dropped—unlike **hard rejection** caps.

When evaluating any product, get explicit answers to:

1. Is this setting an **inspection cap** or a **hard reject cap**?
2. When exceeded, does the product **reject, truncate, buffer, pass through, or log-only**?
3. Which layer continues reading and forwarding bytes to the backend?
4. How does it behave across **DetectionOnly, WAF blocking, HTTP/2, and upload streaming**?

Never state in a security policy that "all oversized bodies are blocked" simply because a config field contains the word **limit**.

## 14. Diagnosing HTTP 413 and Failed Uploads

A "request too large" failure can originate from **CDN, WAF, reverse proxy, ingress, API gateway, application framework, or storage service**. Adjusting the wrong layer leaves users broken while unnecessarily loosening proxy protections.

~~~mermaid
flowchart TD
    A["Client sees 413 or failed upload"] --> B{"Which hostname / endpoint / path?"}
    B --> C["Trace correlation ID across CDN/WAF and proxy"]
    C --> D{"Which layer emitted the error?"}
    D -->|Edge/WAF| E["Check platform caps, inspection/enforcement, edge policy"]
    D -->|Reverse proxy| F["Check body cap, location match, buffering, headers"]
    D -->|Backend/app| G["Check middleware/parser/file/quota/decoded size"]
    D -->|Unknown| H["Compare status, upstream status, logs across all hops"]
    E --> I["Check actual payload size and route contract"]
    F --> I
    G --> I
    H --> I
    I --> J{"Is this a legitimate request?"}
    J -->|Yes| K["Tune exact tier/route, boundary-test, and roll out"]
    J -->|No| L["Keep limits, return clear error, monitor abuse"]
    K --> M["Verify backend health, upload success, and resources"]
    L --> M
~~~

### 14.1. Symptom: Immediate 413 Upon Sending Request

**Likely cause:** an early layer saw **`Content-Length`** exceeding its cap and rejected immediately before uploading started (or after minimal bytes).

**Checks:** host/path, `Content-Length`, effective size limits, proxy and upstream logs. Distinguish edge/proxy 413s from backend 413s. If valid uploads exceed API contracts, consider a **dedicated upload path** instead of loosening all endpoints.

### 14.2. Symptom: Upload Runs Partially Then Fails

**Likely causes:**

- Unknown total length; proxy counted streamed bytes and hit limit mid-upload.
- Streaming sent partial chunks to backend before aborting.
- Temp disk ran out of space or lacked write permissions.
- Client body read timeout, upstream timeout, or flaky network.
- App/storage enforced a lower limit than the proxy or failed on partial streams.

**Checks:** bytes received/sent, duration, proxy error logs, temp disk, backend logs, transport, and retries. Never assume "the upload started, so it can't be a size limit."

### 14.3. Symptom: Fails Only on One Node or Site

**Likely causes:** desynchronized config on a CDN PoP, Nginx ingress replica, or branch gateway; Ingress controller ignoring annotations; request hitting another virtual host; HTTP/2/3 differing from tested mode.

**Checks:** config version, upstream path, hostname/SNI, IPv4/IPv6, proxy build/version, node ID in logs, and per-node tests. Never hack configs on one box if managed by GitOps/controllers.

### 14.4. Symptom: 20 MiB File Fails Despite 20 MiB Proxy Limit

In **multipart/form-data**, boundaries, fields, and part headers push total body size past 20 MiB. Base64-encoded files inside JSON also expand **larger than raw binary bytes**.

**Checks:** actual upload format, wire body bytes, file/field counts, `Content-Encoding`, and how the proxy counts bytes. Size total body caps for **valid payload plus overhead**, keeping per-file caps in file-handling layers.

### 14.5. Symptom: Raised Proxy Limit, Still Getting 413

**Likely causes:** an outer edge/gateway rejects earlier, the app enforces its own tighter cap, the rule was edited in the wrong `location`, a controller reverted config, the proxy was never reloaded, or the client exceeds the new cap too.

**Resolution:** trace the **hop chain** client-to-backend, checking which layers saw the request, which emitted the status, and which policy/version applied. Stop raising numbers blindly on layers not causing the rejection.

### 14.6. Symptom: Tiny Body Still Fails

Cause likely lies outside body size:

- URI/query string too long.
- Oversized Cookie or Authorization header.
- Malformed, duplicate, or conflicting framing/`Content-Length`.
- Unsupported `Content-Type` or encoding at backend.
- Rate limits (429), auth failures (401/403), or timeouts.
- JSON/XML parser depth or field limits tripped under small byte sizes.

**Diagnose by exact status code and logs** rather than treating "raise `client_max_body_size`" as a universal cure.

## 15. Safe Operations, Rollout, and Rollback

### 15.1. Policy Change Process

1. **Confirm owner and API contract:** target route/method, file count, per-file limit, total multipart, clients, and payload types.
2. **Inventory all hops:** CDN/WAF/L7 LB, reverse proxy/ingress, gateway, framework, app, storage, and special paths.
3. **Measure valid traffic:** valid maximums, p95/p99, bursts, upload durations, concurrency.
4. **Tier policies per layer:** hard body cap, decoded size, file counts, schema complexity, timeouts, queues, resource budgets.
5. **Review security impacts:** bypasses, streaming partial states, `Content-Length` vs. chunked, DoS, sensitive log fields, origin exposure.
6. **Write boundary tests:** L − 1, L, L + 1, multipart, chunked, compressed, IPv4/IPv6, multi-node/site, and bypass checks.
7. **Staged rollout:** lab/staging, canary node/route; monitor 413/5xx, temp disk, latency, and business success.
8. **Monitor feedback:** verify backends and storage quotas aren't saturating just because 413s dropped.
9. **Conditional rollback:** keep prior policy versions and clear triggers to revert or split upload paths.
10. **Audit exceptions periodically:** retire expired temporary overrides and revisit after API or capacity shifts.

### 15.2. Never Blindly Loosen Limits During Incidents

When HTTP 413s spike:

- A new client release may be sending **legitimate** larger payloads.
- An integrator may be misusing an API or retrying endlessly.
- Malicious automation or an unscheduled load test may be running.
- A recent edge config change may be hitting valid users.

Decide from **data**, not raw error counts. If temporary relief is justified, scope it to **the specific route and authorized group** with an expiry, capacity monitoring, and clear rollback.

### 15.3. Multi-Instance Proxies

Behind a load balancer, each proxy instance buffers independently in RAM/disk. Verify:

- All instances enforce the **exact same policy** per virtual host/path.
- Body caps and timeouts match across gateway/ingress tiers ahead of instances.
- Every node has sufficient temp disk and quotas.
- Autoscaling never spawns new nodes with smaller default limits.
- Correlation IDs identify **which node handled or blocked** the request.
- If one node returns 413 and another returns 200 on the same valid request, investigate config drift immediately.

**Load balancing never splits one request's body across multiple backends.** A 20 MiB request still traverses one chosen path; extra nodes only spread total concurrent load across paths.

### 15.4. Balancing Security and User Experience

On 413 rejections, API responses should communicate **the limit and suitable alternative** if allowed by contract. For large uploads:

- Provide clear error schemas indicating maximum file sizes.
- Support **application-level chunked/resumable uploads** with sessions, quotas, and finalization where needed.
- Prevent clients from endlessly retrying identical oversized requests.
- Track failed uploads, orphaned partial objects, and storage cost.
- Secure pre-signed direct-to-storage upload URLs with tight expirations and permissions.

**HTTP/1.1 chunked transfer** and **application-level resumable multipart uploads** are completely different. A single HTTP-chunked stream is still **one request body** governed by the proxy's hard cap, whereas multi-request resumable uploads require enforcing **aggregate logical file size** across parts.

## 16. Comprehensive Design Scenario

**Context:** an internal platform exposes:

- **POST `/api/orders`**: small JSON payloads.
- **POST `/upload/documents`**: up to **20 MiB per file**.
- **POST `/reports/import`**: periodic batch imports larger than normal JSON.
- Infrastructure: **CDN/WAF → Nginx reverse proxy → two application instances → object storage/DB**.

Operations reports:

1. Users uploading 20 MiB files receive 413.
2. `/api/orders` occasionally receives multi-MiB bodies unnecessarily.
3. During peak hours, temp disk spikes on one Nginx node.
4. Some 413s appear in CDN logs with zero trace in Nginx logs.

### 16.1. Root-Cause Analysis

| Observation | Likely diagnosis | Next verification |
|---|---|---|
| 20 MiB file gets 413 | Total multipart > 20 MiB, or an earlier hop has a tighter cap | Actual wire body bytes; CDN/proxy/app caps |
| Orders receives huge bodies | Missing per-route cap or overly broad contract | `/api/` config, JSON parser, request size stats |
| Temp disk spikes | Buffering plus concurrent uploads filling disk | `client_body_temp_path`, concurrent uploads, disk metrics |
| CDN shows 413, Nginx doesn't | Edge rejected before reaching origin | Edge logs, platform hard caps, request IDs |

### 16.2. Proposed Policy Architecture for Discussion

| Control point | Functional policy | Objective |
|---|---|---|
| CDN/WAF | Platform-supported hard limit / inspection policy | Drop huge requests early; protect origin links |
| Nginx `/api/` | Tight body cap, e.g., 128 KiB | Shield JSON APIs |
| Nginx `/upload/` | Margin-adjusted body cap, e.g., 24 MiB | Accommodate 20 MiB file plus multipart overhead |
| App upload handler | **Per-file 20 MiB**, MIME/magic bytes, part count, quota | Protect business logic and file parsers |
| Report import | Dedicated route, explicit cap, concurrency and job queue | Avoid exhausting workers/DB |
| Object storage | Object quotas, permissions, malware scan/quarantine, cleanup | Protect long-term storage |
| Observability | Route/body limit, blocking layer, request ID, temp disk, upload success | Catch false blocks and saturation |

**24 MiB at the proxy for a 20 MiB file merely illustrates headroom**, not a universal magic number. Actual overhead depends on field/file counts and encoding; measure against the real upload contract.

### 16.3. Acceptance Plan

1. Upload 19 MiB and 20 MiB files in **real multipart format**, recording exact wire bytes and outcomes.
2. Upload a 20 MiB file alongside extra form parts: verify **per-file** and **total body** limits work together.
3. Test JSON bodies just under and over 128 KiB on the exact API route.
4. Confirm whether CDN or Nginx generates 413s—never loosen Nginx for a CDN-enforced cap.
5. Measure RAM/temp disk under approved upload concurrency and verify temp-file cleanup.
6. Simulate mid-upload backend abort and confirm orphaned partial objects get cleaned up.
7. Verify direct requests cannot bypass edge/proxy via origin IPs or secondary ingresses.
8. Verify IPv4/IPv6 and all Nginx instances after rollout.
9. Prepare rollback triggers if backend latency/5xx or temp-disk usage exceeds thresholds.

### 16.4. What Not to Do

Never set **`client_max_body_size 0`** across all routes; never treat fewer 413s as proof of security; never assume raising proxy limits raises framework or storage limits; and never accept large uploads without content validation, authorization, and cleanup.

## 17. Self-Check Questions

**1. Why can't an L4 TCP passthrough LB enforce accurate JSON body caps?**

It does not parse HTTP bodies at the application layer and cannot inspect plaintext when TLS passes through. L7 termination/parsing or another enforcement point is required.

**2. How does `client_max_body_size` differ from `client_body_buffer_size`?**

The first caps maximum allowed client request body size; the second sets the in-memory read buffer size before spilling to temp files—**not** a hard body limit.

**3. Can an exact 20 MiB file trigger 413 when the proxy caps body size at 20 MiB?**

Yes, because multipart boundaries, field data, and part headers push total HTTP body size past 20 MiB.

**4. When `Content-Length` exceeds the cap, can a proxy reject before reading the body?**

Yes, when framing and policy support early rejection—though proxies must still count live bytes when total length is absent.

**5. Why doesn't `Transfer-Encoding: chunked` bypass body limits?**

Compliant HTTP proxies accumulate **total received body bytes** across chunks and enforce the cap dynamically, even without an upfront `Content-Length`.

**6. Does `proxy_request_buffering off` remove body limits or backend risks?**

No. The proxy can still enforce byte caps per semantics, and streaming introduces risk of backends processing partial chunks before abort.

**7. A 200 KiB gzip body expands to 12 MiB. Is a 1 MiB proxy body cap enough?**

Not necessarily. You must also bound **decompressed bytes**, CPU, and parser resources where decompression occurs.

**8. Why can requests well under the body cap still return 414 or 431?**

The request-target/URI or headers exceeded **their own separate limits**, independent of body size.

**9. Why might users get HTTP 413 with zero entries in Nginx logs?**

An outer tier (CDN/WAF/API gateway) likely returned 413 before traffic reached Nginx.

**10. Why are 100 concurrent 20 MiB requests dangerous even when each is valid?**

Combined buffered bytes, open sockets, and upstream processing can exhaust proxy/backend resources without concurrency, queue, and bandwidth caps.

**11. Why isn't an 8 KiB WAF inspection limit automatically an 8 KiB hard body cap?**

Inspection limits bound how much data the WAF analyzes; unless configured to reject, larger payloads may pass through uninspected beyond 8 KiB.

**12. Why avoid raising body limits globally when only one upload endpoint needs large files?**

Raising global caps unnecessarily widens buffering, parsing, and resource-exhaustion exposure across unrelated routes.

**13. Does a 10 MiB per-request limit automatically cap a 50-part resumable upload?**

No. Enforce total logical file/object sizes and session quotas at the upload-logic layer.

**14. If the proxy returns 413 before forwarding, will the application log the request?**

No; the application never received it. Inspect proxy/edge logs instead.

**15. How do you distinguish a proxy-generated 413 from a backend-generated 413?**

Correlate request IDs, proxy error/access logs, upstream status/traces, and verify whether the request ever reached the backend.

## 18. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Request size limiting is rate limiting." | Size caps bytes per request; rate limiting caps requests per time window. |
| "Setting 1 MiB at the proxy protects everything behind it." | Decompressed size, parser complexity, concurrency, and backend caps still matter. |
| "Content-Length always reflects real bytes so counting isn't needed." | Parse framing strictly and count actual received bytes. |
| "Chunked transfer lacks Content-Length so it bypasses size caps." | Compliant HTTP proxies track cumulative body bytes while reading chunks. |
| "In HTTP/2, one connection equals one request." | One connection multiplexes many concurrent request streams. |
| "Oversized headers are fixed with `client_max_body_size`." | Headers and URIs have separate limits. |
| "`client_body_buffer_size` is the max body cap." | It is only the read buffer threshold, not a hard maximum. |
| "`proxy_buffering` buffers incoming requests." | In Nginx, `proxy_buffering` governs upstream responses, not client request bodies. |
| "Disabling request buffering is always safer." | Streaming risks partial backend execution and alters timeout behavior. |
| "A proxy 413 means the WAF caught an attack." | It may simply be a valid upload exceeding a mismatched contract. |
| "All 413 errors come from the application." | CDNs/proxies frequently reject before apps ever see traffic. |
| "WAF inspected N KiB means anything larger is blocked." | Inspection caps differ from hard rejection caps. |
| "A 20 MiB file passes a 20 MiB proxy limit." | Multipart framing and Base64/JSON encoding add overhead. |
| "Setting body caps at the CDN removes the need to lock down the origin." | Attackers can bypass the origin directly or hit internal routes. |
| "Just set a huge cap and add workers." | You must size RAM, temp disk, concurrency, timeouts, post-processing, and storage. |
| "Direct uploads to object storage need no validation." | They still need authz, size/quota limits, content validation, scanning, and cleanup. |
| "Testing one request to the VIP proves all nodes match." | Verify policy parity across every node and actual ingress path. |

## 19. Summary

**Request size limits at proxies** bound resource consumption and keep oversized payloads from overwhelming downstream tiers. Sound design clarifies **which layer enforces at which protocol level, how body/headers/URI are measured, how `Content-Length` vs. streaming works, whether the proxy buffers or streams, and which component emits 413**.

Within **Proxies, Reverse Proxies, and Load Balancing**, never set one number and consider the job finished. Enforce **route-specific body caps, clear hard enforcement, backend decoded/parsed/file limits, timeouts, concurrency/resource budgets, logging, and boundary tests**. Across multi-hop proxies, close bypass paths, keep policies synchronized, and handle huge files safely via controlled streaming or pre-signed object storage.

In **SECURITY_NETWORK_SECURITY**, size limits reinforce WAFs, firewalls, segmentation, IDS/IPS, DNS protection, DDoS defenses, and layered architectures. They **contain blast radius and preserve availability**, though they never fix all DoS vectors or sanitize malicious content alone. Verify their value through **controlled boundary tests, operational telemetry, and smooth valid-user journeys**, not merely seeing HTTP 413 appear.

### References

- **RFC 9110 — HTTP Semantics:** HTTP status codes **413 Content Too Large**, **414 URI Too Long**, **431 Request Header Fields Too Large**, and related semantics.
- **RFC 9112 — HTTP/1.1:** framing, `Content-Length`, and `Transfer-Encoding`.
- **RFC 9113 — HTTP/2:** stream framing, headers, and HTTP/2 multiplexing.
- **RFC 9114 — HTTP/3:** HTTP over QUIC and stream semantics.
- **NGINX Documentation — `ngx_http_core_module`:** `client_max_body_size`, `client_body_buffer_size`, `client_body_timeout`, `client_body_temp_path`, and header limits.
- **NGINX Documentation — `ngx_http_proxy_module`:** `proxy_request_buffering`, `proxy_http_version`, and `proxy_buffering`.
- **Apache HTTP Server — Core Directives:** `LimitRequestBody` and related request limits.
- **Envoy Proxy Documentation — HTTP buffer filter:** configuration-specific request buffering and max request bytes.
- **OWASP File Upload Cheat Sheet:** file size/type controls, permissions, scanning, and storage isolation.
- **OWASP Denial of Service Cheat Sheet:** resource governance, concurrency/timeout caps, and DoS mitigation.
- **OWASP HTTP Request Smuggling Cheat Sheet:** risks from inconsistent parsing/framing across HTTP hops.
