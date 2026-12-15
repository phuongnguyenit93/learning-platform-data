# Request Size Limits for Network Services: Bounding Inputs to Protect APIs and Network Resources

Within the **API and network service security** chapter of the **SECURITY_NETWORK_SECURITY** module, **request size limits** are the set of caps governing how much data a network service permits to be received, forwarded, decoded, parsed, and processed in **a single request or message unit**. They provide practical defense against exhausting **RAM, CPU, file descriptors, bandwidth, buffers, disk space, and backend resources**.

Examples: a JSON endpoint expecting a few kilobytes receives hundreds of megabytes; a client sends excessive header fields; a tiny compressed archive expands into gigabytes upon decompression; or an HTTP/2 session opens many concurrent streams carrying large messages. Whether caused by client bugs, legitimate load spikes, or intentional abuse, without explicit resource budgets, proxies, WAFs, API gateways, or applications can collapse.

**Limiting requests is more than setting one max body size.** You must specify what data is counted, at which stage it is measured, whether decompression occurs, how streaming or multipart uploads work, which layer may reject, what HTTP response is returned, and whether bypass paths exist on another gateway.

After this lesson, you can:

- Distinguish **request-line/URI, headers, body, file parts, decoded payload, gRPC messages, HTTP streams**, and their respective thresholds.
- Understand limits under **`Content-Length`, `Transfer-Encoding: chunked`, HTTP/2, or HTTP/3** without blindly trusting client-declared byte counts.
- Design layered controls from **CDN/WAF, reverse proxy, and API gateway** down to **application, parser, queue, and storage**.
- Read illustrative NGINX configs for **`client_max_body_size`, `client_body_buffer_size`, and `client_body_timeout`** and explain why they are not interchangeable.
- Protect **JSON, XML, multipart uploads, compressed payloads, WebSockets, and gRPC**, including long-lived streaming requests.
- Distinguish **`413`, `414`, `415`, `429`, `431`, and `503`** as well as proxy- vs. backend-generated responses.
- Budget resources, monitor, safely test limits, and reduce false positives for legitimate requests.

## 1. The Problem: How Many Resources Can One Request Consume?

A typical API request traverses multiple layers:

~~~mermaid
flowchart LR
    C["Client / SDK / IoT device"] --> E["CDN / WAF / Edge"]
    E --> L["Load balancer / Reverse proxy"]
    L --> G["API gateway"]
    G --> A["Application / Parser"]
    A --> S["DB / Object storage / Queue"]
    E -. "Size / limit / telemetry" .-> O["SOC / SRE / Observability"]
    L -. "Bytes / buffering / 413" .-> O
    G -. "Route quotas" .-> O
    A -. "Decode / memory / validation" .-> O
~~~

At each layer, **the request takes a different representation**: bytes on the wire, body bytes after HTTP framing, payload after decompression, parsed JSON/XML structures, application objects, temp files, or queue records. A cap checking only **`Content-Length`** may fail to stop an app from allocating RAM structures hundreds of times larger.

| Resource | How Large Requests Impact It | Signals to Monitor |
|---|---|---|
| **Ingress bandwidth** | Clients transmit excessive bytes, especially on uploads or telemetry | Bytes/s, throughput, ingress drops |
| **Proxy buffers / RAM** | Many request bodies and headers held concurrently | RSS, heap, per-request buffers, OOMs |
| **Temporary disk** | Reverse proxies spill large bodies to temp files | Free space, I/O, inodes, temp file count |
| **CPU** | JSON/XML/protobuf parsers, decompression, signature checks, antivirus | CPU time/request, saturation, parser duration |
| **App workers / queues** | Large requests process slowly, hold slots, build queues | In-flight requests, queue wait, timeouts |
| **DB and object store** | Payloads generate heavy writes/queries or huge objects | Write bytes, DB pool, transaction time |
| **TLS, sockets, and conntrack** | Long or concurrent connections carrying large body streams | Active connections, streams, FDs, conntrack usage |
| **Monitoring and logging** | Writing raw bodies or huge headers into logs | Log pipeline drops, storage usage, ingest cost |

**Size limits do not replace rate limits or connection limits.** One giant request and one million tiny requests cause overload via different mechanisms. Architecture requires independent budgets for each.

### 1.1. Legitimate Requests Can Still Be Large

Legitimate workloads vary:

1. Standard CRUD APIs typically accept a few kilobytes of JSON.
2. IoT devices send telemetry batches of several hundred kilobytes.
3. Users upload images or documents tens of megabytes in size.
4. Customers upload large videos via **resumable/chunked application uploads**.
5. gRPC or WebSockets exchange messages of varying sizes.

**Never pick one global threshold based on only the smallest or largest request.** Enforce a **safe baseline at ingress** and tailor **policies per route, method, media type, user/tenant, and business need**. Large-upload exceptions require dedicated bounds, authentication, quotas, storage controls, and monitoring.

## 2. Defining "Request Size" Precisely

The term **request size** can refer to distinct quantities:

| Quantity | What Is Counted? | Limit Example |
|---|---|---|
| **Request target / URI** | Path, query string, HTTP/1.x request target | Max URI length and query parameter count |
| **HTTP header block** | Combined header names/values and per-field bounds | Total header bytes, field count, cookie/auth header size |
| **Encoded body size** | Body bytes after HTTP transfer framing is stripped, potentially **before `Content-Encoding` decompression** | Max body 1 MiB |
| **Decoded body size** | Bytes after decompression or content decoding per policy | Max decoded body 4 MiB |
| **Multipart total size** | Entire body including boundaries, field data, file parts, and metadata | Max multipart 25 MiB |
| **Per-file / per-part size** | Bytes of each individual file or part inside multipart | Max 20 MiB per file |
| **Object count / field count** | Number of parts, JSON items, XML nodes, or elements | Max 5 files, 50 fields |
| **Parser complexity** | Depth, nesting, token count, entity references, or parse duration | Max JSON depth 32 |
| **gRPC message** | One gRPC message after framing/decompression handling | Max received message per service |
| **WebSocket frame/message** | Frame size and reassembled message size across frames | Max message 256 KiB |
| **Aggregate concurrency** | Total bytes buffered/parsing across concurrent requests | Total buffer/queue budget |

**1 MiB = 1,048,576 bytes.** Always state **`MiB`/`MB`** explicitly so policy authors expecting 1,000,000 bytes do not mismatch tools calculating powers of two. Proxies interpret suffixes like **`k`/`m`/`g`** according to their own rules; verify against your deployed version.

### 2.1. Header Size and Body Size Are Separate Controls

A 1 KiB request body carrying dozens of headers or oversized cookies can still exhaust proxy parser/buffers. **Body limits do not replace header limits.** Likewise, overly long URIs/queries need their own policy.

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 48
Authorization: Bearer <redacted-token>

{"item":"demo","quantity":2,"note":"example"}
~~~

This is a **conceptual** snippet; `Content-Length` here illustrates the header field rather than serving as an exact measurement of the displayed JSON string. Real byte accounting counts **HTTP-transmitted octets per protocol rules**, not Unicode character counts or estimates.

**`Authorization` and `Cookie`** headers sometimes grow large due to bloated JWTs, many cookies, or session bloat. Raising header limits indefinitely to paper over login errors masks the root cause and widens the DoS surface.

### 2.2. Raw Bytes, Decoded Bytes, and Objects Are Three Distinct Budgets

