# Protecting gRPC and HTTP/2 Over the Network

A microservices system may migrate from REST/HTTP/1.1 to gRPC to reduce serialization overhead, support streaming, and multiplex concurrent streams over a single HTTP/2 connection. Yet changing protocols does not automatically make an API more secure: attackers can still use leaked credentials, invoke unauthorized methods, send oversized messages, hold streams open too long, or exploit discrepancies between the gateway and backend. In particular, **an authenticated TLS connection does not mean every RPC on that connection is permitted**.

**Protecting gRPC and HTTP/2 over the network** means simultaneously designing, implementing, and verifying multiple layers: **connection encryption, peer and caller authentication, RPC- and data-object-level authorization, resource consumption limits, connection/stream controls, proxy/gateway configuration, network segmentation, and observability**. It requires understanding both HTTP/2 characteristics (frames, streams, flow control, header compression) and gRPC behavior (services/methods, Protocol Buffers, metadata, status, deadlines, and streaming).

In the **SECURITY_NETWORK_SECURITY** module, this topic connects API protection with TLS, VPNs, firewalls, WAFs, IDS/IPS, NAC, cloud networking, and threat modeling. This lesson focuses on **verifiable defense and operations**. All commands, domains, addresses, and policy diagrams are educational examples; only test connections or inspect APIs within authorized scope.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **HTTP/2** as a multiplexed HTTP transport protocol from **gRPC** as an RPC model commonly using HTTP/2 and Protocol Buffers.
2. Explain **connection, stream, frame, pseudo-header, HPACK, flow control, SETTINGS, RST_STREAM, and GOAWAY** from a security perspective.
3. Describe the structure of a gRPC RPC including **service/method, metadata, message framing, trailers, and gRPC status**.
4. Design **TLS/ALPN, mTLS, service identity, JWT/OAuth, and method/resource authorization** with clear trust boundaries.
5. Identify risks of **stream/resource exhaustion, header abuse, request translation ambiguity, retry storms, oversized messages, and unbounded streaming**.
6. Apply **quotas, rate limits, concurrency caps, deadlines, message size limits, backpressure, circuit breakers, and retry budgets** across layers.
7. Control **gateways, WAFs, ingresses, service meshes, cloud load balancers, HTTP/2↔HTTP/1.1, and gRPC-Web** without losing caller identity.
8. Establish **logging, tracing, metrics, health checks, regression testing, and incident runbooks** for both allowed and denied access.

## 2. HTTP/2 and gRPC: Related, Not Identical

**HTTP/2** defines how HTTP messages are represented and transported, including multiplexing streams over one connection and compressing headers with HPACK. **gRPC** defines remote procedure call conventions with services, methods, requests/responses, metadata, deadlines, and statuses; standard gRPC implementations transmit RPCs over HTTP/2, typically with Protocol Buffers–formatted messages.

| Layer | Key Concepts | Security Questions |
|---|---|---|
| **IP/routing** | Subnets, VRFs, routes, firewalls | Do packets traverse the intended trust boundaries? |
| **Transport** | TCP, or QUIC in other architectures | Are connections rate-limited and monitored? |
| **TLS** | Server/peer authentication, encryption, ALPN | Right partner and right TLS termination point? |
| **HTTP/2** | Streams, frames, headers, HPACK, flow control | Can excessive streams, headers, or resources be consumed? |
| **gRPC** | Service/method, protobuf, metadata, status, deadlines | Is the caller authorized for this method and target object? |
| **Application** | Data, transactions, tenants, business logic | Can out-of-scope resources be read or modified? |

~~~text
      Caller / client
             |
             v
      gRPC stub / SDK
             |
        gRPC semantics
             |
      HTTP/2 streams/frames
             |
         TLS over TCP
             |
       Network / firewall
             |
      TLS termination/proxy
             |
      gRPC service + policy
~~~

**Not every HTTP/2 request is gRPC.** HTTP/2 can carry websites, JSON APIs, and many other HTTP requests. Conversely, variants like **gRPC-Web** may rely on transport mechanisms compatible with browsers/proxies, so actual support on each component must be verified.

## 3. HTTP/2 Components to Understand for Network Protection

HTTP/2 maintains one connection while allowing multiple independent **streams** to be interleaved, each carrying frames for an HTTP exchange. This improves efficiency but introduces limits that must be enforced per **connection, stream, request, and caller**.

### 3.1. Connection, Stream, and Frame

| Component | Description | Security Significance |
|---|---|---|
| **Connection** | Bidirectional transport channel, usually TCP/TLS | Cap connection count, timeouts, transport authentication |
| **Stream** | An HTTP/2 request/response flow within a connection | Enforce concurrency, deadlines, reset/cancel handling, resource budgets |
| **Frame** | Encapsulation unit of HTTP/2 information | Parser must validate sizes, sequences, and state |
| **Header block** | HTTP headers encoded with HPACK | Cap header size/count; protect decompression resources |
| **Data flow** | Payload exchanged in DATA frames | Cap message sizes, flow control, and backpressure |

An HTTP/2 frame has a **fixed 9-octet header** plus a payload whose length depends on the frame type and valid settings. Never write ad-hoc parsers treating frames as plain text; use a maintained HTTP/2 stack that enforces stream states and protocol limits.

### 3.2. Common Frame Types

| Frame | General Role | Signals to Monitor |
|---|---|---|
| **HEADERS / CONTINUATION** | Carries header blocks | Header count/size, abnormal frame sequences, header validation |
| **DATA** | Carries application data | Bytes, memory buffers, decompressed message size |
| **SETTINGS** | Exchanges connection parameters | Configuration spikes, concurrency/header/frame limits |
| **WINDOW_UPDATE** | Updates flow-control credit | Flow-control deadlocks, throughput/backpressure anomalies |
| **RST_STREAM** | Aborts or resets a stream | Abnormal reset/cancel rates, resource cleanup |
| **GOAWAY** | Signals stopping new streams and supports graceful shutdown | Connection closure, draining during deploys/failovers |
| **PING** | Checks/maintains connection liveness | Unusual frequency, processing cost |
| **PRIORITY** | Prioritization mechanism per relevant spec/implementation | Support differences; do not infer security policy from it |

Not every frame carries a business request. Specifically, **counting TCP connections** does not reflect the true number of running RPCs because one connection can multiplex many streams.

### 3.3. Pseudo-Headers and HTTP Rules

HTTP/2 uses colon-prefixed pseudo-headers, for example:

~~~text
:method: POST
:scheme: https
:authority: api.internal.example.test
:path: /inventory.v1.InventoryService/GetItem
content-type: application/grpc
~~~

Pseudo-headers have rules for ordering, validity, and allowed sets per message type. Applications and gateways must rely on proven HTTP/2 libraries and **normalize requests before applying policies**, preventing differing proxy/backend interpretations from creating control bypasses.

**`:authority` is not proof of caller identity.** It identifies the target host/authority of the request. Permission to invoke an RPC must come from caller authentication and separate authorization.

## 4. HPACK: Header Compression Is Not Encryption

**HPACK** reduces repeated bytes by representing headers via static tables, dynamic tables, and appropriate value encodings. It **provides no confidentiality or secrecy**: without TLS protecting the hop, HPACK does not stop a network observer from reading the decoded values.

Risks to evaluate:

1. **Oversized header lists** consuming memory, CPU, or exceeding proxy/backend limits.
2. **Mismatched compression/decompression**, where a system enforces limits on compressed wire bytes while the backend must process larger decompressed data.
3. Metadata containing **Authorization, cookies, tokens, or tenant IDs** getting logged or traversing unintended TLS termination points.
4. **Dynamic table churn** and decoder state adding load to header processors.
5. Non-compliant custom HTTP/2 handling creating parser/state inconsistencies.

