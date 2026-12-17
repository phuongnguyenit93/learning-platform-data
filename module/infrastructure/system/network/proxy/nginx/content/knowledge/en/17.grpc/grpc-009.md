# Limitations of gRPC-Web and the Role of Translators

gRPC is designed for efficient RPC exchange over HTTP/2, with protobuf, metadata, and trailers. However, applications running inside a browser do not have full control over HTTP/2 the way a native gRPC client does: browsers restrict how frames are constructed, how certain headers are sent, and how HTTP trailers are read. Therefore, a browser cannot simply invoke a native gRPC endpoint the same way a Go, Java, or Python application does.

**gRPC-Web** is a protocol compatible with browser environments. It retains the familiar RPC and protobuf model, while adjusting request/response packaging so browser APIs can use it. In many architectures, a **translator/proxy** component receives gRPC-Web from the browser and converts it to native gRPC/HTTP/2 to call the backend. Envoy with the **grpc_web** filter is a common choice; some gateways or servers support gRPC-Web directly.

Nginx can sit in front of the translator to serve HTTPS, virtual hosts, routing, rate limiting, and logging. However, distinguish clearly: **Nginx's grpc_pass proxies native gRPC; it does not automatically convert gRPC-Web into native gRPC**. If the backend only understands native gRPC, a component that performs protocol translation is required between the browser and the backend.

This lesson belongs to the **gRPC** chapter of the **NETWORK_PROXY_NGINX** module. It focuses on browser limitations, wire protocol differences, the role of translators, CORS, streaming, Nginx configuration in front of Envoy/gateways, error diagnosis, and a verification lab. This is part of practicing Nginx as a reverse proxy with upstreams, TLS/HTTPS, WebSocket, rate limiting, logging, and diagnosing errors in front of backends.

## 1. Why Do Browsers Need gRPC-Web?

A native gRPC call typically uses HTTP/2 with these characteristics:

- HTTP method POST and a path identifying the service/method.
- Content type application/grpc.
- Protobuf messages framed in the gRPC format.
- Metadata transmitted via HTTP headers.
- RPC outcome represented via HTTP trailers, typically containing grpc-status and grpc-message.
- Streaming capable of operating in both directions over a single HTTP/2 stream.

Browsers can use HTTP/2 to load pages and call APIs, yet JavaScript APIs do not grant full control over HTTP/2 framing and trailers the way a native gRPC library does. Certain headers are controlled by the browser, and web apps cannot arbitrarily send every frame in the native gRPC format.

gRPC-Web adapts the protocol to work with the HTTP APIs browsers expose. Applications still define services and messages with protobuf, generate client code, invoke methods, and receive RPC results. The translation layer on the server/gateway handles the differences between the browser protocol and native gRPC.

### 1.1. Overall Architecture

~~~mermaid
flowchart LR
    B["Browser<br/>JavaScript gRPC-Web client"] -->|"HTTPS<br/>gRPC-Web"| N["Nginx<br/>TLS, virtual host, policy"]
    N -->|"HTTP proxy"| T["Translator<br/>Envoy grpc_web filter"]
    T -->|"Native gRPC / HTTP2"| G["gRPC backend"]
    G --> D[("Database / services")]
~~~

Roles:

| Component | Responsibility |
| --- | --- |
| **Browser client** | Sends gRPC-Web requests, protobuf payloads, metadata; reads response/trailer frames |
| **Nginx** | Terminates TLS, selects virtual host/location, proxies to translator, enforces ACLs/rate limits/logging |
| **Translator** | Converts gRPC-Web to native gRPC and converts native gRPC responses back to gRPC-Web |
| **gRPC backend** | Executes native gRPC services/methods, processes protobuf and statuses |

The translator does not have to be a separate process if the backend or gateway natively supports gRPC-Web. What is required is **a component that genuinely understands and translates gRPC-Web** before requests reach a native gRPC backend.

### 1.2. Native gRPC and gRPC-Web Are Not Two Names for the Same Wire Protocol

| Property | Native gRPC | gRPC-Web |
| --- | --- | --- |
| Common clients | Server apps, mobile, CLI, services | Browser JavaScript and compatible clients |
| Common transport | HTTP/2 | HTTP/1.1 or HTTP/2 via browser/gateway |
| Content type | application/grpc | application/grpc-web+proto or application/grpc-web-text |
| Messages | Protobuf in gRPC frames | Protobuf in gRPC-Web frames |
| Trailers | HTTP/2 trailers | Trailer frame encoded inside response body |
| CORS | Typically not an issue service-to-service | Must be handled when browsers call cross-origin |
| Streaming | Unary, server, client, and bidirectional streaming | Limited by protocol/client; commonly unary and server streaming |
| Translation | No translator needed if backend accepts native gRPC | Needs translator or direct server support |

## 2. Browser Limitations When Calling Native gRPC

### 2.1. Browsers Do Not Let JavaScript Applications Arbitrarily Control HTTP/2

A native gRPC implementation needs fine-grained control over HTTP/2 streams, pseudo-headers, metadata, frames, and trailers. Browsers manage these details inside their networking stack; JavaScript cannot instruct fetch/XHR to write arbitrary frames in the native gRPC format.

Notable differences:

- JavaScript cannot construct an arbitrary HTTP/2 DATA or HEADERS frame and write it straight to a socket.
- Browsers restrict certain request headers and manage HTTP/2 pseudo-headers.
- Web apps lack a universal API to read HTTP trailers the way native gRPC requires.
- Browsers enforce CORS policies on cross-origin requests.
- Request body streaming and duplex behavior depend on browser APIs and are not full equivalents of native gRPC client/bidirectional streaming.