Consider a body using `Content-Encoding: gzip`:

~~~text
HTTP wire body length:                120 KiB
Length after Content-Encoding decode:  18 MiB
Objects allocated on JSON parse:       May exceed 18 MiB RAM
~~~

A gateway capping **120 KiB compressed** could let payloads expand to 18 MiB or more at the app layer. Track **compressed bytes, decompressed bytes, expansion ratio, parse depth, and CPU time** separately whenever compressed request bodies are accepted.

Some proxies/WAFs **do not automatically decompress** bodies before checking size limits. Never claim decoded payloads are protected without verifying actual filter/decompression ordering.

## 3. HTTP/1.1: `Content-Length` and `Transfer-Encoding`

### 3.1. When the Client Sends `Content-Length`

**`Content-Length`** declares body size per HTTP semantics. If the declared `Content-Length` exceeds policy and the server/proxy inspects it, the system can **reject early** without reading the entire body.

~~~text
Client:
  POST /api/profile
  Content-Length: 12582912

API ingress policy:
  Max request body: 1048576 bytes

Expected result:
  Reject per policy (typically HTTP 413),
  without allocating a 12 MiB buffer to process the body.
~~~

However, **`Content-Length` is client-supplied metadata**. Never treat it as proof of exact byte count across all protocols/scenarios. HTTP servers must enforce framing, reject malformed requests, and **count bytes actually received/ingested into the body**.

### 3.2. When the Body Uses Chunked Framing

With **HTTP/1.1 `Transfer-Encoding: chunked`**, total body length may be **unknown upfront** when the request begins. Proxies/apps must tally received content incrementally and **abort reading/parsing upon exceeding the cap**, rather than checking `Content-Length` alone.

~~~text
Streamed body ingestion:
  accumulated = 0
  for each decoded HTTP body chunk:
      accumulated += chunk.byteLength
      if accumulated > route.maxEncodedBodyBytes:
          reject request as too large
          stop expensive processing and clean up resources
~~~

This is **conceptual pseudocode**, not a custom HTTP parser. Let a **maintained HTTP stack** handle chunk framing, headers, trailers, and connection state. Never build a custom HTTP parser by scanning `Content-Length` or boundaries manually.

### 3.3. Request Smuggling/Desynchronization and Framing Consistency

Across multi-proxy chains, risk emerges when **frontend and backend disagree on request boundaries** (e.g., malformed or conflicting framing headers). This is independent of max body size; byte caps alone will not fix it.

Defensive principles:

- Use supported, patched HTTP parsers and reverse proxies.
- **Reject ambiguous/invalid request framing** per protocol policy.
- Minimize untested HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3 conversions.
- Align **`Content-Length`, `Transfer-Encoding`, trailers, and connection reuse** handling across hops.
- Test **authorized invalid-framing fixtures** in staging to confirm frontend/backend agreement.

Never test request desynchronization techniques against services you do not own to evaluate your policies.

### 3.4. `Expect: 100-continue`

HTTP/1.1 clients can send **`Expect: 100-continue`** to check with the server before transmitting a large body. If the gateway sees the request violates limits based on headers/authorization, it can reject early per protocol.

Still, do not rely on this mechanism for protection: **not all clients send `Expect`**, some do not wait long, and bodies may lack declared lengths. Enforcing **actual received byte limits** remains mandatory.

## 4. HTTP/2 and HTTP/3: Multiple Streams on One Connection

HTTP/2 transports requests as **streams** over one TCP connection; HTTP/3 uses **QUIC streams** over UDP. The simple rule "one TCP connection = one request" no longer applies.

~~~mermaid
flowchart TB
    C["Single client connection"] --> S1["Stream 1: /api/search"]
    C --> S2["Stream 3: /api/events"]
    C --> S3["Stream 5: /upload"]
    S1 --> G["Proxy / API gateway"]
    S2 --> G
    S3 --> G
    G --> L["Per-stream body limit + aggregate concurrency/buffer budget"]
~~~

### 4.1. Separate Per-Stream and Per-Connection Limits

A system must govern:

1. **Per-request/per-stream body limit**.
2. **Header list limit** after HPACK (HTTP/2) or QPACK (HTTP/3) decoding per stack capabilities.
3. **Concurrent active streams** per connection and per listener.
4. **Total buffered bytes** across active request streams.
5. **Flow control and timeouts** so clients cannot hold resources idle indefinitely.
6. **Upstream concurrency caps**, since one client connection can fan out into many backend tasks.

Wire-compressed headers **do not mean small decoded header blocks**. Cap **header list/metadata size** at the HTTP parser and application, not just wire bytes.

### 4.2. `Content-Length` in HTTP/2/3

An HTTP/2/3 request may carry a valid `Content-Length` in appropriate contexts, yet framing uses **DATA frames/streams** rather than HTTP/1.1 chunked coding. Thus:

- Never apply an HTTP/1.1 chunked parser to HTTP/2/3.
- Verify consistency between declared `Content-Length` and actual DATA bytes per protocol rules.
- Measure body bytes after HTTP framing without lumping all frame headers into "body limit" unless policy explicitly specifies so.
- Account for proxy **downgrades** to HTTP/1.1 upstreams; limits must retain consistent meaning across translation.

### 4.3. Aggregate Limits

If each stream allows 2 MiB and 1,000 streams run concurrently, the system could ingest **around 2,000 MiB of body data** in short order before parser overhead. That figure **need not sit in RAM simultaneously** with proper streaming/buffering, yet per-stream limits alone cannot protect node resources.

Use **concurrency budgets, bounded buffers, connection/stream limits, and admission control**, validated with telemetry rather than guessing from a single setting.

## 5. Classifying APIs Before Picking Thresholds

Classification table by **business contract and traffic profile**:

| Endpoint Type | Typical Payload | Policy to Consider |
|---|---|---|
| **Authentication / token** | Small JSON or form, auth metadata | Tight body, header/cookie limits, rate/abuse controls |
| **CRUD REST JSON** | A few KiB up to explicit business cap | Encoded body + parsed structure + schema constraints |
| **Batch/telemetry ingestion** | Hundreds or thousands of events | Total bytes, item count, per-event size, per-tenant quota |
| **GraphQL** | JSON with query and variables | Body size **and** query complexity/depth/cost limits |
| **File upload** | Multipart or binary body | Total body, per-file size, count, MIME validation, storage quota |
| **Compressed payload ingestion** | gzip/br/supported compression | Encoded bytes, decoded bytes, expansion ratio, CPU/time |
| **gRPC unary** | Single request/response message per RPC | Max received message, metadata size, RPC deadline |
| **gRPC streaming** | Sequence of messages per stream | Per-message, aggregate stream, concurrency, backpressure |
| **WebSocket** | Frames/messages across long sessions | Max frame/message, aggregate rate, connection lifetime |
| **IoT/binary protocols** | Length-prefixed frames or datagrams | Validate message length pre-allocation, per-device quotas |

**Values below are illustrative, not recommended defaults:**

~~~yaml
# Example policy for discussion, NOT standard syntax for any API gateway.
default:
  max_encoded_body: "256 KiB"
  max_header_list: "16 KiB"
  max_uri_length: "4 KiB"