Some header encoding mechanisms provide an option **not to index sensitive values**, but this is not a reason to treat tokens as safe from logs, memory dumps, or unencrypted hops.

### Defensive Practices

- Cap **header count, header list size, and metadata size** at both ingress and backend, per framework capabilities.
- Never write raw `Authorization`, `Cookie`, or secret metadata to access logs, spans, or tracing baggage.
- Avoid using arbitrary user input as header/metadata names, and validate values against schemas.
- Monitor header parse errors, 431/400 responses, gRPC error mappings, and rate-limited requests.
- Keep HTTP/2 libraries/proxies patched with security updates and run compatibility tests.

## 5. Flow Control, Concurrency, and Resource Exhaustion

HTTP/2 includes **stream-level and connection-level flow control** for **DATA frames**, helping receivers regulate data rates. However, flow control **does not solve all DoS vectors on its own**: header parsing, stream creation, application CPU, goroutines/threads, database connections, heap, and logs can still be consumed before or outside flow control.

~~~text
One HTTP/2 connection
           |
     +-----+-----+---------+
     |           |         |
   Stream 1    Stream 3   Stream 5   ... many streams
     |           |         |
   RPC A       RPC B     RPC C
     |           |         |
   CPU/DB      Cache     Streaming buffers
~~~

### Complementary Limits

| Limit | What It Prevents | Operational Note |
|---|---|---|
| **Connections/IP or principal** | Too many concurrent connections | Shared NAT/proxy IPs require identity awareness |
| **Concurrent streams/connection** | One peer spawning too many simultaneous RPCs | h2 limits may differ from worker-pool concurrency |
| **Concurrent RPCs/principal** | One user/service monopolizing backend slots | Requires post-authentication identity |
| **Max header list/metadata** | Header-parsing exhaustion | Count decompressed size |
| **Max request/response message** | Oversized payloads/gRPC messages | Account for decompressed size and app limits |
| **Memory and queue budgets** | Unbounded buffer/queue growth | Apply clear backpressure and rejection |
| **Request deadline/idle timeout** | Long-lived hanging RPCs | Controlled exceptions for legitimate long streaming |
| **Rate/byte quotas** | Bandwidth or API quota hogging | Scope by caller, method, and cost—not just TCP |

**There is no universal threshold suitable for all services.** A unary RPC reading metadata has a very different load profile from telemetry streaming or file upload. Set limits based on benchmarks, concurrency, latency SLOs, and backend capacity; test in staging before enabling blocking.

## 6. How a gRPC Message Is Represented Over HTTP/2

A gRPC RPC typically uses **HTTP POST**, a path representing **service/method**, a content-type in the **`application/grpc`** family, along with metadata and trailers. Each gRPC message payload has its own **message framing** layer; when using Protocol Buffers, payloads are schema-defined binary data.

~~~text
HTTP/2 request stream
  HEADERS:
    :method = POST
    :path = /inventory.v1.InventoryService/GetItem
    content-type = application/grpc
    authorization = [sensitive, redacted]

  DATA:
    gRPC message framing + serialized request

HTTP/2 response stream
  HEADERS:
    :status = 200
    content-type = application/grpc

  DATA:
    gRPC message framing + serialized response

  TRAILERS:
    grpc-status = 0
~~~

In standard gRPC over HTTP/2, each data message typically carries a **5-byte prefix** containing a compression flag and message length, followed by the message body. **Never manually parse raw bytes by splitting on character delimiters**; use maintained gRPC/Protobuf libraries.

### HTTP Status Differs from gRPC Status

| Information | Meaning |
|---|---|
| **HTTP `:status`** | HTTP-layer status; e.g., 200 can accompany a failed RPC result |
| **`grpc-status`** | gRPC-layer result code, usually carried in trailers |
| **`grpc-message`** | Error description if present; must not expose secrets/stack traces |
| **`grpc-status-details-bin`** | Binary error details per compatible implementation |

**HTTP 200 does not prove the RPC succeeded.** Inspect **`grpc-status`**, the request outcome, and application logic. If a proxy returns an HTTP error before gRPC headers/trailers complete, clients may map transport errors according to library rules; do not assume every error carries `grpc-status`.

## 7. Four RPC Types and Their Security Impact

| RPC Type | Message Flow | Areas to Protect |
|---|---|---|
| **Unary** | One request → one response | Object-level authorization, timeouts, request size |
| **Server streaming** | One request → many responses | Returned message/byte counts, quotas, stream termination |
| **Client streaming** | Many requests → one response | Total received data, rate, per-message validation |
| **Bidirectional streaming** | Both sides exchange messages on one stream | Per-message controls, session state, backpressure, idle timeout |

Example service definition in Protocol Buffers:

~~~proto
syntax = "proto3";

package inventory.v1;

service InventoryService {
  rpc GetItem(GetItemRequest) returns (GetItemResponse);
  rpc WatchItems(WatchItemsRequest) returns (stream ItemEvent);
  rpc UploadChanges(stream ItemChange) returns (UploadSummary);
  rpc Sync(stream SyncMessage) returns (stream SyncMessage);
}

message GetItemRequest {
  string item_id = 1;
}

message GetItemResponse {
  string item_id = 1;
  string tenant_id = 2;
  string display_name = 3;
}

message WatchItemsRequest {
  string tenant_id = 1;
}

message ItemEvent {
  string item_id = 1;
  string event_type = 2;
}

message ItemChange {
  string item_id = 1;
  string new_value = 2;
}

message UploadSummary {
  uint32 accepted_count = 1;
}

message SyncMessage {
  string correlation_id = 1;
  bytes payload = 2;
}
~~~

This is an **academic schema** without server code or auth mechanisms. The presence of a client-supplied **`tenant_id`** field **does not make it a trustworthy tenant identity**; the server must verify the caller is authorized for the corresponding tenant/object.

### Easily Overlooked Pitfalls in Streaming

- Authenticating only when opening the stream without checking permissions per object/message.
- Omitting **total byte limits** because each individual message stays under the cap.
- Client cancels the stream while the server keeps running an expensive task.
- Opening a stream and trickling or sending no data without idle/deadline policies.
- Automatically retrying a write stream without deduplication semantics.
- Logging entire messages, accidentally storing PII/tokens or exploding storage.

## 8. TLS, ALPN, and h2c: Know Exactly Which Hops Are Encrypted

For gRPC services over TLS, clients/servers typically use **ALPN** to negotiate **`h2`**. Do not assume port 443 guarantees every hop uses HTTP/2; HTTP/1.1 fallbacks can occur, or a proxy may terminate and translate protocols.

~~~text
          [gRPC Client]
                |
         TLS + ALPN "h2"
                |
         [Edge Gateway]
              /   \
       TLS/h2       cleartext h2c (if configured)
          |            |
    [Service A]     [Service B]
~~~

### Distinguishing Connection Modes

| Connection | Mechanism | Security Assessment |
|---|---|---|
| **HTTP/2 over TLS** | TCP/TLS, ALPN `h2` where appropriate | Provides encryption and server authentication if validated properly |
| **`h2c`** | HTTP/2 cleartext | No built-in TLS encryption/authentication; consider only inside managed trust boundaries with compensating controls |
| **mTLS + HTTP/2** | TLS authenticating both server and client per policy | Must map identity to RPC permissions |
| **HTTP/2 via TLS-terminating proxy** | Separate TLS hops | Must verify segments after termination |