gRPC-Web defines a packaging format suited to browser HTTP APIs, placing the RPC status inside the response content so JavaScript clients can read it.

### 2.2. Why Are Trailers a Problem?

In native gRPC, the backend usually sends HTTP/2 trailers at the end of the stream:

~~~text
grpc-status: 0
grpc-message: OK
~~~

Trailers carry the final outcome of the RPC. An HTTP response can transmit data first and only afterward send trailers indicating whether the RPC succeeded or failed. Traditional browser APIs do not expose trailers to JavaScript as native gRPC requires.

gRPC-Web places the trailer section inside **a special frame within the response body**. The client reads the body and decodes that frame to retrieve grpc-status, grpc-message, and required trailer metadata.

### 2.3. CORS Is a Browser Requirement

If a page at https://app.example.test invokes an RPC at https://rpc.example.test, that is a cross-origin request. The browser may issue a preflight OPTIONS request prior to the RPC depending on method/headers and CORS policy.

The gateway must respond with valid CORS headers for allowed origins, methods, and headers. Response headers such as grpc-status and grpc-message must be exposed so the JavaScript client can read them when needed. CORS is a browser policy; a CLI client does not necessarily enforce the same mechanism.

## 3. Structure of a gRPC-Web Request

A gRPC-Web request is typically an HTTP POST to the RPC path:

~~~http
POST /helloworld.Greeter/SayHello HTTP/1.1
Host: rpc.example.test
Content-Type: application/grpc-web+proto
X-Grpc-Web: 1
X-User-Agent: grpc-web-javascript/0.1
Accept: application/grpc-web+proto
~~~

Components:

- **POST**: HTTP method for the RPC.
- **Path**: typically `/package.Service/Method`.
- **Content-Type**: specifies binary or text gRPC-Web format.
- **X-Grpc-Web**: header marking the request as belonging to the gRPC-Web protocol.
- **X-User-Agent**: may be used by the client library to describe the client.
- **Authorization** or other metadata: used per the API's authentication policy.

Header names may be normalized in casing by browsers; HTTP header names are case-insensitive. The translator must recognize the proper content type and framing rather than relying solely on URL structure.

### 3.1. Two Common Content Types

| Content type | Packaging | Notes |
| --- | --- | --- |
| application/grpc-web+proto | Binary gRPC-Web | Commonly used for unary RPCs |
| application/grpc-web-text | Base64-encoded payload | Common when server streaming is needed across certain browser/client stacks |

Some client libraries add compression variants or content-type suffixes. Cross-check your client generator, translator, and backend versions; do not assume every implementation supports the same feature set.

### 3.2. Message Frame

gRPC-Web uses framing based on the gRPC layout: one flags byte, followed by a four-byte big-endian payload length, then the payload.

~~~text
+----------------+----------------------+--------------------+
| Flags: 1 byte  | Length: 4 bytes      | Message payload    |
+----------------+----------------------+--------------------+
~~~

Where:

- The low flag bit indicates compression status per the gRPC format.
- Normal data frames carry a data flag, typically 0x00 if uncompressed.
- Length represents payload byte count in network byte order (big-endian).
- Payload is the serialized protobuf message.

This is per-message framing, not the whole HTTP request. One HTTP body can contain multiple consecutive frames.

### 3.3. Trailer Frame in the Response

A gRPC-Web trailer frame uses a flag with a high bit set, typically 0x80, to mark a trailer block. After the flags byte and four length bytes comes the trailer content as a header block, for example:

~~~text
grpc-status: 0
grpc-message: OK
~~~

The gRPC-Web client reads the trailer frame at the end of the response body to determine the RPC result. For streaming responses, the trailer frame closes the flow and carries the final status.

Do not parse gRPC-Web responses manually by searching for the string grpc-status in the raw body while ignoring framing and Base64 mode. Use an appropriate client/protocol decoder.

### 3.4. HTTP Status 200 Does Not Imply RPC Success

A gateway can return HTTP 200 OK because transport and response framing succeeded, while the trailer frame still contains:

~~~text
grpc-status: 7
grpc-message: Permission denied
~~~

In gRPC, RPC state is represented by grpc-status; it is not equivalent to HTTP status. Observability must collect both HTTP status and gRPC status. Counting only HTTP 200 can make dashboards report success while RPCs fail at the application layer.

## 4. Functional Limitations of gRPC-Web

gRPC-Web lets browsers call RPCs, but does not provide every capability of native gRPC.

### 4.1. Client Streaming and Bidirectional Streaming

Standard gRPC-Web does not widely support full **client streaming** and **bidirectional streaming** like native gRPC. Common support patterns:

| RPC Type | Native gRPC | Common gRPC-Web |
| --- | --- | --- |
| Unary: one request, one response | Yes | Yes |
| Server streaming: one request, many responses | Yes | Supported in compliant clients/gateways; common JS gRPC-Web clients use text mode |
| Client streaming: many requests, one response | Yes | Not widely supported |
| Bidirectional streaming: simultaneous two-way | Yes | Not widely supported |

If a browser needs to send multiple messages continuously on a stream, design an alternative or use an appropriate transport. Options include:

- Sending multiple independent unary RPCs.
- Using server streaming when the business flow fits.
- Using WebSocket for a long-lived two-way channel.
- Moving upload/streaming into a server-side native gRPC service.
- Switching to a gateway/protocol supporting browser duplex if genuinely required.

Do not assume toggling a flag in Nginx adds client streaming to gRPC-Web; the limitation lies in the protocol/client implementation and translator.

### 4.2. Server Streaming Requires Checking the Mode

With the common gRPC-Web JavaScript client, **server streaming typically requires grpcwebtext mode**; binary grpcweb mode is commonly used for unary RPCs. Text mode Base64-encodes the response body to work with browser streaming APIs/implementations. Other clients/gateways may differ in support, so confirm a mode supported by both the client and translator.

When a server-streaming method works with a native client but fails from a browser, check:

1. Client generator and mode (grpcweb vs. grpcwebtext).
2. Whether the translator supports server streaming.
3. Whether the gateway buffers responses.
4. Whether Nginx proxy_buffering delays streamed data.
5. Whether timeouts and intermediaries keep the stream open long enough.

### 4.3. Browsers Do Not Support All Metadata Types Like Native Clients

Browsers restrict certain request headers and manage others automatically. A gRPC-Web client typically uses headers defined by the protocol/library, and custom metadata must be verified with both browsers and gateways. Do not assume arbitrary native gRPC metadata can be sent verbatim from JavaScript.

### 4.4. Compression and Binary/Text Modes

Compression, Base64 text mode, and content-type variants depend on the client library, translator, and backend. Base64 increases transmitted data size; it is not compression. For large payloads, consider:

- Using binary mode if supported by client/translator.
- Choosing compression consistently supported on both ends.
- Bounding message sizes.
- Monitoring CPU, memory, and network overhead of encoding/decoding.
- Avoiding multiple Base64 encodings across gateways.

## 5. Role of the Translator/Gateway

The translator accepts gRPC-Web and converts the protocol so a native gRPC backend can process it.

~~~mermaid
sequenceDiagram
    participant W as Browser gRPC-Web client
    participant N as Nginx
    participant T as Translator
    participant G as Native gRPC backend
    W->>N: POST + application/grpc-web
    N->>T: Proxy HTTP request
    T->>T: Decode gRPC-Web framing/metadata
    T->>G: Native gRPC over HTTP/2
    G-->>T: Protobuf response + HTTP/2 trailers
    T->>T: Encode gRPC-Web response/trailer frame
    T-->>N: HTTP response gRPC-Web
    N-->>W: Response body + trailer frame
~~~

A translator typically handles:

1. Accepting HTTP requests with a gRPC-Web content type.
2. Validating and decoding framing/flags/length while preserving protobuf payloads in RPC format.
3. Mapping required metadata to native gRPC headers.
4. Opening a native gRPC call over HTTP/2 to the backend.
5. Translating protobuf responses and status/trailers back to gRPC-Web format.
6. Handling CORS if configured with the corresponding filter.
7. Mapping transport/gateway errors appropriately and logging.

The translator does not replace backend business logic. Nor does it solve authentication/authorization automatically if the architecture has not defined how tokens, identities, and metadata are forwarded.

### 5.1. Envoy with the grpc_web Filter

Envoy provides the **envoy.filters.http.grpc_web** HTTP filter to convert gRPC-Web to native gRPC. This filter is placed inside the HTTP connection manager of the listener receiving browser requests.

An illustrative configuration fragment:

~~~yaml
http_filters:
  - name: envoy.filters.http.grpc_web
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.grpc_web.v3.GrpcWeb
  - name: envoy.filters.http.cors
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.cors.v3.Cors
  - name: envoy.filters.http.router
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
~~~

This is a **fragment**, not a complete Envoy bootstrap config. Listeners, routes, clusters, endpoints, TLS, CORS policies, and access controls must be declared completely for your Envoy version. Filter ordering must place translator/CORS before the router so requests are processed before dispatching to a cluster.

The native gRPC cluster must use HTTP/2 toward the backend. In Envoy's configuration, declare HTTP/2 upstream per your API/version; do not assume a regular HTTP/1.1 cluster becomes gRPC simply because the browser sends gRPC-Web.

### 5.2. Other Translator Options

Depending on architecture, you can use:

- **Envoy grpc_web filter**: Envoy receives gRPC-Web and forwards to a native gRPC cluster.
- **grpcwebproxy**: a dedicated proxy accepting gRPC-Web and translating to a gRPC server.
- **Backend with direct gRPC-Web support**: if the framework/server includes a compliant implementation, a separate translator may not be needed.
- **Integrated gateway**: an API gateway/service proxy with a gRPC-Web filter and auth/CORS policies.

**grpc-gateway** is commonly used to build a REST/JSON gateway for gRPC services. It does not automatically equate to a gRPC-Web translator in every configuration; check the exact enabled features and format required by clients.

### 5.3. A Translator Is Not a Standard Nginx HTTP Proxy

Nginx can forward HTTP requests to Envoy, yet plain HTTP proxying alone does not automatically:

- Decode gRPC-Web frames.
- Convert trailer frames into native HTTP/2 trailers.
- Translate grpc-status and metadata with proper semantics.
- Turn browser requests into native gRPC calls.

That is the job of the translator or a server directly supporting gRPC-Web.

## 6. Nginx Sitting in Front of a Translator

Common architecture:

~~~text
Browser
  -- HTTPS + gRPC-Web -->
Nginx
  -- internal HTTP or HTTPS -->