routes:
  - path: "/api/profile"
    methods: ["POST", "PUT"]
    max_encoded_body: "256 KiB"
    max_json_depth: 32
  - path: "/api/telemetry/batch"
    methods: ["POST"]
    max_encoded_body: "2 MiB"
    max_decoded_body: "8 MiB"
    max_events: 1000
  - path: "/uploads"
    methods: ["POST"]
    max_encoded_body: "25 MiB"
    max_files: 5
    max_per_file: "20 MiB"
    require_auth: true
    storage_quota: "Per user / tenant policy"
~~~

When using policy-as-code, specify **whether bytes are measured pre- or post-decompression**, unit rounding, which hop checks, and how unknown-length bodies are handled.

### 5.1. Effective Limit Across Multi-Tier Chains

Suppose:

~~~text
CDN/WAF edge         : 10 MiB body
Reverse proxy        : 4 MiB body
API gateway          : 2 MiB body
Application JSON     : 1 MiB body
~~~

If every tier measures **the same body representation**, a 1.5 MiB request passes the CDN/proxy/gateway and gets rejected by the application. The **effective limit** is the lowest cap along the path—but only when every tier measures **the exact same quantity**.

If the edge counts compressed bytes while the app counts decoded bytes, you cannot simply take the minimum of the four numbers. Document each control's **definition, units, processing order, and error-emitting point**.

### 5.2. Avoid Giving Low-Privilege Routes Broad Exceptions

A large upload endpoint may need a dedicated policy, but **that does not justify a 100 MiB body limit across all of `/api/`**. Scope limits by:

- Approved route and HTTP method.
- Identity/user/tenant post-auth, while keeping baseline **pre-auth** protection.
- Content type and actual parser.
- Concurrency, bytes-per-minute, or storage quotas.
- Environment, path, network zone, and valid devices.

Never treat client-sent **`Content-Type`** as proof a payload is safe; the application must verify and parse only supported formats/types.

## 6. Where Do Reverse Proxies, WAFs, and API Gateways Limit Bodies?

Layers have distinct roles:

~~~mermaid
flowchart LR
    C["Client"] --> E["CDN / WAF: early size/abuse control"]
    E --> P["Reverse proxy: header/body/buffer/time"]
    P --> G["API gateway: route/auth/quota"]
    G --> A["App parser: decoded/semantic limits"]
    A --> D["Storage/DB: object/file/quota"]
    E -. "413 / other rejection" .-> C
    P -. "413" .-> C
    G -. "413 / 429" .-> C
~~~

### 6.1. Edge/WAF: Reject Early Where Possible

Placing body/header caps at the **Internet ingress** cuts wasted bytes entering deeper layers. Still, verify:

- Does the CDN/WAF have a **maximum inspection size** smaller than its **maximum accepted request size**?
- How are payloads above inspection size handled: **rejected, inspection-bypassed, log-only, or partially inspected** per configuration?
- If the WAF inspects only the first few KiB, could unchecked trailing content reach your application?
- Can **direct-to-origin** traffic, VPN/private paths, or alternate load balancers bypass the edge?
- Are HTTP/2/3, compressed bodies, and multipart requests inspected with matching semantics?

**WAF inspection limit does not equal request size limit.** Some WAFs stop inspecting bytes past a threshold while still forwarding the request, depending on product/policy. Verify real behavior in every mode.

### 6.2. Reverse Proxy: Bounded Reading and Buffering

Reverse proxies can **buffer the entire request before forwarding upstream**, spill large ones to temp files, or **stream requests** to backends. Each option affects resources differently:

| Approach | Benefit | Risk to Control |
|---|---|---|
| **Buffer before `proxy_pass`** | Inspect/abort before backend gets full body; isolates slow clients from upstreams | RAM/disk usage, added latency, needs temp storage quotas |
| **Streaming passthrough** | Saves proxy body storage; supports large uploads | Exposes backend to slow clients, partial writes, requires streaming enforcement |
| **Direct-to-object-storage upload** | Keeps heavy bytes off API workers/proxies where supported | Needs size/TTL/content-type/identity quotas and post-upload checks |

Disabling buffering **does not automatically make systems safer**; it can shift pressure onto backends, tying up upstream connections and worker slots longer.

### 6.3. Backend: The Final Limit That Cannot Be Omitted

Even with a 1 MiB edge limit, the backend must still enforce its own caps because requests can arrive from **internal services, service meshes, VPNs, localhost, or alternate gateways**. Internal callers do not get unlimited body privileges.

Applications must reject oversized/schema-violating payloads **before feeding unbounded data into parsers or databases**, alongside authentication and authorization at the appropriate points.

## 7. Sample NGINX Configuration for Request Size Limits

This example illustrates an **authorized private reverse proxy**. It is not a full production config; add TLS hardening, auditing, WAF, rate limits, trusted proxy chains, monitoring, and rollback plans for your platform.

~~~nginx
events {
    worker_connections 2048;
}

http {
    upstream api_backend {
        server 10.20.30.11:8080;
        server 10.20.30.12:8080;
    }

    log_format request_limits
        '$time_iso8601 source=$remote_addr '
        'uri=$uri status=$status request_bytes=$request_length '
        'request_time=$request_time upstream=$upstream_status';

    server {
        listen 443 ssl;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/api-chain.pem;
        ssl_certificate_key /etc/nginx/tls/api.key;

        # Baseline limit for endpoints without dedicated exceptions.
        client_max_body_size    256k;
        client_header_timeout   10s;
        client_body_timeout     15s;
        client_body_buffer_size 128k;
        proxy_request_buffering on;

        access_log /var/log/nginx/api-limits.log request_limits;

        location /api/ {
            client_max_body_size 1m;
            proxy_pass http://api_backend;
        }

        location /uploads/ {
            # Use only for upload routes with backend authentication/quotas.
            client_max_body_size 20m;
            proxy_pass http://api_backend;
        }
    }
}
~~~

`api.example.test` is an example name; backend IPs are private ranges. This snippet shows only relevant directives and **does not define full firewalling, authentication, authorization, or body-parser policies**.

### 7.1. Reading Each Directive Accurately

| Directive | Meaning | What It Is NOT |
|---|---|---|
| **`client_max_body_size`** | Max request body size per NGINX semantics; settable in `http`/`server`/`location` | Not a limit on headers, JSON nesting, or decoded payloads |
| **`client_body_buffer_size`** | Buffer size used while NGINX reads body; larger bodies spill to temp files | Not the hard max request size |
| **`client_body_timeout`** | Wait timeout while reading body from client under **inactivity between reads** semantics | Not total upload deadline |
| **`client_header_timeout`** | Wait timeout to receive full headers per NGINX logic | Does not cap total header byte size by itself |
| **`proxy_request_buffering`** | Controls whether NGINX buffers the body before forwarding upstream | Does not replace body limits or disk quotas |
| **`request_length`** | Log variable recording request length per NGINX definition | Not decompressed JSON size |
| **`proxy_pass`** | Forwards request to designated upstream | Does not validate backend business logic or schema |

In NGINX, exceeding **`client_max_body_size`** typically yields **`413 Content Too Large`**. When sending oversized bodies, some clients may observe connection resets/aborts depending on rejection timing and HTTP handling; test with real clients.

### 7.2. Pre-Deployment Verification Items