**Do not enable `h2c` by default on internal networks just because they are private.** Cloud VPCs, Kubernetes clusters, and corporate networks can still host compromised workloads or cross-boundary links. If cleartext is used inside an architecturally isolated zone, there must be a threat model, policy, and evidence of compensating controls.

### ALPN and Compatibility Requirements

Some gateways accept HTTPS/HTTP/2 from clients and call backends over HTTP/1.1. That is not wrong for all apps, but it **does not automatically preserve native gRPC streaming/trailers**. Verify whether the product supports **end-to-end gRPC, gRPC-Web translation, or HTTP/2 upstreams** as required.

## 9. mTLS Authenticates Workloads, Not Authorization

**Mutual TLS** verifies client and server certificates on a TLS connection. In a service mesh, identities typically relate to workloads/service accounts or trust domains, depending on PKI/SPIFFE and deployment models.

~~~text
       Workload A
       identity A
            |
           mTLS
            |
        [Service B]
         identity B
            |
   Verify caller identity
            |
   Apply method + resource policy
            |
       Business logic
~~~

### Mandatory Questions

1. **Which CA issued** the certificate, and do its purpose and SAN/identity match?
2. Is Workload A truly an authorized service to invoke this method?
3. If A is a gateway acting on behalf of a user, how is **end-user identity** forwarded and re-verified?
4. Can certificates/client identities be revoked, rotated across workloads, or expired?
5. Is the caller permitted on **all resources/tenants** or only a designated subset?
6. Can sidecars or proxies be bypassed via a direct path to the application?

**mTLS authenticates a connection peer**, not the end user. Never use a gateway's SAN as justification to grant admin rights to every RPC it forwards.

### Layered Authorization Policy

| Layer | Control | Example |
|---|---|---|
| **Network/mesh** | Only service identity A may connect to B | Block workloads outside the trust domain |
| **Method authorization** | A can call `GetItem` but not `DeleteItem` | Service-level ACL |
| **Resource/tenant authorization** | Caller can read items only for its tenant | Database ownership check |
| **Data validation** | Item ID, payload, bytes within limits | Do not trust arbitrary protobuf fields |
| **Auditing** | Log principal, method, resource, and redacted outcome | Evidence-based abuse investigation |

## 10. User Authentication: JWT, OAuth, and API Tokens

In a gRPC system, clients can send **access tokens in request metadata** (e.g., `Authorization`) for the server or gateway to verify. You must **separate token transport from token verification and authorization**.

### Proper Token Checks

- **Signature/issuer/trust:** token genuinely issued by an approved authority.
- **Audience:** token intended for this API/service, not another app.
- **Expiration/not-before:** within validity window, with bounded clock skew.
- **Scopes/roles:** appropriate for the action/method, never inferred merely from token validity.
- **Subject/tenant:** trustworthy source identifier to check against requested resources.
- **Revocation/session policy:** checked per system requirements; self-contained JWTs have limitations when immediate revocation is needed.
- **Token binding/sender constraint if applicable:** bound to client/mTLS or other proof?

**Never accept a token by merely decoding its payload without verifying signature and policy.** Never log raw tokens in access logs, tracing metadata, or exceptions.

### Metadata and Forwarded Identity

~~~text
Browser / Mobile / Service
          |
       API Gateway
    validate token + rate limit
          |
     internal identity context
          |
       gRPC backend
    authorize method/resource
          |
      tenant data store
~~~

If a gateway passes identity via internal headers, the backend must trust those headers only from an **authenticated trusted point**, and the gateway must strip/overwrite client-supplied headers. Stronger designs may use signed audience-scoped tokens or direct backend verification depending on the trust model.

## 11. Authorization by RPC Method and Object

A system may guard its API edge with JWT/mTLS yet still suffer from **Broken Object Level Authorization (BOLA)**: a caller changes `item_id` to access another tenant's data. For gRPC, method names and protobuf schemas **do not automatically enforce** data permissions.

### Example Scenario

~~~text
Caller: tenant A
Method: /inventory.v1.InventoryService/GetItem
Request item_id: item-b-123

Network connection: mTLS OK
Access token: valid for tenant A
Item owner in database: tenant B

Expected application result: PERMISSION_DENIED
~~~

### Designing Authorization

1. Use **verified** identity; never trust a caller-asserted `tenant_id`.
2. Bind policies to **service/method**, then verify the real resource at the business layer.
3. Enforce permissions on **each message** when a stream allows switching objects or actions.
4. Prefer **deny-by-default** for new methods, roles, and tenants.
5. Check **list/search/export** operations that could expose more objects than `GetItem`.
6. Log denials with valid principals, **without revealing whether an object exists** when doing so introduces risk.

### Interceptor Pseudocode

~~~text
onIncomingRpc(call, context):
    principal = authenticateCaller(context.verifiedCredentials)
    if principal is absent:
        reject UNAUTHENTICATED

    if not allowedMethod(principal, call.fullMethodName):
        reject PERMISSION_DENIED

    applyRateAndConcurrencyBudget(principal, call.fullMethodName)
    validateRequestSizeAndSchema(call.request)

    for each requested or streamed resource:
        if not isAuthorized(principal, resource):
            reject PERMISSION_DENIED

    executeWithDeadlineAndAuditContext()
~~~

This is only a **policy model**, not complete implementation code: for streams, interceptors may need per-message wrappers; if quotas, authentication, and authorization are split across components, ensure no bypass path exists.

## 12. Protobuf Data Validation and Message Sizes

**Protocol Buffers** describe serialization structure but do not guarantee data meets business constraints. Having a `string` field does not ensure valid length, characters, semantics, or access rights. Schema evolution may allow **unknown fields/unknown enum values** depending on runtime behavior.

Controls to consider:

| Target | Constraints to Evaluate |
|---|---|
| **String/bytes fields** | Length, format, encoding, sensitive data limits |
| **Repeated fields** | Element count, total size, and processing cost |
| **Nested messages** | Depth, node count, parser recursion/memory |
| **Enums/numerics** | Values within supported set, numeric bounds, unknown states |
| **Optional/presence** | Distinguish default values from explicitly set fields when required by business logic |
| **Resource IDs** | Ownership/authorization; do not trust just for matching string type |
| **Timestamps/durations** | Valid range, timezone/clock, deadlines, storage |
| **Compression** | Max decompressed size, expansion ratio, CPU budget |

### Dual Limits: On the Wire and After Decompression

~~~text
Network receives compressed gRPC message
                 |
        Check framing / byte limit
                 |
        Decompress within budget
                 |
      Check decompressed size/CPU
                 |
        Parse / validate schema
                 |
       Authorize resource/action
                 |
           Business logic
~~~

A message with **few bytes on the wire** can still consume massive memory when decompressed. Do not treat HTTP/2 max frame size as equivalent to **max gRPC message size**, nor assume max message size protects every backend resource (DB queries, CPU, fan-out).

## 13. Deadlines, Cancellation, and Retry Policies

In gRPC, a **deadline** specifies when a call should no longer wait for a result. Clients can cancel streams; servers should honor cancellation signals and **release resources** per library semantics. Long-lived streaming may need heartbeats/idle timeouts and a dedicated lifecycle.

### Deadlines Are Not TCP Timeouts

| Mechanism | Meaning |
|---|---|
| **Connection timeout** | Limits time to open a connection or complete handshake |
| **Per-RPC deadline** | Caps the lifecycle of an application call |
| **Idle timeout** | Caps periods of inactivity on a stream/connection as intended |
| **Stream total duration** | Prevents streams from living indefinitely when business rules disallow it |
| **Queue timeout** | Limits how long a request waits for a worker slot |
| **Backoff/retry budget** | Caps retry counts and total retry-induced load |