Envoy / gRPC-Web translator
  -- Native gRPC + HTTP/2 -->
gRPC backend
~~~

Nginx handles frontend TLS, virtual hosts, ACLs, rate limiting, request IDs, and logging. The translator handles protocol conversion. The backend only needs to implement native gRPC.

### 6.1. Configuring Nginx to Proxy to Envoy

Suppose Envoy listens for HTTP on 127.0.0.1:8080:

~~~nginx
# In the http context.
upstream grpc_web_gateway {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    http2 on;
    server_name rpc.example.test;

    ssl_certificate     /etc/nginx/certs/rpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/rpc.key;

    location / {
        # This is an HTTP proxy to the translator, not grpc_pass.
        proxy_pass http://grpc_web_gateway;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 60s;
    }
}
~~~

Nginx can accept HTTP/2 from browsers and forward HTTP requests to the translator over HTTP/1.1. The translator must accept that transport and understand gRPC-Web. Frontend HTTP/2 does not automatically make the Envoy upstream HTTP/2; Envoy establishes native gRPC/HTTP2 separately to the backend.

The **http2 on** directive uses syntax for newer supporting Nginx versions. On older versions, the common syntax is **listen 443 ssl http2**; pick according to your actual version without declaring both simultaneously. Check nginx -v, nginx -V, and run nginx -t before reloading.

If the Envoy listener requires TLS, use proxy_pass https://... and configure proxy_ssl_* to verify the translator's certificate. Do not send plaintext HTTP to a TLS-only listener.

### 6.2. Why Use proxy_pass Rather Than grpc_pass?

| Nginx Directive | Input/Target | Role |
| --- | --- | --- |
| proxy_pass http://grpc_web_gateway | HTTP/gRPC-Web to translator | Forwards HTTP requests to the translating component |
| grpc_pass grpc://native_grpc_pool | Native gRPC to gRPC backend | Proxies native gRPC; does not translate gRPC-Web |
| grpc_pass grpcs://native_grpc_pool | Native gRPC over TLS | Proxies native gRPC over TLS; does not translate gRPC-Web |

If a browser sends application/grpc-web+proto directly to a location using grpc_pass, Nginx does not automatically convert gRPC-Web framing into native gRPC. Native backends may reject it due to invalid content type, framing, or HTTP semantics.

### 6.3. When Does Nginx Proxy Native gRPC Directly?

If clients are native gRPC applications (not browser gRPC-Web), Nginx can use grpc_pass:

~~~nginx
upstream native_grpc_pool {
    server 10.0.3.11:50051;
    server 10.0.3.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name native-rpc.example.test;

    ssl_certificate     /etc/nginx/certs/native-rpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/native-rpc.key;

    location / {
        grpc_pass grpc://native_grpc_pool;
        grpc_set_header Host $host;
        grpc_read_timeout 60s;
        grpc_send_timeout 60s;
    }
}
~~~

This is native gRPC proxying, not gRPC-Web translation. If backends require TLS, use grpcs:// with the appropriate grpc_ssl_* directives.

## 7. CORS for gRPC-Web

Browsers may send a preflight OPTIONS request to ask whether the gateway permits the origin, method, and headers. The translator/gateway must have a CORS policy matching the web application.

Example preflight request:

~~~http
OPTIONS /helloworld.Greeter/SayHello HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent,grpc-timeout,authorization
~~~

The gateway may need to respond with:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: content-type,x-grpc-web,x-user-agent,grpc-timeout,authorization
Access-Control-Expose-Headers: grpc-status,grpc-message,grpc-status-details-bin
Vary: Origin
~~~

The actual list must match the client library and application metadata. Some clients may also send grpc-accept-encoding, grpc-encoding, x-accept-content-transfer-encoding, or other compatible headers.

### 7.1. Exposing Headers So JavaScript Can Read Status

Headers such as grpc-status, grpc-message, or grpc-status-details-bin must be exposed if the client needs to read them from response headers. With gRPC-Web, the trailer frame resides in the body; client libraries decode status from that frame. CORS expose headers do not replace trailer-frame decoders, yet are still required for metadata headers used by the implementation.

### 7.2. Origin Allowlists and Credentials

If using cookies or credentials:

- Allow only specific Origins, e.g., https://app.example.test.
- Do not combine Access-Control-Allow-Origin: * with credentials.
- Enable Access-Control-Allow-Credentials: true only when genuinely needed.
- Include Vary: Origin so caches do not mix CORS responses across origins.
- Do not treat CORS as authentication or authorization.

### 7.3. Handle CORS Intentionally at a Single Layer

CORS can be handled at Envoy, Nginx, or the backend. Avoid configuring multiple layers that each add Access-Control-Allow-Origin, causing duplicate or conflicting header values.

A sensible pattern is letting the **translator/gateway** handle CORS close to the gRPC-Web protocol, while Nginx handles TLS, virtual hosts, and edge policies. If you choose Nginx as the CORS layer, define OPTIONS handling and prevent Envoy from adding CORS headers a second time.

## 8. Streaming, Timeouts, and Buffering

### 8.1. Unary RPC

A unary RPC has one request and one response. This is the case best suited to gRPC-Web:

~~~text
Browser -> gRPC-Web request
Translator -> native gRPC unary call
Backend -> one protobuf response + status
Translator -> gRPC-Web response/trailer frame
Browser <- RPC result
~~~