1. **Route matching:** does `location /uploads/` match exact real upload endpoints without alternate bypass routes?
2. **Units:** confirm `256k`, `1m`, `20m` against NGINX version semantics and acceptance tests.
3. **Header limits:** configure dedicated request-line/header field and buffer caps as needed.
4. **Temporary files:** ensure NGINX has write permissions and sufficient dedicated space/quotas without filling the root filesystem.
5. **Timeouts:** `client_body_timeout` does not measure total upload duration; enforce overall budgets in the app or elsewhere if needed.
6. **Upstream:** confirm the app enforces compatible limits; NGINX does not guarantee small decoded bodies in the backend.
7. **TLS/SNI:** ensure `api.example.test`'s cert is valid; test size limits over the real HTTPS endpoint.
8. **Logs:** `request_length` is helpful but is not decompressed size; never log raw `Authorization`, `Cookie`, or bodies.
9. **Validation:** validate syntax against the target version before rollout; run bounded positive/negative tests.

### 7.3. Why Proxy 413s Do Not Always Reach Backend Logs

If an edge/proxy **rejects before `proxy_pass`**, the application **never sees the request** and writes no application log. During triage, inspect **access/error logs at the 413-emitting layer** rather than assuming gateway bypass simply because backend logs are silent.

Conversely, if the proxy forwards and the app rejects due to a tighter cap, the backend's status propagates back to the client. Correlating via **request IDs/tracing and ingress logs** pinpoints the enforcing layer.

## 8. Streaming Controls: Do Not Wait Until Full Read to Check

A common mistake is **buffering the entire request body into RAM** before checking size. That lets oversized requests consume memory **before policy ever triggers**.

Pseudocode for bounded application/gateway streaming:

~~~text
policy = lookupVerifiedRoutePolicy(route, identity)

if declaredContentLength exists and declaredContentLength > policy.maxBodyBytes:
    reject(413)

bytesReceived = 0
for chunk in parserProvidedRequestBodyStream:
    bytesReceived += chunk.byteLength

    if bytesReceived > policy.maxBodyBytes:
        cancelParsingAndStorage()
        releaseTemporaryResources()
        reject(413)

    writeToBoundedSink(chunk)

finishValidation()
~~~

This is **conceptual pseudocode**, not an HTTP parser replacement for libraries/frameworks. Proper implementation requires:

- Reading the body stream **after the HTTP stack handles framing**, never gluing raw TCP bytes manually.
- Capping **actual received bytes** even when `Content-Length` is absent.
- Bounding **buffers** and sink write speeds (backpressure).
- Cleaning up **temp files, rolling back transactions, releasing quotas, and cancelling upstreams** upon breach.
- Knowing **where side effects begin**, as partial data may be written prior to hitting the limit.
- Checking **`Content-Encoding`** at the decompression layer so raw wire bytes are never confused with decoded bytes.
- Handling **response/connection draining** per HTTP stack to avoid desynchronizing keepalive connections.

### 8.1. Guarding Against Untrusted `Content-Length`

`Content-Length` can be missing, wrong, or handled unexpectedly. Never allocate buffers directly sized from a client-declared header without a **hard allocation ceiling** and validation.

An unsafe design pattern: allocating a RAM array directly from an unverified header length. Safer design uses **bounded streaming reads** and workload-sized memory caps.

### 8.2. Data Already Consumed Before Rejection

In streaming upload APIs, writing chunks straight into primary storage can leave **partial objects** if the final chunk triggers rejection. You should:

- Write to a **temporary/quarantine area** until overall validation and commit succeed.
- Use **atomic move/commit** or app protocols supporting resumable uploads.
- Delete or expire temp data on abort; alert on cleanup failures.
- Never publish objects before completing **size/type/authorization/malware checks** where required.

Size caps work best when **the system knows how to safely abort** an over-limit request.

## 9. Compressed Payloads and Decompression Bombs

Payloads using **`Content-Encoding`** like gzip can be tiny on the wire yet expand massively upon decompression. Beyond size, **CPU and decompression time** must also be bounded.

~~~mermaid
flowchart LR
    W["Encoded HTTP body: 100 KiB"] --> D["Decompressor"]
    D --> B["Decoded body: many MiB"]
    B --> P["JSON/XML Parser"]
    P --> O["Object graph and business logic"]
    W -. "Encoded bytes cap" .-> G["Defense budgets"]
    D -. "Decoded bytes/ratio/time cap" .-> G
    P -. "Depth/items/CPU cap" .-> G
~~~

### 9.1. Thresholds to Separate

| Threshold | Purpose | Mistake to Avoid |
|---|---|---|
| **Max compressed body bytes** | Cap ingested wire bytes | Does not stop tiny payloads from expanding hugely |
| **Max decompressed bytes** | Cap post-decompression output | Must measure **during decompression**, not after full expansion |
| **Max expansion ratio** | Detect abnormally tight compression | Can false-positive on valid repetitive data; pair with decoded size cap |
| **Max nesting/recursion depth** | Stop parsers from building overly deep trees | Tiny bodies can still incur huge parse cost |
| **CPU/time budget** | Stop runaway processing or costly decompression | Timeouts do not guarantee libraries free allocated memory automatically |
| **Max aggregate in-flight decoded bytes** | Prevent concurrent requests exhausting RAM | Per-request cap alone is insufficient |

If formats support nested compression/encodings, define a policy for **decoding layer count** and enforce checks at every step. Never trust file extensions or `Content-Type` blindly to trigger decompression.

### 9.2. XML, JSON, and Complex Data

Even small byte payloads can cause parsers to allocate massive object graphs via:

- Huge JSON arrays or deeply **nested objects**.
- XML entities/references when parsers leave unnecessary features enabled.
- Protobuf or binary formats with huge repeated fields/element counts.
- Tiny GraphQL query bodies driving **massive fan-out or computational complexity**.

Body limits are only layer one; also enforce **schema validation, depth/item counts, query complexity, timeouts, and DB/work quotas**. For XML, configure parsers to **disable external entity resolution and unneeded features** per threat model—not merely raising max body size.

## 10. `multipart/form-data` and File Uploads

In multipart requests, **total request size** includes boundaries and per-part metadata; a form carrying many fields/files can consume far more resources than "max file size" suggests.

### 10.1. Upload Limit Set

| Control | Goal |
|---|---|
| **Max total multipart body** | Keep total request within budget |
| **Max file count** | Stop tens of thousands of tiny files creating overhead |
| **Max per-file size** | Cap single files to business requirements |
| **Max field count/value length** | Bound metadata and parser allocations |
| **Max filename/part header length** | Prevent oversized part headers |
| **Memory-to-disk threshold** | Decide when to spill to temp storage instead of RAM |
| **Storage quota and lifetime** | Stop incomplete uploads filling disks/buckets |
| **Content validation** | Verify file type/magic bytes/format per business rules |
| **Malware scanning/quarantine** | Limit impact of untrusted files per policy |

**`client_max_body_size 20m`** at a reverse proxy does not automatically cap per-file sizes, file counts, or metadata in the application. Configure and test the app/framework multipart parser explicitly.

### 10.2. Filename and Format Handling

- Never trust client-supplied **filenames** directly as storage paths.
- Normalize names and assign server-generated IDs; prevent path traversal in storage layers.
- Check `Content-Type`, yet **never rely solely on client-supplied values**.
- Cap pages/frames/pixels when decoding PDFs/images or deep-parsed formats.
- Separate upload rights from file **read or execute** permissions.
- Bound temp retention and handle scan failures safely.