### Retry Storms and Failure Amplification

When a backend slows down, if the gateway, client SDK, and intermediate services **all retry independently**, one user request can multiply into many database requests. For write operations, retries can also cause **duplicate transactions** without idempotency semantics.

~~~text
Client request
    |
  Gateway retries (per policy)
    |
  Service A retries (per policy)
    |
  Service B retries
    |
  Database overload

Uncoordinated multi-layer retries -> can increase load while the system is failing.
~~~

Measures:

- Set an **overall deadline** and propagate remaining time budgets across hops.
- Retry only **genuinely transient** errors appropriate to the method.
- Cap **retry counts, use exponential backoff with jitter, and enforce retry budgets**.
- For writes, use **idempotency keys or deduplicating transaction designs** where required.
- When a client cancels or the deadline expires, abort ongoing processing/DB queries where possible instead of burning resources.
- Measure **retry attempts and retry-amplification** alongside request counts.

**Deadlines are not authentication tools**; a caller can send long timeouts if the server imposes no ceiling. Enforce **server-side policies** to protect SLOs and resources.

## 14. Defending Against Connection-Layer HTTP/2 Abuse

Multiplexing lets one connection serve many RPCs, which also lets a single client consume substantial resources while firewall connection counts stay low. Defensive patterns to recognize include:

- Rapidly creating and resetting many streams, forcing proxies to allocate/reclaim resources continuously.
- Sending complex, numerous, or oversized headers.
- Keeping streams open long-term while trickling data to occupy slots and buffers.
- Triggering repeated connection opens, handshake failures, or abnormal `SETTINGS`.
- Exploiting HTTP/2 state differences across edge, reverse proxy, and backend.
- Generating concurrent RPC volume exceeding worker pools, DB connections, or dependencies.

### HTTP/2 Rapid Reset: Lessons from a Published Vulnerability

**CVE-2023-44487 (HTTP/2 Rapid Reset)** is a historical example of pressuring HTTP/2 infrastructure through high-rate stream opening and cancellation. Key takeaways for defenders are not how to craft attack traffic, but:

1. **Simply capping concurrent streams may be insufficient** to limit stream create/cancel rates.
2. **Patch server/proxy/ingress versions** per vendor advisories.
3. Monitor **stream creation, `RST_STREAM` rate, CPU, queues, p95/p99 latency, and 5xx** by source and service.
4. Apply **admission control/rate limits/resource budgets** where visibility exists—not just at L3 firewalls.
5. Test patches/limits against **legitimate application capacity**, without generating unauthorized load on production.

**Do not treat every `RST_STREAM` as malicious.** Clients cancel when users navigate away, deadlines expire, or networks drop. What matters is **anomalous patterns and resource impact** relative to baselines for that client/app type.

### Defense-in-Depth for HTTP/2

| Layer | Measures |
|---|---|
| **L3/L4** | Appropriate anti-DDoS, connection caps, ingress/egress firewalls, traffic monitoring |
| **TLS/edge** | TLS policy, connection timeouts, client identity with mTLS, timely patching |
| **HTTP/2 proxy** | Header limits, stream/rate controls, frame validation, request queue budgets |
| **gRPC framework** | Max message sizes, deadlines, metadata limits, authentication interceptors |
| **Application** | Authorization, per-tenant quotas, DB limits, backpressure, cancellation |
| **Monitoring** | Connection/RPC/stream metrics, baseline-deviation alerts, synthetic tests |

Place limits **where the necessary context exists**. L3 firewalls generally cannot see RPC names inside TLS; gateways after TLS termination can distinguish methods and principals.

## 15. HTTP/2↔HTTP/1.1 Translation and Request Ambiguity Risks

In cloud/hybrid systems, requests may traverse layers with differing protocol support:

~~~text
Client --HTTP/2--> CDN/WAF
                         |
                         +--HTTP/1.1--> Legacy upstream
                         |
                         +--HTTP/2----> gRPC backend
~~~

When translating protocols, proxies must **convert headers, body framing, authority, connection semantics, and trailers** faithfully. If edge and backend disagree on **message length or request boundaries**, **request smuggling/desynchronization** risks arise.

### Areas to Control

- HTTP/2 **does not use `Transfer-Encoding: chunked`** like HTTP/1.1 for body framing. Proxies must reject or normalize invalid header combinations per standards and policy.
- Do not forward hop-by-hop or connection-specific headers in ways that break HTTP/2 semantics.
- Ensure **`:authority`, translated `Host`, `Content-Length`, and payloads** have consistent interpretation; reject ambiguous inputs.
- Align normalization/rejection logic across WAF, API gateway, reverse proxy, and service.
- Test **HTTP/2→HTTP/1.1→HTTP/2** paths, failovers, and legacy apps in scope.
- Patch proxy libraries and run regression tests after swapping products or enabling HTTP/2.

**Never test request smuggling payloads on unauthorized production systems.** Focus on inventorying translation paths, parser/validation configs, and safe test vectors in lab/staging.

### Difference Between HTTP/2 Security and gRPC Semantics

A flaw in an HTTP/2 parser or protocol translation can affect **every application using HTTP/2**, not just gRPC. Conversely, a gRPC `item_id` authorization bug can exist even when the HTTP/2 proxy is completely standard-compliant.

## 16. Gateway, WAF, and gRPC-Web: Differing Visibility Scopes

An **API gateway** is typically where TLS terminates, callers authenticate, rate limits apply, and traffic routes to backends. A **WAF** can inspect requests per rulesets, though actual visibility into **binary gRPC/Protobuf payloads** varies widely by product, version, and configuration.

| Component | Effective When Supported | Limitations to Verify |
|---|---|---|
| **L3/L4 firewall** | Source/destination, ports, flows, network zones | Blind to RPC methods or tokens inside TLS |
| **TLS-aware proxy** | Server/client TLS auth, SNI/ALPN, connection controls | Does not understand business permissions |
| **gRPC-aware API gateway** | Method routing, token verification, quotas, metadata filters | Must accurately support streaming/trailers |
| **gRPC-aware WAF** | Inspects decodable/parsable fields per product capabilities | Does not parse arbitrary protobuf schemas by default |
| **Service mesh** | mTLS workload identity, service policies, telemetry | Does not replace object-level authorization |
| **Backend service** | Business validation, tenant checks, transaction controls | Must enforce resource limits; cannot blindly trust upstreams |

### gRPC-Web Differs from Native gRPC

Traditional browsers generally do not expose all low-level HTTP/2 details required by native gRPC to JavaScript apps. **gRPC-Web** uses an intermediary protocol/encoding through a proxy/gateway so gRPC backends can process it appropriately.

~~~text
Browser
  |
  | gRPC-Web request (CORS, browser auth)
  v
gRPC-Web proxy / API Gateway
  |
  | Native gRPC over HTTP/2
  v
Backend gRPC server
~~~

Items to test:

1. **CORS policy** for required browser origins; avoid broad wildcards with credentials where inappropriate.
2. Token/cookie/CSRF policies when web apps use cookies or sessions.
3. **Trailer/status/error** translation from backend to gRPC-Web clients.
4. Message, metadata, and timeout limits at both gateway and backend.
5. Verify the gateway does not turn untrusted browser requests into **internal superusers**.
6. Do not assume all **client/bidirectional streaming** modes work identically to native gRPC; this depends on libraries and proxies.

### Reflection Service and Discovery Surface

**gRPC Server Reflection** lets tools discover services, methods, and schemas without local `.proto` files. It is handy for development and operations, but can expose API structure if left uncontrolled.