Requests usually finish quickly, yet still require deadlines, timeouts, and message size limits. If the browser client times out before the backend finishes, business state may become ambiguous for write operations; use idempotency keys or status-lookup mechanisms.

### 8.2. Server Streaming

Server streaming sends multiple responses for one request. When supported by client and translator, the gateway must stream data incrementally without holding the entire response in a buffer before flushing.

In Nginx:

~~~nginx
location / {
    proxy_pass http://grpc_web_gateway;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_read_timeout 5m;
}
~~~

proxy_buffering off can help streamed responses reach the browser sooner rather than waiting for Nginx buffers. However, configuration must reflect the streaming mode of the client/translator and actual workloads. It cannot add streaming capability if the client or translator does not support it.

### 8.3. Client Streaming and Bidirectional Streaming

If a browser application needs to send many messages within one RPC or simultaneously in both directions, standard gRPC-Web does not fully support this. Alternative designs include:

- Multiple unary RPCs with sequence numbers and idempotency.
- WebSocket for a two-way channel.
- Separate HTTP upload followed by a unary RPC signaling completion.
- Native gRPC from another backend/service on the browser's behalf.

Choose the transport based on application semantics rather than forcing a single protocol everywhere.

### 8.4. Timeouts at Nginx and Translator

Timeouts to consider:

| Layer | Timeout | What to Know |
| --- | --- | --- |
| Browser client | Deadline/request timeout | Time the application waits for a result |
| Nginx → translator | proxy_connect_timeout | Time to establish connection to gateway |
| Nginx → translator | proxy_send_timeout | Wait interval between request writes |
| Translator → Nginx | proxy_read_timeout | Wait interval between response reads |
| Translator → backend | Native gRPC deadline/timeout | Upstream processing budget |
| Backend | Application deadline | Bounds work and dependencies |

proxy_read_timeout is typically the interval between reads from upstream, not the total RPC lifetime. If server streaming emits no messages during that window, Nginx can close the connection. Coordinate deadlines and heartbeats/keepalives per protocol capabilities.

## 9. Metadata, Authentication, and Authorization

gRPC-Web clients can send metadata such as authorization tokens, request IDs, or tenant context via HTTP headers. The translator must forward allowed metadata into native gRPC metadata understood by the backend.

Example:

~~~http
Authorization: Bearer eyJ...
X-Request-ID: 8a2c...
~~~

Principles:

- Permit only necessary metadata; do not arbitrarily forward every client-supplied header.
- Validate tokens at the gateway or backend per a consistent design.
- Do not trust client-asserted X-User-ID or X-Tenant-ID; use verified identities only.
- If Nginx strips or overwrites headers, ensure the translator/backend still receives the expected contract.
- Do not write tokens, cookies, or sensitive protobuf payloads into access logs.

### 9.1. Authentication at Nginx and Gateway

Nginx can enforce authentication at the edge, while aligning how identities are passed to the translator/backend. If Nginx uses auth_request, verification output must map safely to internal headers that clients cannot spoof.

The translator may validate JWT/OAuth or forward metadata to the backend. Regardless of which layer authenticates, the backend still needs method/resource authorization if required by policy. CORS only permits browsers to read responses; it does not prove a user is authorized to invoke RPCs.

### 9.2. Path and Service Authorization

gRPC paths normally identify service/method, for example:

~~~text
/billing.v1.InvoiceService/CreateInvoice
/billing.v1.InvoiceService/GetInvoice
~~~

ACLs/rate limits can be applied per path or method at the gateway. Still, normalize routes and avoid relying solely on client-supplied strings while skipping business authorization. A user authorized to call GetInvoice is not necessarily authorized to call CreateInvoice.

## 10. Logging and Multi-Layer Error Observability

A gRPC-Web request can traverse Nginx, translator, and backend. Each layer observes a different piece:

| Layer | Useful Logs |
| --- | --- |
| Browser | URL, HTTP status, CORS, grpc-status, client errors |
| Nginx | request path, status, upstream_addr, upstream_status, request_time |
| Translator | gRPC-Web content type, filter errors, route/cluster, native gRPC status |
| Backend | service/method, trace ID, auth result, processing latency, grpc-status |

### 10.1. Nginx Access Log

~~~nginx
log_format grpc_web_trace
    'rid="$request_id" '
    'request="$request" status=$status '
    'content_type="$http_content_type" '
    'origin="$http_origin" '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/grpc-web-access.log grpc_web_trace;
error_log /var/log/nginx/grpc-web-error.log warn;
~~~

This log reveals which translator received the request and the HTTP status at Nginx. It does not decode protobuf or trailer frames to extract gRPC status.

### 10.2. Distinguishing HTTP Status from gRPC Status

Example:

~~~text
Nginx access log:
  status=200
  upstream_status=200

Translator/backend log:
  grpc_method=/billing.v1.InvoiceService/CreateInvoice
  grpc_status=7
  grpc_message="Permission denied"
~~~

HTTP transport worked while the RPC was denied permission. Dashboards counting only HTTP 5xx will miss this failure class. Track metrics by grpc-status and method.

### 10.3. Cross-Layer Correlation ID

Nginx can generate $request_id and send X-Request-ID to the translator. The translator should preserve or map this ID into trace context per policy, and the backend logs the same trace/request ID. Across client retries, each HTTP request gets a new request ID; to group calls belonging to one business operation, the application should maintain a separate operation ID.

### 10.4. Metrics to Monitor