A request sitting right at 20 MiB can still produce a **giant decompressed file or decoded image bitmap**, requiring format-specific bounds.

### 10.3. Large Uploads via Object Storage

When legitimate files reach gigabytes, a better architecture is **direct upload to object storage** using temporary credentials instead of streaming bytes through API workers:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API service
    participant S as Object storage
    participant V as Validation / Scanner
    C->>A: Request upload permission with metadata
    A-->>C: Grant scoped/time-bounded upload authorization
    C->>S: Upload via approved mechanism
    S-->>A: Upload completion event / callback
    A->>V: Verify size, type, permissions, and content
    V-->>A: Pass / quarantine / reject
    A-->>C: File ready or rejection reason
~~~

**Signed upload URLs do not automatically guarantee size enforcement.** Depending on storage APIs, bind size conditions, HTTP methods, key prefixes, content types, expirations, and upload rights within supported features. Post-upload, **measure the actual stored object size**, verify checksums where applicable, and publish only after validation.

Never issue an upload URL permitting writes to arbitrary keys across a bucket. Constrain **identity, key prefix, TTL, usage count, and tenant quota** wherever possible.

## 11. gRPC, WebSockets, and Non-REST Network Services

### 11.1. gRPC

gRPC frames messages independently and typically runs over HTTP/2 with optional message compression. Distinguish:

- **Max receive message size** on gRPC server/client per framework and version.
- **HTTP/2 transport limits** and gateway body limits.
- **Max metadata/header list size**.
- **Unary RPCs** (single request message per semantics) vs. **client/bidirectional streaming** (many messages).
- **Per-message caps, aggregate stream caps, and stream lifetime/rates** each enforce distinct protections.
- **RPC deadlines, cancellations, and concurrent streams** prevent worker exhaustion.

A gRPC call may return **gRPC statuses like `RESOURCE_EXHAUSTED`** rather than a directly exposed HTTP 413, depending on enforcing layer, framework, and protocol. Do not rely on HTTP status codes alone to spot gRPC size violations.

### 11.2. WebSockets

After the HTTP Upgrade or WebSocket establishment, initial HTTP body limits **do not cap** individual **WebSocket frames/messages**.

Required controls:

- Max frame size and **max reconstructed message size** across fragmented frames.
- Rate limits on messages or bytes over time per identity/connection.
- Idle timeouts, heartbeats, and max connection lifetimes when appropriate.
- Aggregate buffer caps across concurrent clients.
- Backpressure for fast senders or slow receivers.
- Per-channel/event authorization—opening a WebSocket does not grant rights to send arbitrary messages.

### 11.3. TCP Binary Protocols

Custom network services often use **length-prefixed messages**:

~~~text
Message:
  [4-byte length field][payload bytes]

Server logic:
  validate length <= route/protocol maximum
  bound allocation and stream reads
  verify actual bytes and framing
  reject malformed/incomplete frame
~~~

Never allocate arrays/byte buffers directly from an unvalidated length field. Guard **integer bounds, signed/unsigned conversions, cumulative totals**, and per-session message counts.

### 11.4. UDP and IoT/Datagram Services

UDP lacks HTTP-style stream bodies, yet applications must still bound datagram sizes, fragmentation/reassembly, message counts, and parser cost. For protocols where responses can exceed requests, evaluate **reflection/amplification** risks; size caps work alongside source validation, rate limiting, and network policies.

## 12. Status Codes, Errors, and API Client Contracts

| HTTP Status | Typical Context | Handling |
|---|---|---|
| **`400 Bad Request`** | Invalid framing/syntax or general parse failure per server | Log internal cause; avoid leaking sensitive parser internals |
| **`413 Content Too Large`** | Request body exceeds server allowance | Client must shrink body/batch or use supported upload flow |
| **`414 URI Too Long`** | Request target/URI exceeds limit | Avoid stuffing payloads in query strings; use proper contract |
| **`415 Unsupported Media Type`** | Media type/encoding unsupported by endpoint | Client switches to valid format; do not misuse for size breaches |
| **`422 Unprocessable Content`** | Valid syntax yet fails API semantic rules | Fix content; distinct from byte caps |
| **`429 Too Many Requests`** | Time-based rate limit or quota hit | Back off per contract; honor `Retry-After` if present |
| **`431 Request Header Fields Too Large`** | One or more header fields exceed limits | Trim cookies/headers/metadata or fix client |
| **`503 Service Unavailable`** | Service temporarily unable to handle due to overload/maintenance | Check overload policy and retry budget |

**`413`** is standard for oversized request bodies, yet observed behavior can be affected by **connection resets, gRPC mapping, framework exceptions, or HTML proxy error pages**. Test from clients and at each hop rather than assuming the app always receives requests and returns 413.

### 12.1. Client-Friendly `413` Response Template

~~~json
{
  "type": "https://api.example.test/problems/request-too-large",
  "title": "Request body exceeds permitted size",
  "status": 413,
  "detail": "Maximum request body for this endpoint is 1048576 bytes",
  "requestId": "req-demo-006"
}
~~~

This is an **illustrative** Problem Details–style format; proxies do not automatically emit JSON like this. Disclosing limits helps clients fix requests, though some systems avoid exposing internals; balance usability against disclosure policy.

### 12.2. Should Clients Retry `413` Requests?

Without shrinking the body or changing the route, **retrying the exact oversized request fails repeatedly**, wasting capacity. Clients should:

1. Read documented API contracts and max sizes.
2. **Reduce batch size, chunk at the app layer, or use resumable uploads** where supported.
3. Never spoof `Content-Length` to evade limits.
4. Never retry endlessly; apply backoff and idempotency semantics only for recoverable errors.

**413 is not 429**; adding delay without shrinking payloads will not fix it.

## 13. How Request Size Limits, Rate Limits, and Timeouts Coordinate

Three controls complement—and never replace—one another:

| Control | Primary Question | Example |
|---|---|---|
| **Size limit** | How many bytes/objects may one request carry? | Max 1 MiB JSON |
| **Rate limit** | How many requests or bytes may an identity/tenant send over time? | 30 requests/s or bytes/min |
| **Concurrency limit** | How many simultaneous requests may hold resources? | Max 100 in-flight requests per route |
| **Timeout/deadline** | How long may an operation hold resources? | Total request deadline and body read inactivity timeout |
| **Storage/DB quota** | What total backend footprint is permitted? | 5 GiB files per tenant; DB pool |

### 13.1. Resource Sizing Example

Suppose a gateway allows **2 MiB** per request body with **300 concurrent request bodies** in flight. If buffered entirely in RAM, body data alone reaches:

~~~text
2 MiB/request x 300 requests = 600 MiB

Not yet counting:
  - Headers, TLS buffers, HTTP metadata
  - JSON object graphs / decoded data
  - App workers, logs, and caches
~~~

If the gateway streams in 64 KiB chunks, **active buffer usage** can be far smaller, yet concurrency, disk spill, upstream backpressure, and decoded payload allocations still matter.

**Never treat this math as real capacity sizing** without accounting for buffer copies, shared memory, compression, queues, allocator overhead, and slow-client behavior.

### 13.2. Slow Uploads

A client can trickle a request body under 1 MiB **very slowly**, holding a connection open for minutes. Size limits do not close slow connections; pair them with **body read inactivity timeouts, minimum data-rate policies where supported, connection quotas, and overall deadlines**.