- Do not expose production reflection publicly to arbitrary sources by default.
- If needed for operations, restrict by identity/network and audit usage.
- Do not treat **disabling reflection** as a substitute for authentication/authorization; method names may be known via clients/apps.
- Use **managed proto descriptors** for testing tools instead of relying on public reflection.

## 17. Designing Egress, Service Discovery, and Network Boundaries

Microservices typically call each other via DNS or service discovery rather than static IPs. A single service name may resolve to multiple Pods/VMs, regions, or gateways. IP-only rules can therefore be brittle and insufficient.

~~~text
        [External client]
                |
           [API Gateway]
                |
     [Production security zone]
             /        \
    [Service A]      [Service B]
         |               |
       mTLS            mTLS
         |               |
   [Data access]    [Message broker]
         |
      [Database]
~~~

**Having a network route to a service does not prove a caller is authorized to call it.** Segmentation and authorization must coordinate:

- **Ingress:** allow only valid sources into the API gateway; do not expose backend gRPC directly unless required.
- **East–west:** Service A may connect only to required services, with identity and policy.
- **Egress:** restrict outbound connections to the Internet/cloud and partner APIs.
- **DNS:** control resolvers and service discovery; gRPC clients must connect to the intended authority/service.
- **IPv4/IPv6:** test dual-stack, as IPv4 rules do not automatically cover IPv6 paths.
- **VPN/hybrid:** check routes, trust domains, and TLS hops across on-prem–cloud links.
- **Network policy:** Kubernetes/CNI/SG/NACLs support their respective layers, but do not natively understand arbitrary RPC methods.

### TLS Termination and Sidecar Bypass

If mTLS/rate-limit policies sit on a service mesh sidecar while the Pod/application also listens on a **direct port outside the mesh**, attackers or compromised internal workloads can bypass the intended control point. Architecture must lock down permitted traffic paths, listeners, and host/network policies—not just rely on a mesh dashboard status.

## 18. Cloud Load Balancers, Ingress, and Connection Draining

HTTP/2/gRPC connections are often longer-lived than traditional HTTP requests. During deployments, autoscaling, or node failures, **connection draining and RPC lifecycle** must be managed to prevent abrupt disruptions.

### Design Questions

| Topic | What to Verify |
|---|---|
| **TLS termination** | Are client→LB and LB→backend TLS/mTLS separate? |
| **HTTP/2 upstream** | Does the LB natively support gRPC, trailers, and stream cancellation? |
| **Health** | Are probes TCP/TLS, HTTP, or gRPC health service? Do they reflect real app state? |
| **Drain/shutdown** | How long does a node stop taking new streams and wait for active RPCs before exiting? |
| **Sticky/connection routing** | Do long-lived connections overload a single backend with too many RPCs? |
| **Per-connection limits** | Can too many streams accumulate on one connection even when connection count is low? |
| **Retry/failover** | Are unsafe state-changing requests prevented from duplicate retries? |
| **Regional failover** | Are CA/trust, DNS, service identities, and quotas equivalent in the backup region? |

**`GOAWAY`** lets a server announce it is stopping new streams during graceful shutdown per HTTP/2 rules, but it does not guarantee an in-flight business request succeeded or is safe to retry. Applications/SDKs must track deadlines, outcomes, and idempotency during recovery.

### Load Balancing and Multiplexing

An HTTP/2 connection pinned to one upstream can carry many RPCs, making load distribution by **connection count** differ from distribution by **request count**. If a load balancer looks only at connection counts, one node can accumulate excessive streams. Monitor **in-flight RPCs, per-backend queues, CPU/memory, and latency**, not just active TCP sessions.

## 19. Protecting Secrets and Privacy in Metadata

gRPC metadata can carry **Authorization tokens, trace IDs, session IDs, tenant IDs, device identities, client cert context, or application values**. Metadata keys ending in **`-bin`** indicate binary data per gRPC convention and use corresponding wire encoding; never assume they are harmless just because they are not plain text.

### Collection Principles

1. Log only **method name, service ID, permitted principal ID, status, duration, and bytes** when sufficient for monitoring.
2. Redact or omit **Authorization, Cookie, client certificate private keys, sensitive payloads, and full protobuf bodies**.
3. Bound trace baggage and propagation headers to prevent users from injecting arbitrary data into logs.
4. Never return **internal stack traces, database structures, or secrets** in `grpc-message`.
5. Enforce retention, RBAC, access auditing, and environment-appropriate data policies.
6. If forensic packet capture is needed, capture at authorized points, restrict decryption, and secure per procedure.

### Tracing and Caller Identity

Trace IDs connect requests across gateways and services, but a **trace ID is not a trustworthy identity**; clients can supply trace headers themselves in many models. Systems must generate/normalize context properly and attach user/service identity via dedicated authentication mechanisms.

**Hiding metadata in a dashboard UI does not remove it from raw logs.** Enforce redaction at the ingestion/collection source and test with synthetic tokens, not solely at the presentation layer.

## 20. Observing Encrypted Traffic and IDS/IPS Limitations

On the wire, sensors typically see **TCP/IP flows and TLS metadata**, and cannot directly read gRPC methods or protobuf payloads inside TLS. If service mesh mTLS encrypts east–west traffic, an NIDS placed between nodes may see only encrypted flows.

| Sensor Placement | Observable Data | Limitations |
|---|---|---|
| **Before TLS termination** | IP, port, flow, TLS/certificate metadata depending on version and vantage point | Cannot see RPC method/payload directly |
| **At API gateway** | SNI/ALPN, metadata, method, auth decision if supported by gateway | Does not directly see all downstream resource checks |
| **Sidecar/service mesh** | Workload identity, service traffic, some RPC metadata | Depends on mode, filters, and TLS decryption point |
| **Backend application** | Method, principal, resource, status, business logic | Requires proper instrumentation without logging secrets |
| **Host/EDR** | Processes, connections, resources, socket states | Does not always capture payloads or tenant context |
| **Firewall/NDR** | Flows, byte counts, zones, routes/denies | Does not prove authorization succeeded |

**Seeing no HTTP/2 payload in a packet capture does not prove no gRPC traffic exists.** Traffic may be encrypted, over VPN, taking an alternate cloud path, or bypassing the sensor.

### Difference Between WAF and Authorization

A WAF can filter request patterns per parser/policy capabilities, but should not be relied upon to decide whether a caller may read **Tenant B's item**. That decision requires business state and identity at the backend/authorization service.

## 21. Building Metrics, Logs, and Tracing for gRPC

Design minimal telemetry across three levels: **connection, RPC, and business resource**.

| Category | Useful Metrics / Events |
|---|---|
| **TLS/connection** | Handshake failures, ALPN, active connections, connection age, GOAWAY |
| **HTTP/2** | Open/closed streams, concurrent streams, resets, header errors, flow-control stalls |
| **gRPC** | RPC count by service/method/status, in-flight RPCs, deadline exceeded, cancellations |
| **Resource** | CPU/memory, queue depth, worker pool, DB pool, decompression failures |
| **Authorization** | UNAUTHENTICATED, PERMISSION_DENIED by method/role, tenant access denials |
| **Reliability** | Retry attempts, latency p50/p95/p99, streaming duration, goodput |
| **Network** | Drops/denies, connection failures, MTU/PMTUD, VPN paths, route changes |
| **Deployment** | Error surges post-release, old/new proxy versions, cert rotation, config drift |

### Redacted Composite Log Example