- RPC calls/s by service/method.
- HTTP status at Nginx and gateway.
- gRPC status across codes 0–16.
- Unary latency p50/p95/p99.
- Server-stream duration, message rate, and disconnects.
- Translator CPU/memory, active connections, and queues.
- CORS preflight failures.
- Native gRPC upstream connection/handshake failures.
- Payload sizes, Base64 overhead, and message-too-large errors.
- Authentication/authorization denials.

## 11. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Browser reports CORS error | Preflight not answered properly or missing allow/expose headers | OPTIONS response, Origin, allowed headers |
| HTTP 404 | Wrong route path or gateway lacks service/method route | /package.Service/Method, Envoy routes, backend service name |
| HTTP 415 Unsupported Media Type | Gateway does not accept gRPC-Web content type | application/grpc-web+proto/-text, translator filter |
| HTTP 400 | Invalid framing, content type, or headers | Translator logs, client library/version |
| HTTP 200 yet RPC fails | Non-zero grpc-status in trailer frame/header | Decode with client, gateway/backend gRPC status |
| HTTP 502 | Nginx cannot reach translator or upstream TLS failure | Nginx error log, upstream_addr, TCP/TLS |
| HTTP 503 | Translator/backend has no available cluster/peer | Envoy cluster health, backend readiness |
| HTTP 504 | Timeout between Nginx, translator, or backend | proxy timeouts, gRPC deadlines, backend latency |
| Unary works, server streaming fails | Client/mode/translator or incompatible buffering | grpcwebtext support, stream handling, proxy_buffering |
| Client streaming fails | Common gRPC-Web limitation | Change design or use native gRPC/another transport |
| Browser calling native gRPC backend directly fails | Missing gRPC-Web translator or backend lacks direct support | Place Envoy/gateway or enable direct support |
| grpc_pass returns protocol/content error | Sending gRPC-Web into native gRPC proxy | Use proxy_pass to translator |
| Backend does not receive Authorization | Header not forwarded or wrong metadata mapping | Nginx headers, translator config, backend interceptors |
| Preflight succeeds yet RPC gets 403 | CORS permitted while auth/authorization denied | Token, identity, method ACL |
| Fails only on large payloads | Message/body size limits, Base64 overhead, buffering | Client/gateway/backend limits |
| Nginx buffers response until stream ends | Proxy buffering or translator not flushing | proxy_buffering, gateway streaming mode |

### 11.1. Investigation Order

1. Confirm the browser sends requests to the right HTTPS host/path.
2. Check preflight OPTIONS and CORS responses.
3. Verify the request has a valid gRPC-Web content type.
4. Confirm Nginx selects the right location and translator upstream.
5. Inspect Nginx error/access logs to distinguish 502/503/504.
6. Inspect translator logs: did the filter accept gRPC-Web and which cluster did it route to?
7. Confirm the cluster connects to the backend using native gRPC/HTTP2.
8. Compare HTTP status with gRPC status.
9. Check method, protobuf schema, metadata, and authorization.
10. For streaming, check mode, buffering, timeouts, and disconnects at each hop.

## 12. Lab: Nginx in Front of an Envoy gRPC-Web Translator

This lab outlines how to verify the browser → Nginx → Envoy → native gRPC backend path. You need a sample gRPC backend, Envoy with the grpc_web filter, Nginx, and a gRPC-Web client generated from the protobuf service. Use a local/staging environment and do not expose test backends publicly.

### 12.1. Prepare a Sample gRPC Service

Example Hello service:

~~~protobuf
syntax = "proto3";

package helloworld;

service Greeter {
  rpc SayHello (HelloRequest) returns (HelloReply);
}

message HelloRequest {
  string name = 1;
}

message HelloReply {
  string message = 1;
}
~~~

The native gRPC backend implements helloworld.Greeter/SayHello on an internal port, e.g. 127.0.0.1:50051 in the lab. The backend speaks HTTP/2/native gRPC and does not need to handle gRPC-Web itself when the translator sits in front.

### 12.2. Configure the Envoy Translator

In Envoy's HTTP listener, enable filters envoy.filters.http.grpc_web and envoy.filters.http.cors before the router. Route path /helloworld.Greeter/SayHello to the gRPC backend cluster. The cluster must use HTTP/2 upstream.

Required configuration elements:

~~~yaml
# Illustrative fragment, not a complete Envoy bootstrap.
http_filters:
  - name: envoy.filters.http.grpc_web
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.grpc_web.v3.GrpcWeb
  - name: envoy.filters.http.cors
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.cors.v3.Cors
  - name: envoy.filters.http.router
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
~~~

Routes and clusters must be declared separately. For example, a CORS policy on the route can allow exact origin https://app.example.test, methods POST/OPTIONS, client-sent headers, and expose grpc-status and grpc-message. The cluster must point to the native gRPC backend and use HTTP/2; verify cluster syntax for your deployed Envoy version.

### 12.3. Place Nginx in Front of Envoy

Example Nginx HTTPS listener:

~~~nginx
upstream grpc_web_gateway {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    http2 on;
    server_name rpc.lab.test;

    ssl_certificate     /etc/nginx/certs/rpc-lab-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/rpc-lab.key;

    location / {
        proxy_pass http://grpc_web_gateway;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        proxy_read_timeout 60s;
    }
}
~~~

In this architecture, Nginx uses proxy_pass to Envoy because Envoy accepts HTTP/gRPC-Web. Envoy is the component translating gRPC-Web to native gRPC. If Nginx used grpc_pass in this location, gRPC-Web requests would not automatically be translated.