Conversely, overly aggressive timeouts can drop valid users on weak mobile networks. Calibrate against real workloads and SLOs rather than treating every slow client as malicious.

### 13.3. Small but Expensive Requests

A 2 KiB GraphQL query can trigger thousands of nested queries, or a 1 KiB JSON payload can start an expensive computation. **Body size limits do not measure business cost**; add **query cost caps, resource quotas, execution timeouts, caching, concurrency limits, and authorization**.

## 14. Threat Model for Request Sizes on Network Services

| Threat / Misconfiguration | Cause or Impact Path | Controls to Verify |
|---|---|---|
| **Oversized body DoS** | Proxy/app accepts huge bodies | Early 413, max body on all ingresses, bounded streaming reads |
| **Oversized headers/cookies** | Header parser/buffers saturated | Header count/size limits, 431, cookie/session hygiene |
| **Very long URI/query** | Parser/router/logs waste resources | URI/query limits, 414, contract validation |
| **Compressed payload expansion** | Small compressed body expands hugely | Encoded + decoded size, expansion ratio, CPU/time budgets |
| **Deep JSON/XML/protobuf** | Parser burns CPU/RAM or recurses deeply | Depth/items/schema caps, hardened parsers |
| **Multipart part flood** | Thousands of tiny files/fields stay under total cap | Part count, per-file caps, total limit, temp disk quotas |
| **Incomplete/slow streaming** | Clients hold connections/buffers open | Read inactivity timeouts, connection/concurrency caps, backpressure |
| **HTTP framing inconsistency** | Proxy/backend disagree on request boundaries | Standards-compliant parsing, reject ambiguity, upgrade tests |
| **HTTP/2/3 multiplex saturation** | Many streams/messages on one connection | Per-stream body/header limits, concurrent streams, aggregate budgets |
| **Bypassing proxy size rules** | Origin or alternate gateway accepts direct requests | Network boundaries, service auth, limits at every ingress, negative tests |
| **Log/storage exhaustion** | Raw bodies logged or temp files never cleaned | Redaction, bounded logs, quotas, lifecycle cleanup |
| **Misconfigured per-route exception** | Large upload cap accidentally covers `/api` or anonymous traffic | Explicit route/method auth, config reviews, tests |
| **Request size false positives** | Limits below business need; CDN/proxy mismatch | Per-route baselines, app contracts, pilots, error metrics |
| **Retry storms after 413/5xx** | Clients resend unchanged oversized requests | Client SDK contracts, retry budgets, 413 non-retryable |

**The goal is not blocking all large requests.** The goal is **serving valid load within budget** while rejecting out-of-contract or malformed data before heavy impact occurs.

## 15. Observability: Measuring Which Limits Enforced Decisions

### 15.1. Essential Metrics

| Metric | Meaning | What to Distinguish |
|---|---|---|
| **Request body bytes** by route/method/tenant | Payload distribution and tail size | Wire/decoded/parsed bytes differ |
| **Header bytes/count** | Detect oversized metadata | Wire-compressed vs. decoded header list |
| **413/414/431 rate** | Requests rejected by size policies | Source: CDN, proxy, gateway, or app |
| **File upload size/count** | Track real upload usage | Do not confuse partial/failed uploads with completed ones |
| **Compressed/decoded ratio** | Spot large expansions | Available only with decompressor instrumentation |
| **Parser CPU/time/memory** | Spot tiny-but-expensive requests | Distinct from wire body bytes |
| **Proxy temporary disk usage** | Prevent file buffering filling volumes | Total disk, inodes, cleanup age |
| **Active requests/HTTP streams** | Measure concurrent byte exposure | TCP connections alone mislead for H2/H3 |
| **Client read timeouts/aborts** | Spot overly slow or dropped uploads | Do not automatically attribute to attackers |
| **Backend OOM/GC/worker saturation** | Post-limit pressure | Could be parsers, DB, retries, or bugs |
| **Policy drift / route overrides** | Detect unapproved limit changes | Review by version/env/owner |

### 15.2. Illustrative Log Schema

~~~json
{
  "timestamp": "2026-11-28T03:40:12Z",
  "requestId": "req-size-006",
  "service": "api.example.test",
  "route": "/api/profile",
  "method": "POST",
  "status": 413,
  "enforcementPoint": "reverse-proxy-01",
  "policyId": "api-profile-body-1m",
  "limitType": "encoded_body_bytes",
  "maxBytes": 1048576,
  "observedBytes": 1310720,
  "bodyFullyReceived": false,
  "identityCategory": "authenticated-user",
  "action": "reject"
}
~~~

This is a **custom illustrative schema**; **`observedBytes`** and **`bodyFullyReceived`** may be unavailable if the proxy rejects early from `Content-Length`. If logging **`declared Content-Length`** instead of received bytes, name the field clearly to avoid confusion.

**Never log raw request bodies, passwords, `Authorization`, `Cookie`, API keys, or uploaded files just to debug size limits.** Use counters, request IDs, policy IDs, and controlled hashes in access-restricted, retention-bounded logs.

### 15.3. Multi-Layer Correlation

~~~text
Client -> CDN -> WAF -> Reverse proxy -> API -> Parser -> Storage

Request ID: req-size-006
CDN:           accepted / recorded encoded bytes
WAF:           inspected relevant portion / action recorded
Reverse proxy: rejected 413 / route-size-policy
API:           no application request log for this ID
Storage:       no object created
~~~

This scenario is **completely normal**, as the proxy blocked the request before it reached the API. Absent backend logs do not prove log loss or WAF failure. Rely on **tracing IDs, timestamps, and per-hop policy outcomes**.

## 16. Case Study: JSON Endpoint Falsely Blocked After Gateway Rollout

### 16.1. Context

A device-management system ingests **telemetry batches**. The app team defined max payload **2 MiB** and **1,000 events/batch**; however, a newly deployed gateway imposed a global **1 MiB** limit across the entire API. Devices sending valid batches above 1 MiB began receiving 413s.

### 16.2. Synthetic Evidence

| Evidence | Observation | Conclusion |
|---|---|---|
| **E1 – API contract** | `/api/telemetry/batch` permits up to 2 MiB encoded body | Gateway 1 MiB mismatches contract |
| **E2 – reverse proxy log** | 413 spike on telemetry route under 1 MiB policy | Proxy likely rejecting before app |
| **E3 – application log** | Missing request IDs for 413 events | Consistent with proxy rejection, not log loss |
| **E4 – client telemetry** | Rejected payloads mostly 1.2–1.8 MiB | Valid contract range exceeding proxy cap |
| **E5 – resource baseline** | API/DB handle 2 MiB safely at expected batch rates | Retain quotas/CPU/item caps before raising edge |
| **E6 – staging tests** | 2 MiB passes, >2 MiB rejected, 1,000-event cap works | Policy alignment verified in test scope |

This is a **synthetic case**, not production data. Confirm whether **bytes are measured encoded or decoded**, since some devices compress telemetry.

### 16.3. Resolution

1. Confirm **route, method, and body representation** in the contract rather than changing global limits.
2. Add a **narrow exception for `/api/telemetry/batch`**, keeping tight baselines on other endpoints.
3. Verify the backend enforces **decoded-size, event-count, and per-device quotas**, not just 2 MiB.
4. Test payloads right below, at, and above thresholds, with `Content-Length`, unknown length, and compression if supported.
5. Roll out canary, track 413s and backend metrics, confirming **fewer false positives** without OOM/CPU spikes.
6. Update API docs and SDK batching/retry behavior; 413s should not retry identically forever.