~~~text
time=2026-11-28T11:00:00+07:00
environment=staging
gateway=grpc-edge-01
service=inventory.v1.InventoryService
method=GetItem
principal=service-account-inventory-reader
caller_tenant=tenant-a
grpc_status=PERMISSION_DENIED
http_status=200
duration_ms=14
request_bytes=96
response_bytes=0
trace_id=lab-trace-001
authorization_token=[REDACTED]
source_ip=10.20.10.15
~~~

This is a **synthetic log**. HTTP 200 paired with `grpc_status=PERMISSION_DENIED` can be a valid gRPC outcome. Inspect logs from **client, gateway, and server**, since not every log layer inspects trailers.

### Detection Quality Indicators

- **Coverage:** percentage of services/methods and traffic paths emitting metrics from the right points.
- **Attribution:** percentage of requests tied to verified service/caller identities and tenants.
- **Alert precision:** ratio of reviewed alerts representing real issues on a labeled dataset.
- **MTTD/MTTR:** time to detect and resolve failures.
- **False blocks:** legitimate traffic rejected by gateways/rate limits.
- **Sampling bias:** tracing may sample requests and miss rare failures.
- **Availability:** business-level RPC success rate, not just HTTP status and TCP state.

## 22. Distinguishing gRPC Error Codes During Investigations

| gRPC Status | Common Meaning | Do Not Automatically Conclude |
|---|---|---|
| **OK** | RPC completed per gRPC protocol | Does not prove business transaction succeeded correctly |
| **UNAUTHENTICATED** | Missing or unverified authentication credentials | Does not automatically prove an attack |
| **PERMISSION_DENIED** | Caller identified or request disallowed by policy | Inspect method/resource and response design |
| **INVALID_ARGUMENT** | Request failed validation constraints | Could be a client bug or bad data |
| **RESOURCE_EXHAUSTED** | Resource/quota exceeded | Could be legitimate overload or abuse |
| **DEADLINE_EXCEEDED** | Deadline expired before RPC completed | Could be network, slow DB, or misconfigured timeout |
| **CANCELLED** | RPC cancelled by client or intermediate layer | Not every cancellation is malicious |
| **UNAVAILABLE** | Service temporarily unreachable/unable to handle per protocol semantics | Check route, gateway, failover, app, and health |
| **INTERNAL** | Internal error or broken system invariant | Never return stack traces/secrets to clients |

**Do not mechanically map one `grpc-status` to a single HTTP status.** Native gRPC transport can return HTTP 200 even when the RPC failed; non-gRPC-aware proxies may produce other HTTP statuses. Tracing and incident dashboards must understand both layers.

## 23. gRPC/HTTP/2 Defense and Incident Response Runbook

### Step 1 — Determine What Actually Happened

- Time, source, endpoint, SNI/ALPN, route/VPN, and proxy chain.
- Service/method, `grpc-status`, HTTP status, bytes, and request duration.
- Spikes in **`RST_STREAM`, concurrent streams, CPU, deadlines, unauthorized calls, or 5xx**.
- Recent releases/config changes, gateway/library versions, and certificate states.
- Distinguish **a single buggy client** from widespread multi-tenant/multi-region impact.

### Step 2 — Isolate the Failing Layer

~~~text
RPC failure or latency spike
        |
        +-- DNS/TCP/TLS failing? -> route, firewall, SNI, mTLS
        |
        +-- HTTP/2 handshake/frame errors? -> ALPN, proxy, h2 config
        |
        +-- gRPC status error? -> auth, quota, deadline, service
        |
        +-- Long-open streams? -> cancellation, flow control, buffering
        |
        +-- CPU/queue spike? -> concurrency, backend, retry amplification
        |
        +-- Unusual resource accessed? -> authorization, tenant checks
~~~

A system can suffer multiple faults simultaneously. Do not jump to conclusions from a single "stream closed" message without a connection timeline and server logs.

### Step 3 — Scope Containment Properly

1. If overloaded, tune **rate/concurrency limits** at a layer aware of caller/method, checking for false blocks.
2. If a caller/token is suspected of abuse, use the **approved identity revocation/investigation procedure**.
3. If the gateway has a known HTTP/2 vulnerability, prioritize **vendor-recommended patches/mitigations** with compatibility testing.
4. If traffic bypasses the gateway/mesh, fix **routes, network policies, listeners, or firewall boundaries**.
5. If encountering a retry storm, curb amplification via retry budgets/circuit breakers and backend controls.
6. If data exposure is suspected, preserve evidence per privacy and incident response procedures.

**Never disable TLS/mTLS, open allow-all rules, or drop authorization just to make a test RPC succeed.** Emergency mitigations must maintain minimum controls and have a rollback plan.

### Step 4 — Post-Change Verification

- Legitimate RPCs succeed from authorized callers/tenants over intended network paths.
- Unauthorized callers are denied with method/resource evidence.
- Reset rates, deadlines, resource exhaustion, and latency return to baseline.
- Long-lived streaming does not leak memory; cancellations release resources properly.
- Gateway/sidecar/backend policies and telemetry align.
- The issue does not recur on deploy/failover or client reconnect.

## 24. Case Study 1: Rising HTTP/2 Stream Resets and Slow APIs

**Hypothetical Scenario:** A public inventory service is fronted by a gRPC-aware API gateway into the backend. The SOC observes rising gateway CPU and a sharp increase in opened/reset streams, while TCP connection counts stay relatively flat. `GetItem` p99 latency spikes and some valid clients time out.

### Initial Data

~~~text
Service: inventory.v1.InventoryService
Endpoint: api.example.test:443 (lab)
Transport: TLS + HTTP/2
Observation window: 10 minutes
TCP connection count: relatively stable
Stream creation / reset: increased sharply
Gateway CPU/queue: elevated
RPC failures: DEADLINE_EXCEEDED / UNAVAILABLE increased
Client attribution: incomplete
Verdict: SUSPICIOUS RESOURCE PRESSURE, source unconfirmed
~~~

### Competing Hypotheses

1. A new client library has a bug cancelling RPCs after too short a timeout.
2. A deployment slowed the backend, prompting more client cancellations/retries.
3. A service-to-service loop or bad retry policy is causing request amplification.
4. Abusive activity targeting HTTP/2 stream state/connection resources.
5. An unpatched gateway bug/version or overly loose limits.

### Safe Investigation Path

1. Collect **rates and timelines** of stream creation, resets, connections, CPU, and `grpc-status` from authorized sources.
2. Correlate release changes, client SDK versions, backend latency, and retry attempts.
3. Check vendor advisories, gateway/HTTP/2 library versions, and configured limits.
4. Determine whether client principals/tenants are authenticated and whether targeted containment is warranted.
5. Enable appropriate limits if needed and monitor **false positives on valid clients**.
6. Test with **controlled lab-generated traffic** rather than generating attack-like load on production.

**Accurate interim conclusion before full evidence:** "Elevated resource pressure and anomalous stream resets observed; root cause unconfirmed." Do not label it Rapid Reset solely because reset counts rose.

## 25. Case Study 2: Valid RPC Call Reads the Wrong Tenant

**Hypothetical Scenario:** Two cloud services use mTLS. Service A is allowed to call `InventoryService/GetItem`. A backend bug validates the mTLS peer and method permission, but **fails to check `item_id` against the permitted tenant**.

~~~text
Peer mTLS identity: service-a (verified)
Method: GetItem (allowed)
Caller tenant: tenant-a (verified by gateway)
Requested item: item-tenant-b-045
Actual item owner: tenant-b

Bug: method authorization PASS,
     resource/tenant authorization missing.
~~~

### Why Couldn't the Network Layer Block It?