### 12.4. Test CORS Preflight

From a machine able to reach the lab endpoint:

~~~bash
curl -i -X OPTIONS \
  https://rpc.lab.test/helloworld.Greeter/SayHello \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent,grpc-timeout,authorization'
~~~

Expect a response with allow-origin matching the origin, methods POST/OPTIONS, and the required request headers. If you receive 404/405 or missing CORS headers, check which layer handles OPTIONS and the CORS policy on Envoy/Nginx. Do not add * alongside credentials arbitrarily just to make tests pass.

### 12.5. Call RPC with a Browser gRPC-Web Client

Generate a client from the protobuf file using your project's gRPC-Web toolchain. In JavaScript, the client calls Greeter.SayHello against https://rpc.lab.test, sending HelloRequest{name: "Nginx"} and receiving HelloReply. The client library must be configured with the right binary/text mode and transport.

In Developer Tools → Network:

1. Verify the request goes to /helloworld.Greeter/SayHello.
2. Check Content-Type is application/grpc-web+proto or application/grpc-web-text.
3. If cross-origin, observe the OPTIONS preflight.
4. Check the HTTP response status.
5. Let the client library decode the trailer frame and observe grpc-status.
6. Correlate Nginx access logs, Envoy logs, and backend RPC logs via request/trace ID.

### 12.6. Compare with Native gRPC

If the backend enables reflection or you have a proto descriptor, call directly with grpcurl:

~~~bash
grpcurl -plaintext \
  -d '{"name":"Nginx"}' \
  127.0.0.1:50051 \
  helloworld.Greeter/SayHello
~~~

The command above tests **native gRPC directly against the backend**, not gRPC-Web and not passing through Nginx/Envoy. It verifies the backend service works before troubleshooting the translator. If the backend uses TLS, drop -plaintext and configure the appropriate CA/server name.

### 12.7. Test Intentional Faults

- Disable the grpc_web filter in Envoy: observe gRPC-Web requests failing to convert properly.
- Change the route path: observe HTTP 404.
- Drop a required request header on the client: observe translator/client errors.
- Change Origin to a value outside the allowlist: observe CORS/authorization policy behavior.
- Point the cluster to an invalid port: observe Envoy upstream connection failures.
- Set short timeouts in staging: observe deadlines/504s and distinguish HTTP status from gRPC status.

After each test, restore configurations and confirm a unary RPC succeeds. Never alter production gateways to reproduce these faults.

### 12.8. Lab Limitations

- The Envoy fragment must be integrated into a complete bootstrap matching your version.
- The lab focuses on unary RPCs; server streaming requires verifying client mode and gateway support.
- grpcurl only tests native gRPC.
- Curl OPTIONS only verifies preflight, not protobuf RPC success.
- Testing true gRPC-Web requires a protobuf-generated client library/browser.

## 13. Limitations and Architectural Choices

| Need | Suitable Approach |
| --- | --- |
| Browser calls unary RPC | gRPC-Web + translator or server with direct support |
| Browser receives server stream | gRPC-Web if supported by client/translator; typically verify text mode and buffering |
| Browser sends client stream/bidirectional stream | WebSocket or another transport; native gRPC in environments without browser restrictions |
| Service-to-service RPC | Native gRPC/HTTP2, no gRPC-Web needed |
| Public REST/JSON API | REST API or JSON gateway; do not force every consumer onto gRPC-Web |
| Non-HTTP TCP protocol | Nginx stream or appropriate TCP proxy |
| Browser needs continuous two-way messages | WebSocket generally fits better than standard gRPC-Web |

### 13.1. gRPC-Web Does Not Replace REST Everywhere

gRPC-Web fits when:

- The system already has protobuf service contracts.
- You want code generation and type-safe clients.
- Browsers primarily need unary or server streaming.
- You can operate a translator/gateway and CORS/auth policies.

REST/JSON can be a better fit when APIs require broad compatibility across the browser ecosystem, standard HTTP tooling, HTTP caching, or consumers without protobuf.

### 13.2. Do Not Add a Translator Merely Because the Backend Uses gRPC

If every client is a native service, adding a gRPC-Web translator introduces an extra hop and unnecessary operational overhead. Only add it when browser clients or genuine compatibility requirements exist.

### 13.3. Do Not Confuse gRPC-Web with WebSocket

gRPC-Web remains HTTP-based RPC with message/trailer framing. WebSocket is a long-lived two-way frame channel. If business logic requires continuous client message sending paired with concurrent server pushes, WebSocket may be simpler; if you need typed unary/server-stream RPCs and protobuf contracts, gRPC-Web may fit.

## 14. Nginx and gRPC-Web Deployment Checklist

1. Identify whether consumers are browser gRPC-Web or native gRPC clients.
2. Verify the native gRPC backend works independently before adding a translator.
3. Choose a translator/server supporting gRPC-Web and verify version/protocol compatibility.
4. Enable the grpc_web filter or direct gRPC-Web support.
5. Configure the native gRPC cluster to use HTTP/2 upstream.
6. Define service/method routes with exact package and method names.
7. Configure CORS origins, methods, request headers, expose headers, and credentials.
8. Place Nginx HTTPS frontend in front and proxy to the translator using proxy_pass.
9. Do not use grpc_pass expecting automatic gRPC-Web translation.
10. If Nginx → translator uses TLS, enable certificate and hostname verification.
11. Forward Authorization/metadata per allowlist; do not trust client-asserted identity headers.
12. Verify binary/text content types and streaming modes.
13. Design timeouts, message sizes, buffering, and deadlines across every hop.
14. Collect HTTP status and gRPC status separately.
15. Correlate Nginx, translator, and backend using trace/request IDs.
16. Test CORS preflight, unary success, gRPC errors, unavailable backends, and timeouts.
17. If using server streaming, verify Base64/text mode, response flushing, and buffering.
18. If client/bidi streaming is needed, choose another transport or native gRPC client.