**Lesson:** proper limits follow **contracts and backend capacity**, rather than copying one minimal cap across every route.

## 17. Case Study: Small Compressed Payload Overwhelms Parser

### 17.1. Context

An API enables **`Content-Encoding: gzip`** to save bandwidth. The proxy caps wire bodies at **1 MiB**, yet the app decompresses without checking decoded bytes. A request under 100 KiB expands into tens of MiB, spiking latency/GC and memory pressure under concurrent requests.

### 17.2. Investigation Flow

~~~mermaid
flowchart TD
    A["Encoded body < 1 MiB"] --> B["Proxy body size check: PASS"]
    B --> C["Application decompress"]
    C --> D["Decoded bytes very large"]
    D --> E["JSON parser + object allocation"]
    E --> F["CPU/RAM pressure / queue latency"]
    F --> G["Service degradation"]
    D -. "Block via decoded-size budget" .-> M["Mitigation"]
    E -. "Depth/items/time limits" .-> M
    A -. "Concurrency/bytes quota" .-> M
~~~

### 17.3. Controlled Mitigation

- Determine whether the app truly needs compressed request bodies; if not, **reject unsupported `Content-Encoding`** per contract.
- If needed, use a **streaming decompressor** that aborts upon breaching **max decoded bytes**.
- Enforce sensible **time/CPU, JSON depth, item count**, and memory budgets.
- Cap total **concurrent decompression operations** to prevent pressure amplification.
- Reject/quarantine before side effects; clean up buffers/temp files.
- Emit separate telemetry for compressed and decoded sizes rather than inferring from `Content-Length`.

Never just add RAM or raise max body size to fix this. Input bounds must execute **post-decompression and pre-parser**.

## 18. Authorized Testing Checklist

Tests below apply to **staging/labs or systems authorized by owners**, with bounded requests, bytes, concurrency, and duration. Never send resource-exhaustion payloads to public or third-party systems.

| Test | Safe Description | Expected Result |
|---|---|---|
| **P1 – valid small body** | JSON below limit, valid schema | Succeeds; logs right policy/request ID |
| **P2 – exact boundary** | Body at exact documented byte limit | Handled properly; no off-by-one rejection |
| **N1 – 1 byte over limit** | Fixture 1 byte larger than limit | 413 or contract error mapping; zero side effects |
| **N2 – large `Content-Length`** | Test request declares and sends over-limit body | Rejected early if supported; no excessive allocation |
| **N3 – unknown length / stream** | Staging client streams body without upfront length | Limit still enforced via received bytes |
| **N4 – encoded vs. decoded** | Lab-bounded expanding gzip fixture | Decoded cap/ratio/time budget rejects cleanly |
| **N5 – headers** | Lab header list exceeding policy | Rejected per header policy, not confused with body limit |
| **N6 – URI/query** | Staging request target exceeding cap | 414 or documented error behavior verified |
| **N7 – multipart count** | Many small files/fields exceeding count limit | Parser rejects; temp files cleaned up |
| **N8 – per-file size** | Single file part exceeding configured cap | Over-limit file not persisted |
| **N9 – JSON nesting/items** | Small-byte fixture exceeding depth/count | Validation rejects without RAM/stack overflow |
| **P3 – HTTP/2 or H3** | Bounded multi-stream request batch | Per-stream body/header caps and aggregate budget work |
| **N10 – gRPC/WebSocket** | Test message exceeding per-message cap | Rejected per protocol; session resources freed |
| **N11 – direct origin bypass** | Authorized internal origin path test | Cannot bypass edge size policies |
| **P4 – valid upload** | File within quota, authZ, and content policy | Upload/scan/commit succeeds cleanly |
| **F1 – mid-upload abort** | Lab client closes connection mid-body | Temp data cleaned up; quota refunded properly |
| **O1 – logs/alerts** | One valid and one oversized request | Logs record policy/hop/status without leaking secrets |

### 18.1. Minimum Acceptance Criteria

A size policy change is acceptable when:

- Routes declare clear **size definitions, units, ownership, and exceptions**.
- Contract-compliant requests are never falsely rejected at any hop.
- Over-limit requests fail **before or during bounded reading/parsing** without unbounded RAM/disk usage.
- **Compressed/decoded/multipart/message limits** are tested at every layer handling those formats.
- **HTTP/2/3, gRPC/WebSockets, VPN/private ingresses, and direct-origin paths** leave no policy bypasses.
- Temp resources and quotas are **freed on abort**, with no partial objects exposed.
- **Metrics for 413/431/414 and resource usage** distinguish edge/proxy/backend enforcement.
- Owner, canary rollout, rollback, and false-positive tracking are in place.

## 19. Runbook for 413 Errors or Resource Exhaustion

### Step 1 — Pinpoint the Error Source

Gather **request ID, timestamp, method/route, status, content type/encoding, and hop logs**. Check CDN/WAF, reverse proxy, API gateway, app, and storage. If the app never saw the request, an upstream proxy rejected it early.

### Step 2 — Identify the Limit Type

Is it **body**, **header**, **URI**, **multipart file**, **decoded payload**, **gRPC message**, or **tenant quota**? If a client gets 413 on a small body, inspect header/framing, actual received bytes, middleware, encoding, and route-specific rules.

### Step 3 — Compare Contract Against Config

Compare **accepted representations** and caps at every hop. A downstream tier measuring decoded body can exceed an edge tier measuring encoded bytes. Check recent version changes or canary rollouts.

### Step 4 — Verify Backend Capacity

Do not blindly raise limits just to stop 413s. Measure **RAM, temp disk, parser CPU, DB pools, object storage quotas, and in-flight requests** to confirm the backend handles larger sizes safely.

### Step 5 — Choose the Lowest-Risk Fix

Options: **shrink client batch sizes, chunk at the app layer, use resumable/direct uploads, add narrow per-route exceptions, enforce decoded limits**, or scale capacity safely. Never open unlimited caps API-wide or disable WAF/IDS because one upload endpoint needs larger bodies.

### Step 6 — Retest the Full Path

Test just below, at, and above limits, with/without `Content-Length`, compressed if supported, multipart, HTTP/2/3, and client aborts. Confirm **zero side effects on rejection**.

### Step 7 — Post-Change Monitoring

Watch 413 rates, client complaints, latency, CPU/RAM/temp disk, successful request counts, storage usage, and per-tenant anomalies. Record **config revision, ticket, owner, scope, and rollback triggers**.

## 20. Common Misconceptions