Firewalls and meshes can verify that Service A is allowed to connect to B. However, **`item_id`** is business data inside protobuf, and object access requires knowing who owns the object. This is an **application authorization flaw**, not a TLS or subnet route issue.

### Remediation

1. Enforce **`principal → tenant → object ownership`** checks on reads/writes.
2. Never trust a request `tenant_id` without verifying and binding it to identity.
3. For list/export/streaming, filter all results to the caller's scope.
4. Add negative tests: tenant A cannot read/write tenant B's items.
5. Restrict fields and error messages to avoid leaking object existence out of scope.
6. Retain network/mesh authorization as defense-in-depth; never remove it just because the backend has logic.

**Conclusion:** mTLS and JWT authenticate callers; complete gRPC protection still requires **per-resource and per-action authorization**.

## 26. Low-Impact Lab Testing Practice

This practice is strictly for **services/staging authorized by your study group or organization**—never scan public networks, load-test, fuzz, or send destructive requests.

### Objectives

1. Verify the endpoint supports TLS/ALPN as expected.
2. Call a **read-only** RPC with an appropriately authenticated client.
3. Read gRPC status and latency, without equating HTTP 200 with success.
4. Verify an **unauthorized case in the lab**.
5. Observe logging/redaction and trace correlation.

### 26.1. Observing ALPN with OpenSSL

~~~bash
openssl version
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -alpn h2 \
  -brief
~~~

**Replace the hostname with an authorized lab/staging name.** `openssl s_client` shows TLS and ALPN negotiation if supported by the build, **not a meaningful gRPC RPC**. A passing TLS handshake does not prove the backend permits any method.

### 26.2. Checking HTTP/2 with `curl` Where Appropriate

~~~bash
curl -V
curl -vI --http2 https://api.example.test/health
~~~

**Important note:** This command is only suitable if the authorized endpoint supports **HTTP HEAD** at `/health`; many gRPC servers **do not support HEAD/REST** and return 404/405 even when gRPC works fine. `--http2` requires a `curl` build with HTTP/2 support and may not exercise native gRPC semantics. Never conclude a gRPC app failed based solely on a HEAD result.

### 26.3. Using `grpcurl` with Provided Proto Files

For gRPC servers with reflection disabled, learners can use **`.proto`/descriptor files supplied by the service owner**. Illustrative syntax:

~~~bash
grpcurl \
  -cacert lab-ca.pem \
  -import-path ./proto \
  -proto inventory.proto \
  -d '{"item_id":"item-a-001"}' \
  api.example.test:443 \
  inventory.v1.InventoryService/GetItem
~~~

Conditions:

- **`lab-ca.pem`** is the public CA certificate issued by the organization, containing no private key.
- `GetItem` must exist in the real proto and be **authorized for testing**.
- If the method requires tokens/client certs, obtain credentials through approved secure mechanisms; **never paste secrets into docs, shell history, or logs**.
- Never use flags that skip TLS verification to claim a connection is secure.
- Tool versions vary in flags/syntax; consult help for your installed version.
- Never open reflection to the entire Internet just to run a lab exercise.

### 26.4. Result Recording Template

~~~text
Test ID:             GRPC-SEC-LAB-01
Environment:         staging / lab approved
Source/owner:        [test client identity]
Hostname/port:       [FQDN:port]
IP and network path: [IPv4/IPv6, VPN, gateway]
TLS/ALPN:            [verified / failed / not observed]
Method:              [package.Service/Method]
RPC type:            [unary / client/server/bidi stream]
Authentication:      [type, no secrets recorded]
Authorization:       [role, tenant/resource scope]
HTTP status:         [if logged]
gRPC status:         [code]
Duration / bytes:    [metrics]
Trace ID:            [test trace]
Expected result:     [allow / deny]
Observed result:     [outcome]
Verdict:             [PASS / FAIL / INCONCLUSIVE]
Evidence / reviewer: [approved logs and owner]
~~~

## 27. HTTP/2 and gRPC Protection Test Matrix

| Test ID | Scenario | Expected Result |
|---|---|---|
| **GSEC-01** | Valid client calls in-scope unary RPC | TLS, authentication, resource authorization, and response succeed |
| **GSEC-02** | Unauthenticated client calls protected method in lab | UNAUTHENTICATED or policy-appropriate denial |
| **GSEC-03** | Authenticated caller lacks method permission | PERMISSION_DENIED; no data leaked |
| **GSEC-04** | Tenant A caller reads tenant B object | Denied at resource authorization |
| **GSEC-05** | Trusted mTLS client with under-privileged access token | No privilege escalation |
| **GSEC-06** | Request metadata exceeds lab policy | Rejected per limit; server stays stable |
| **GSEC-07** | gRPC request exceeds lab max message size | Bounded; no OOM |
| **GSEC-08** | Compressed payload exceeds decompressed budget in lab | Safely rejected; no CPU/memory exhaustion |
| **GSEC-09** | Exceeds permitted concurrent RPCs in staging | Rate/concurrency limit applied accurately; false blocks measured |
| **GSEC-10** | Stream idle/deadline expires | Resources cleaned up; metrics/cancellation accurate |
| **GSEC-11** | Client cancels a valid stream | No goroutine/thread/DB leaks |
| **GSEC-12** | Valid multi-message upload stream | Total bytes/quotas and per-message validation enforced |
| **GSEC-13** | Retried write operation with idempotency | No duplicate records/transactions |
| **GSEC-14** | Gateway HTTP/2→HTTP/1.1 translation | Headers/bodies/trailers handled cleanly; invalid inputs rejected |
| **GSEC-15** | Native gRPC via gateway/LB | Streaming/trailers/status preserved |
| **GSEC-16** | Browser gRPC-Web via gateway | CORS, tokens, translation, and limits enforced |
| **GSEC-17** | Reflection from unauthorized source | Schema not exposed if disallowed by policy |
| **GSEC-18** | Direct backend call bypassing mesh in lab | Network/host policy blocks bypass path |
| **GSEC-19** | IPv4 and IPv6 dual-stack | Identical authentication and firewall policies |
| **GSEC-20** | TLS/mTLS certificate rotation | No trust loss; method behavior unchanged |
| **GSEC-21** | Graceful drain/failover | New RPCs routed properly; in-flight RPCs handled cleanly |
| **GSEC-22** | HTTP/2 parser/proxy patch | No regressions; SLOs and limits preserved |
| **GSEC-23** | RPC logs with synthetic token | Token redacted in raw logs/traces |
| **GSEC-24** | Denials from WAF/gateway, backend, and app | Outcomes/telemetry distinguish the rejecting layer |
| **GSEC-25** | HTTP 200 with error `grpc-status` in lab | Monitoring accurately reports RPC failure |
| **GSEC-26** | VPN/DNS loss in authorized drill | Classified as network failure, not auth failure |
| **GSEC-27** | Normal and peak load in staging | Latency/error budgets hold within defined capacity |
| **GSEC-28** | Runtime/framework misconfigured without limits | Policy gap flagged and fixed before production |

**Tests involving load, stream abuse, or malformed protocols must be simulated in lab/staging with approved resources, rates, and stop thresholds.** The table above is an expectation matrix, not instructions for real attacks.

## 28. Evaluating Control Quality and False Positives

An effective blocking policy must reduce security bugs while protecting **legitimate service traffic**:

| Indicator | Meaning | Interpretation Trap |
|---|---|---|
| **Authorized RPC success rate** | Valid requests complete per business logic | HTTP 200 does not always mean `grpc-status OK` |
| **Unauthorized access prevention** | Out-of-scope requests are denied | Missing object-level tests creates false confidence |
| **Rate-limit false blocks** | Valid callers mistakenly denied | NAT/shared identities or valid bursts can be blocked |
| **Stream resource efficiency** | CPU/memory/queue per in-flight stream | Low connection count does not mean low resource usage |
| **Deadline/cancel cleanup** | Resources freed after cancellation | App may still keep background work running |
| **Patch coverage** | Proxies/frameworks/SDKs on supported versions | Edge patched while backends or sidecars remain outdated |
| **Observability coverage** | Share of RPCs with reliable logs/traces | Sampling and encrypted paths create blind spots |
| **p95/p99 latency** | Experience under load | Could stem from database or downstream, not HTTP/2 |

### Reducing False Positives on Resource Limits

- Do not use identical thresholds for **`GetItem`**, **`WatchItems`**, and **`UploadChanges`**.
- Define quotas by **principal, tenant, method, and cost**, with suitable burst windows.
- For clients behind NAT/proxies, source-IP-only limits can block many legitimate users.
- Do not assume all **`CANCELLED`/`RST_STREAM`** events are attacks.
- When tuning timeouts/stream limits, use canaries and watch for retry amplification.
- Mark **INCONCLUSIVE** if logs/trailers are missing or TLS termination points are unknown.

## 29. Common Misconceptions

| Misconception | Why It Is Wrong | Proper Understanding |
|---|---|---|
| "gRPC uses HTTP/2 so it's inherently safer than REST" | Protocol does not replace auth, authorization, or resource limits | Defend in depth |
| "HTTP/2 = always TLS" | `h2c` exists; TLS depends on architecture | Verify each transport hop |
| "HPACK encrypts headers" | HPACK is compression, not security | TLS and sensitive data still need protection |
| "One TCP connection carries one request" | HTTP/2 multiplexes streams | Measure streams/RPCs, not just connections |
| "Flow control stops all DoS" | Does not cap all CPU/header/DB or stream lifecycle costs | Resource budgets at multiple layers |
| "Every RST_STREAM is malicious" | Client cancellations and deadlines are normal | Investigate rates, context, and impact |
| "A valid mTLS peer has full API rights" | Peer identity differs from method/resource authorization | Deny-by-default and tenant checks |
| "Valid JWT signature means all claims are trusted for this API" | Need issuer, audience, lifetime, scopes, and policy | Validate tokens completely |
| "Client-sent tenant ID in protobuf is identity" | Clients can alter fields freely | Bind resources to verified principals |
| "HTTP 200 means gRPC OK" | RPC status usually sits in trailers | Read `grpc-status` and business outcome |
| "One max frame size blocks all oversized payloads" | Messages span multiple frames and use compression | Max message and decompressed budgets |
| "Gateway already authenticated, so backend skips checks" | Proxy/header bypasses or mapping bugs can happen | Enforce trust boundaries and backend authZ |
| "WAFs read binary protobuf by default" | Depends on parser/gateway/schema | Verify product capabilities |
| "grpcurl requires public reflection enabled" | Provided proto descriptors can be used | Restrict reflection |
| "All gRPC-Web streaming matches native gRPC" | Browsers/transports/proxies have limits | Test each supported RPC mode |
| "Client cancelling an RPC guarantees server stops work" | Cancellation must be handled by app/downstreams | Propagate cancellation; measure cleanup |
| "Retries always improve availability" | Retry storms and duplicate writes | Retry budgets + idempotency |
| "Gateway GOAWAY means all RPCs succeeded" | Draining does not confirm business outcomes | Check deadlines, outcomes, and app logs |
| "IDS sees no requests means no traffic" | TLS/mTLS/VPN/sensor placement creates blind spots | Use gateway/backend telemetry |
| "IPv4 rules protect IPv6 too" | Dual-stack has separate paths and rules | Test both address families |

## 30. Self-Check Questions

1. How does HTTP/2 differ from HTTP/1.1 in multiplexing, and why can monitoring connection counts alone miss issues?
2. How does gRPC use HTTP/2? What is the relationship between HTTP status and `grpc-status`?
3. Does HPACK provide encryption? Where can header metadata leak after TLS termination?
4. How do `HEADERS`, `DATA`, `SETTINGS`, `RST_STREAM`, and `GOAWAY` frames differ in role?
5. Why doesn't HTTP/2 flow control automatically protect a server from excessive CPU or database connection consumption?
6. What are the key defensive takeaways from CVE-2023-44487 without reproducing attack traffic?
7. What security boundaries must be checked when a gateway translates HTTP/2 to HTTP/1.1?
8. How do gRPC unary, server streaming, client streaming, and bidi streaming require different limits?
9. When a client cancels a stream, how should the server handle downstream work and memory?
10. How does TLS + ALPN `h2` differ from `h2c` in connection security?
11. What does mTLS authenticate? Why doesn't it solve BOLA on `item_id` by itself?
12. When validating JWTs for gRPC, which claims/attributes must be checked beyond the signature?
13. Why must client-sent metadata never be trusted as internal identity context unless verified by the gateway?
14. Does Protobuf automatically enforce business bounds on `string`/`bytes` and `repeated` fields?
15. Why must max compressed message size be paired with a max decompressed budget?
16. How do deadlines, idle timeouts, and retry budgets solve different problems?
17. What are the CORS, translation, method/status, and streaming considerations for gRPC-Web?
18. Why is server reflection useful, and why shouldn't it be open by default to unmanaged sources?
19. When `RESOURCE_EXHAUSTED` errors spike for an RPC, how do you distinguish legitimate overload from abuse?
20. For what reasons might an NIDS outside a service mesh miss gRPC methods?
21. In what case must HTTP 200 still be counted in the RPC failure rate?
22. Why must policy consistency be tested across IPv4/IPv6, VPN, edge, and backend?
23. If a load balancer reports healthy yet streaming RPCs keep failing over, what should you inspect?
24. Design a test proving Tenant A cannot read Tenant B's data even with a valid gRPC peer and Tenant A JWT.
25. Which data must be redacted from logs/tracing when inspecting tokens and client identities?
26. Propose a dashboard with at least 5 metrics to protect gRPC from resource exhaustion without falsely blocking legitimate services.

## 31. Key Takeaways

**gRPC is an RPC model, while HTTP/2 is an HTTP transport layer featuring streams, frames, multiplexing, header compression, and flow control.** Those efficiency features also require resource controls per **connection, stream, RPC, principal, tenant, and business operation**. TLS/ALPN, mTLS, JWTs, and service identities must be verified **at the proper trust boundaries**, yet **method-level and object-level authorization** remain mandatory to prevent unauthorized access.

To protect gRPC/HTTP/2 systems, combine **patched HTTP/2 stacks and proxies, header/metadata/message/concurrency caps, backpressure, deadlines, cancellation, retry budgets, protobuf validation, streaming controls, and ingress/egress segmentation**. When HTTP/2→HTTP/1.1 or gRPC-Web translation is involved, verify that request parsing, statuses, trailers, and caller identities are not altered improperly. WAF/IDS/IPS are effective only to the extent they can **actually observe/decrypt**; the application layer must enforce authorization and data validation itself.

Safe operations require **dashboards tracking `grpc-status`, resets/stream rates, latency, resource budgets, authN/authZ, DNS/VPN/TLS, and rollout state**, alongside **runbooks, authorized tests, ALLOW/DENY matrices, and rollbacks**. Never equate **HTTP 200, a successful TLS handshake, an authenticated mTLS connection, or a network ping** with end-to-end RPC security. Good conclusions state clearly **where measurements were taken, what was observed, which policies were verified, and what remains unverified**.