## 15. Practice Exercises

### Scenario A — Browser Calls Native gRPC Directly

A JavaScript app uses fetch to send POST /inventory.Stock/GetItem with Content-Type: application/grpc to a native gRPC backend. The backend works when called from a Go client, yet the browser fails.

**Task:** explain how browsers restrict HTTP/2 framing/trailers, contrast native gRPC with gRPC-Web, and propose a translator.

### Scenario B — Nginx Uses grpc_pass for gRPC-Web

~~~nginx
location / {
    grpc_pass grpc://grpc_backend;
}
~~~

The browser sends application/grpc-web+proto, yet the backend reports protocol/content-type errors.

**Task:** explain why grpc_pass is not a translator, propose Nginx proxy_pass to an Envoy grpc_web filter, and describe the protocol at each hop.

### Scenario C — HTTP 200 Yet RPC Fails

The browser Network tab shows HTTP 200, while the client receives Permission denied.

**Task:** explain how grpc-status differs from HTTP status; identify the trailer frame and how to observe the error at the translator/backend.

### Scenario D — Preflight Fails

The browser sends OPTIONS with Origin https://app.example.test and request headers content-type, x-grpc-web, authorization, and grpc-timeout. The gateway only permits content-type.

**Task:** identify why the browser blocks the RPC, write appropriate allow-headers, expose grpc-status/grpc-message, and state why wildcard cannot be combined with credentials.

### Scenario E — Server Streaming Buffers Responses

Native gRPC server streaming works, yet the browser only receives all messages when the stream finishes.

**Task:** check client mode, grpcwebtext support, translator streaming, and proxy_buffering; explain why disabling buffering in Nginx cannot enable streaming if the translator or client lacks support.

### Scenario F — Bidirectional Streaming Required

A chat app wants browsers to send continuous messages while the server pushes responses concurrently on the same RPC session.

**Task:** analyze standard gRPC-Web limitations and compare WebSocket, multiple unary RPCs, or a gateway supporting another transport.

### Scenario G — Native Backend Healthy Yet Gateway Fails

grpcurl calls the backend successfully, whereas browser gRPC-Web receives 502.

**Task:** break down checks across Nginx → translator, translator filters/routes, translator → native gRPC cluster, HTTP/2 upstream, and CORS. Why does grpcurl success not prove the gRPC-Web path works?

### Scenario H — Misleading Success Logging

A dashboard tracks only HTTP 2xx and reports 99.9% success. Backends record many grpc-status=7 and grpc-status=14 events.

**Task:** explain both RPC error groups, propose metrics by grpc-status/method, and describe how to join Nginx, Envoy, and backend logs.

### Scenario I — Lab

Stand up a native Greeter service, Envoy grpc_web filter, and Nginx HTTPS frontend. Test preflight, call unary with a browser client, compare with direct grpcurl to the backend, then change routes and clusters to reproduce 404/502.

**Task:** capture evidence at each hop and identify which component performs gRPC-Web translation.

### Self-Check Questions

1. Why can't browsers call native gRPC the way a Go/Java client does?
2. Which browser limitations does gRPC-Web address?
3. What are the two common gRPC-Web content types?
4. What special flag does a trailer frame carry and what information does it hold?
5. Why does HTTP 200 not prove RPC success?
6. Which streaming types are commonly supported by gRPC-Web and what limitations should you remember?
7. Why might server streaming require text mode in some client implementations?
8. What conversion steps does a translator perform?
9. Which Envoy filter converts gRPC-Web to native gRPC?
10. Why must the native gRPC cluster use HTTP/2 upstream?
11. Should Nginx use proxy_pass or grpc_pass to forward to an HTTP gRPC-Web translator?
12. Which client/protocol type is grpc_pass suited for?
13. Which headers must CORS preflight permit?
14. What information does Access-Control-Expose-Headers let JavaScript read?
15. Why does CORS not replace authentication?
16. Is a REST/JSON grpc-gateway synonymous with a gRPC-Web translator?
17. Why does grpcurl success not prove browser gRPC-Web works?
18. How do you distinguish HTTP status from grpc-status?
19. How does Nginx proxy_buffering affect server streaming?
20. If bidirectional streaming from browsers is needed, what alternative architectures exist?

**Conclusion:** gRPC-Web allows browsers to use RPC and protobuf within the constraints of HTTP APIs, yet lacks the full capabilities of native gRPC—particularly client/bidirectional streaming and trailers. When a backend only understands native gRPC, a **genuine translator** such as Envoy's grpc_web filter or a directly supporting server/gateway is required. Nginx can terminate HTTPS and proxy HTTP to the translator; grpc_pass is for native gRPC and does not translate gRPC-Web automatically. Design CORS, auth, HTTP/2 upstreams, timeouts, streaming modes, and observability properly; always measure both HTTP status and grpc-status to know whether RPCs actually succeeded.