1. **"A 1 MiB body limit means no request can exceed 1 MiB."** Headers, URIs, framing, and parser overhead are not always inside body counts.
2. **"Checking `Content-Length` is enough."** Streaming/unknown-length requests and spoofed lengths exist; count actual received bytes.
3. **"HTTP/2 uses `Transfer-Encoding: chunked` like HTTP/1.1."** H2/H3 use their own stream framing.
4. **"One HTTP/2 connection holds one request."** Multiplexing carries many concurrent streams.
5. **"`client_body_buffer_size` is NGINX's hard body limit."** It sizes the buffer, not `client_max_body_size`.
6. **"`client_body_timeout` caps total upload duration."** In NGINX it mostly measures read inactivity intervals.
7. **"WAF inspection limit equals request acceptance limit."** Some WAFs stop inspecting past a limit while still forwarding requests, depending on policy.
8. **"CDN size limits remove the need for origin checks."** Direct origin/private ingresses can bypass the edge.
9. **"A 100 KiB gzip payload only takes 100 KiB of RAM."** Decompression and parsing can expand memory vastly.
10. **"A 20 MiB multipart limit automatically caps file counts and fields."** Enforce count/per-part/depth caps separately.
11. **"Raising the limit is always the right fix for 413."** Changing client contracts, batching, or endpoint design may be needed.
12. **"413 is rate limiting."** 413 is request content size; 429 is request rate/quota over time.
13. **"No app logs means the request never reached the system."** Reverse proxies can reject before `proxy_pass`.
14. **"JSON schema validation alone stops parser exhaustion."** Also bound bytes, depth, item counts, time, and concurrency.
15. **"Uploads within byte caps are automatically safe."** Content validation, malware scanning, storage quotas, and AuthZ still apply.
16. **"A timed-out request definitely wrote no data."** Backends may still run or have written partial objects.
17. **"Client-sent `Content-Type: image/png` is trustworthy."** Validate actual file content per policy.
18. **"One 1 MiB cap fits every service."** Telemetry, gRPC streams, uploads, and REST JSON have different needs.
19. **"Body limits replace concurrency/rate limits."** Many tiny requests can still exhaust resources.
20. **"Once 413 is returned, storage is clean."** Rejecting after partial writes requires cleanup/rollback.

## 21. Practice Exercises

### Exercise 1 — Find the Effective Limit

An API path has CDN limit **10 MiB**, reverse proxy **4 MiB**, gateway **2 MiB**, and application **1 MiB**. All measure **encoded HTTP body bytes**. Where is a 1.5 MiB request blocked?

**Hint:** at the application, assuming upstream hops forward and count the same metric. The effective cap is 1 MiB; never use `min` if one tier measures decoded bytes while another measures encoded bytes.

### Exercise 2 — Missing `Content-Length`

A client uploads using HTTP/1.1 chunked framing with no upfront total body length. The gateway checks only `Content-Length`. What design change is needed?

**Hint:** bound actual received bytes post-HTTP-framing during streaming, with buffer/storage ceilings, timeouts, and cleanup. No custom chunked parser is needed if the HTTP stack handles framing.

### Exercise 3 — Compressed Payload Expansion

Wire body is 80 KiB, expanding to 32 MiB after decompression. The edge caps encoded bodies at 1 MiB without decompressing; the app burns 64 MiB RAM parsing. Was edge policy violated, and what controls are missing?

**Hint:** probably **not** violating the encoded cap, yet the app needs **decoded-size/ratio/depth/concurrency budgets**. Edge and app must declare which byte metric they enforce.

### Exercise 4 — HTTP/2 Stream Saturation

One HTTP/2 connection carries 50 concurrent 1 MiB requests. Does a connection limit of 2 adequately protect the app?

**Hint:** no. Enforce **per-stream body size**, concurrent stream/request budgets, aggregate buffer/upstream caps, and service quotas.

### Exercise 5 — Multipart Uploads

An API permits up to 5 files, 10 MiB each, 25 MiB total request size. A client sends 100 files of 1 KiB each. Why must it still be rejected?

**Hint:** total bytes are small yet **file count** breaches the contract and creates parser/storage overhead; enforce part count independently of total bytes.

### Exercise 6 — 413 Spike After Rollout

A telemetry app hits 413s after moving to a new gateway. Contract permits 2 MiB, while the gateway allows 1 MiB. Should you raise the entire API to 10 MiB to stop errors?

**Hint:** no. Verify contract and backend capacity, grant a **narrow per-route exception**, test thresholds, event counts, and compression, and keep low baselines for other APIs.

### Exercise 7 — Design Threat → Control → Evidence

For a **`CDN/WAF → NGINX → API gateway → Java service → object storage`** stack supporting REST JSON, GraphQL, gRPC, and file uploads, map:

- Which layer measures **encoded body, decoded body, header/URI, part/message count, and parser cost** per route?
- Which hop emits **413/431/414**, and how do you tell proxy vs. application responses apart?
- How are missing `Content-Length`, HTTP/2 streams, and compressed bodies enforced?
- Which **rate/concurrency/deadline/storage quotas** complement per-request size limits?
- How do you **keep secrets out** of logs and clean up partial uploads on rejection?
- Which **positive/negative/abort tests** prove policies hold for valid and over-limit requests?

**Hint:** start from real input shapes and API contracts, choose limits in **exact units** at each **trust boundary**, and design telemetry verifying enforcement hop by hop.

## 22. Implementation Checklist for API, Network, and Security Teams

| Question | Expected Evidence |
|---|---|
| Inventory exists for routes/methods and valid payload sizes? | API contracts, p95/p99 request sizes, owners |
| Encoded, decoded, header, URI, and object-count limits defined? | Policy-as-code with units and scope |
| Missing or untrusted `Content-Length` handled safely? | Streaming limit tests and reject logs |
| HTTP/2/3 enforce per-stream and aggregate concurrency caps? | Gateway config, stream/request metrics |
| WAF inspects needed payload portions without silent bypasses? | WAF inspection behavior tests |
| Direct-origin/private access shares equivalent size controls? | Network restrictions + negative tests |
| NGINX `client_max_body_size` placed in exact locations? | Config review and per-route 413 tests |
| `client_body_buffer_size`/temp disk bounded by quotas? | Proxy memory/disk monitoring, cleanup tests |
| Compressed requests have decoded-size/time policies? | Decompression fixtures and encoded/decoded metrics |
| Multipart enforces per-file/count/field limits? | Upload parser tests and storage quotas |
| gRPC/WebSockets enforce per-message and per-stream policies? | Protocol-specific tests |
| Clients have contracts and 413 guidance? | SDK docs, retry budgets, batching guidance |
| Rate/concurrency/deadlines paired with size limits? | Capacity/overload plan, measured SLOs |
| Logs carry request ID, policy ID, and reject source? | SIEM dashboard, sanitized event samples |
| Private data protected in logs/temp files? | RBAC, encryption/retention, redaction |
| Owner, canary, rollback, and false-positive tracking exist? | Change ticket, validation report |

## 23. Summary

**Request size limits for network services** ensure each request consumes only data and resource volumes consistent with **API contracts and system capacity**. Proper implementation distinguishes **URIs, headers, encoded bodies, decoded bodies, multipart files/parts, gRPC messages, WebSocket messages, and concurrent HTTP streams**, because a single max-body number cannot cover every resource-exhaustion vector.

In a **SECURITY_NETWORK_SECURITY** architecture, enforce layered input controls: **CDN/WAF rejecting early where possible, reverse proxies checking framing/size/buffers, API gateways applying per-route and per-identity quotas, applications bounding parsers/decoded content, and storage enforcing file and access rules**. Pair size limits with **rate limiting, connection/concurrency controls, timeouts, backpressure, IDS/IPS, and network monitoring** so neither high-rate small requests nor slow oversized ones slip through.

A policy succeeds when **legitimate requests meet SLOs**, **over-limit requests are blocked and safely release resources**, **no bypass paths exist**, and **logs, metrics, tests, and owners prove where limits apply and govern valid exceptions**.
