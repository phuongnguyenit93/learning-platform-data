# Assessing gRPC Tooling Support and When Specialized Tools Are Needed

## Lesson Objectives

A REST API using JSON can be inspected fairly directly through an HTTP proxy: paths, queries, headers, and bodies are immediately readable. **gRPC**, by contrast, commonly transmits **Protocol Buffers (Protobuf)** over **HTTP/2**, uses **RPC methods** instead of familiar REST operations, and relies on **metadata**, **trailers**, **deadlines**, and multiple **streaming** modes. Dropping a gRPC service into a DAST setup built only for HTML/JSON without verifying actual protocol support can cause scanners to see requests yet **fail to understand payloads**, misread success statuses, skip streaming flows, or report unfounded safety conclusions.

This lesson belongs to the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module. The module's overarching goal is distinguishing **SAST** (source analysis with **Semgrep**, **CodeQL**) from **DAST** (testing running apps with **ZAP** and appropriate tools), verifying findings, handling false alerts, and integrating tests into **CI/CD**. Here, the focus is **evaluating actual gRPC support in existing tools** and deciding **when specialized protocol tools, test harnesses, or integration tests are required**.

After this lesson, you can:

1. Explain the structure of **gRPC/HTTP/2/Protobuf**, the four RPC types, metadata, trailers, and gRPC status codes.
2. Identify **services, methods, protobuf schemas, endpoints, authentication flows, and data boundaries** to test without probing out of scope.
3. Evaluate **ZAP and the gRPC Support add-on** realistically: what it observes/decodes, what needs dedicated capability checks, and what remains uncovered.
4. Select **`grpcurl`, `grpcui`, client stubs, integration tests, proxies, or specialized DAST frameworks** for each goal.
5. Build a security matrix for **authentication, authorization/BOLA, validation, metadata, TLS/mTLS, streaming, quotas, and timeouts**.
6. Read outcomes properly at the **gRPC status** level, correlating with HTTP status and application logs to avoid inaccurate TP/FP/FN calls.
7. Design CI/CD quality gates tracking **method, RPC-type, and test-condition coverage** instead of alert counts alone.

> **Safety rules:** Only test assets, methods, accounts, and data authorized by the system owner. Never use reflection to probe out-of-scope services; never send unbounded streams, induce resource exhaustion, disable TLS/mTLS, or use other users' tokens. Illustrative commands target only **localhost/staging with fixtures** and must not be executed automatically during lesson authoring.

## 1. How Does gRPC Differ from REST/JSON?

**gRPC (gRPC Remote Procedure Calls)** defines client–server calls as **service + method + request message + response message**. Many systems run native gRPC over HTTP/2 with Protobuf-serialized binary messages rather than plain JSON.

| Aspect | Typical REST/HTTP JSON | Typical native gRPC | DAST implication |
| --- | --- | --- | --- |
| API unit | URL + HTTP method | Service/method, e.g. `billing.v1.InvoiceService/GetInvoice` | Inventory must track **RPC methods**, not just URLs |
| Payload | JSON, form, text | Framed binary Protobuf | Requires schema/descriptor awareness and message framing |
| Transport | HTTP/1.1 or HTTP/2 | Commonly **HTTP/2** | Proxies/clients must support HTTP/2 and gRPC semantics |
| Result | HTTP status often reflects business errors | **gRPC status**, metadata, and trailers | HTTP 200 **does not suffice** to conclude RPC success |
| Flow | Single HTTP request/response, or separate mechanisms | Unary, server stream, client stream, bidirectional stream | Must test by **RPC type** and stream lifetime |
| Schema | OpenAPI/JSON Schema per design | `.proto`, descriptor sets, optional reflection | Schema-blind scanners easily miss fields |
| Authentication | Cookies, bearer headers, mTLS, gateways... | `authorization` metadata, mTLS, interceptors, gateways... | Verify real authentication paths |
| Error inspection | HTTP body + status | gRPC code/message/trailers and server events | Avoid FPs caused by transport errors |

**gRPC is not secure by default compared to REST.** Protobuf enforces wire types and schemas, yet does not provide **object authorization**, secret protection, rate limiting, or business validation. An unreadable binary payload is not a security defense.

### 1.1. Illustrative Protobuf Service

~~~protobuf
syntax = "proto3";

package training.invoice.v1;

option java_multiple_files = true;
option java_package = "example.training.invoice.v1";

service InvoiceService {
  rpc GetInvoice(GetInvoiceRequest) returns (InvoiceReply);
  rpc WatchInvoice(WatchInvoiceRequest) returns (stream InvoiceEvent);
  rpc UploadEvidence(stream EvidenceChunk) returns (UploadReceipt);
  rpc ExchangeEvents(stream ClientEvent) returns (stream ServerEvent);
}

message GetInvoiceRequest {
  string invoice_id = 1;
}

message InvoiceReply {
  string invoice_id = 1;
  string display_status = 2;
}

message WatchInvoiceRequest {
  string invoice_id = 1;
}

message InvoiceEvent {
  string invoice_id = 1;
  string event_type = 2;
}

message EvidenceChunk {
  string test_upload_id = 1;
  bytes content = 2;
}

message UploadReceipt {
  string test_upload_id = 1;
  int64 received_bytes = 2;
}

message ClientEvent {
  string test_channel_id = 1;
  string action = 2;
}

message ServerEvent {
  string test_channel_id = 1;
  string result = 2;
}
~~~

This is a **hypothetical training schema**. Service names, packages, permissions, sizes, and events do not describe any real application. In operational systems, schemas must come from **authorized repositories, artifacts, or API owners**, never by probing arbitrary servers for gRPC endpoints.

### 1.2. Four RPC Types That Must Be Tested Separately

| Type | `.proto` signature | Execution flow | Testing risks/pitfalls |
| --- | --- | --- | --- |
| **Unary** | `rpc Get(X) returns (Y)` | Single request → single response | BOLA, field validation, authentication, and status |
| **Server streaming** | `returns (stream Y)` | Single request → multiple responses | Subscribe permissions, event data leaks, post-revocation streams |
| **Client streaming** | `rpc Upload(stream X) returns (Y)` | Multiple request messages → single response | Per-message validation, byte/message caps, mid-chunk state |
| **Bidirectional** | `rpc Exchange(stream X) returns (stream Y)` | Simultaneous two-way messaging in one RPC | Per-message authz, resource caps, lifecycle, and concurrency |

**A tool calling unary RPCs successfully does not prove streaming support.** Verify the ability to send/receive **multiple messages in a single RPC**, inspect final stream statuses, and verify cancellation/deadlines.

~~~mermaid
flowchart TD
    A["gRPC service/method map"] --> B{"Method type?"}
    B -->|Unary| C["One request → one response"]
    B -->|Server stream| D["One request → response stream"]
    B -->|Client stream| E["Request stream → one response"]
    B -->|Bidi stream| F["Bidirectional multi-message"]
    C --> G["Authorization, validation, error status"]
    D --> H["Subscription rights + message visibility"]
    E --> I["Chunk validation + bounded resources"]
    F --> J["Per-message rights + backpressure + teardown"]
    G --> K["Evidence by method and RPC type"]
    H --> K
    I --> K
    J --> K
~~~

## 2. Understanding HTTP/2, Protobuf, Metadata, and Trailers

### 2.1. RPCs Over HTTP/2

Native RPC traffic typically looks conceptually like:

~~~text
POST /training.invoice.v1.InvoiceService/GetInvoice
content-type: application/grpc
te: trailers
authorization: Bearer <REDACTED_TEST_TOKEN>

<gRPC-framed-Protobuf-message>
~~~

This is a **conceptual illustration** of metadata/headers and body, **not an HTTP/1.1 request you can copy directly into plain curl**. On the wire, gRPC uses HTTP/2 frames, length-prefixed framing, and library-managed headers/pseudo-headers.

In standard gRPC message framing, each message prepends a **compression flag** and **message length** ahead of the binary payload. You cannot simply send raw JSON as an `application/grpc` body and expect the server to parse it.

### 2.2. What Does Metadata Carry?

gRPC metadata rides in HTTP/2 headers/trailers per protocol rules. It may carry:

- `authorization` or other credential info per design.
- Correlation IDs, trace contexts, tenant selectors, and custom context.
- Quota, routing, or service-specific requirements.
- Client-propagated deadlines/timeouts per protocol.

**Client-supplied metadata is not trustworthy by default.** Fields like `tenant-id`, `user-id`, or `role` must be bound to an authenticated principal or verified by a trusted gateway; never trust them merely because they ride in metadata rather than JSON.

gRPC metadata follows naming conventions: keys ending in `-bin` hold binary values and keys prefixed with `grpc-` are reserved by the protocol. Never confuse metadata with Protobuf bodies. Access APIs vary across language SDKs.

### 2.3. Trailers and gRPC Status Codes

RPC outcomes are conveyed via **gRPC status**, normally inside HTTP/2 response trailers. An RPC can return **HTTP 200** yet terminate with `grpc-status: 7` (`PERMISSION_DENIED`) or `grpc-status: 16` (`UNAUTHENTICATED`).

~~~text
HTTP/2 :status = 200
content-type: application/grpc
<response headers / optional message body>
trailers:
  grpc-status: 7
  grpc-message: permission denied
~~~

Accordingly, record in reports:

~~~text
transport_http_status = 200
grpc_status_code = 7
grpc_status_name = PERMISSION_DENIED
rpc_success = false
~~~

These are **synthetic placeholder values**, not real scan results. In certain connection, proxy, or HTTP gateway failures, **no valid gRPC status exists**; log a **transport/proxy failure** rather than assuming `grpc-status=OK`.

### 2.4. Attributing Causes Accurately from gRPC Statuses

| gRPC code | Numeric value | Common meaning | Never conclude immediately |
| --- | ---: | --- | --- |
| `OK` | 0 | RPC completed with no gRPC error | Function was thoroughly security-tested |
| `CANCELLED` | 1 | RPC canceled, usually by caller | All side effects were rolled back |
| `UNKNOWN` | 2 | Unclassified error | Definite application vulnerability |
| `INVALID_ARGUMENT` | 3 | Invalid input independent of system state | Request reached sensitive business logic |
| `DEADLINE_EXCEEDED` | 4 | Timeout expired | Server stopped before performing side effects |
| `NOT_FOUND` | 5 | Resource absent per contract | BOLA is impossible on alternate paths |
| `PERMISSION_DENIED` | 7 | Caller lacks permission to perform action | Object permissions checked rather than gateway block |
| `RESOURCE_EXHAUSTED` | 8 | Quota or resource cap hit | DoS vulnerability confirmed or endpoint safe |
| `FAILED_PRECONDITION` | 9 | System state fails precondition | Authorization succeeded or failed |
| `ABORTED` | 10 | Canceled due to concurrency/transaction conflict | Confirmed security violation |
| `UNIMPLEMENTED` | 12 | Method unsupported/absent | API absent on all builds |
| `INTERNAL` | 13 | Severe internal error | Stack trace/secret definitely leaked |
| `UNAVAILABLE` | 14 | Service temporarily unavailable | Application evaluated by DAST |
| `UNAUTHENTICATED` | 16 | Missing valid credentials | Object authorization was tested |

**`PERMISSION_DENIED` and `UNAUTHENTICATED` are not interchangeable**: missing/invalid credentials differ from being authenticated yet unauthorized. Still, security policies may mask existence; evaluate against **the exact app contract**, zero payload leaks, and server-side state.

### 2.5. Deadlines and Cancellation Do Not Guarantee Rollback

A client can receive `DEADLINE_EXCEEDED` even after the server already **committed a write operation** before replying. Similarly, canceling a stream does not undo committed side effects.

For any RPC with side effects:

- Define business idempotency/retry semantics.
- Cap retries per contract; never loop write requests indefinitely.
- Use safe fixtures and compare state before and after errors.
- Record **client** statuses alongside **server** traces where authorized.

Never infer “request had no effect” from a timeout/cancellation.

## 3. Deployment Topologies and Test Surfaces

~~~mermaid
flowchart LR
    A["Native gRPC client"] -->|TLS/HTTP2, Protobuf| B["Gateway / Mesh / Load balancer"]
    C["Browser gRPC-Web"] -->|gRPC-Web| D["gRPC-Web translating proxy"]
    D -->|Native gRPC| B
    B --> E["gRPC server interceptors"]
    E --> F["Service method"]
    F --> G["DB / files / queues"]
    B -. "mTLS, routing, quota, auth" .-> H["Cross-cutting policies"]
    E -. "metadata, identity, audit" .-> H
~~~

Applications may expose gRPC directly or behind **API gateways, service meshes, or transcoding proxies**. Gateway auth errors can differ from backend errors; scanning gRPC-Web via a browser will miss native microservice-to-microservice paths.

### 3.1. Distinct Paths Requiring Inventory

| Path type | Test target | Common boundaries |
| --- | --- | --- |
| Native client → gRPC service | Service/method, TLS, metadata, Protobuf, streams | API auth, method/object policy |
| Browser → gRPC-Web → native backend | gRPC-Web payloads, proxy translation, CORS/cookies, server | Verify both edge and backend auth |
| HTTP JSON → gateway transcoding → gRPC | HTTP routes/methods, mappings, generated RPCs | Blocking at REST gateway differs from gRPC server |
| Service-to-service gRPC via mesh | Workload mTLS identity, SPIFFE/service identity if used | Never trust workload identity solely for internal connections |
| Client/bidi stream → worker | Per-message, state, stream lifecycle | AuthZ, quotas, and cancellation |

**One service method** may be exposed across multiple paths. Confirm **which paths are in scope**, which layer enforces auth, and whether callers can hit the backend directly bypassing trusted intermediaries. Verify this via **authorized config/code reviews** without probing unauthorized infrastructure.

### 3.2. HTTP/2 and TLS/mTLS

Technical checks to verify:

1. Does the endpoint use TLS with **ALPN `h2`**, or plaintext `h2c` in an isolated test setup?
2. Is **mTLS** required with valid client certificates, or application tokens only?
3. Do proxies preserve HTTP/2, metadata, and trailers when forwarding?
4. Where does TLS terminate? Does the backend trust proxy-injected identity headers?
5. Do connection, client-cert, or trust failures leave scanners logging transport errors instead of business responses?

Example flags like `-plaintext` suit **only authorized localhost/dev endpoints**. Never downgrade TLS or disable certificate verification just to make DAST run on real environments.

### 3.3. Reflection, `.proto`, and Descriptor Sets

**Server reflection** lets authorized tools discover services/methods advertised by the server. Reflection **is not enabled on all gRPC servers**; owners may intentionally disable or restrict it.

When reflection is off, tools like `grpcurl` can use:

- Exact-version `.proto` files and their dependencies.
- **Protoset/`FileDescriptorSet`** artifacts emitted by build pipelines for the target environment.
- Generated client stubs from Protobuf definitions.

A `server does not support reflection` error **does not prove** the service is absent or vulnerable; it merely signals **schema discovery is unavailable**. Never probe out-of-scope reflection endpoints; request approved schema artifacts from the owner.

### 3.4. Protobuf Versioning Also Impacts Security

Schema review items:

- Proto3 scalar fields with **implicit presence** cannot distinguish omitted fields from defaults; `optional` or `oneof` may be needed when presence drives logic.
- `repeated`, `map`, `bytes`, and nested messages can carry unbounded object references, sizes, or payloads.
- Enums can receive unknown or default values; the server must validate them.
- `FieldMask` in update RPCs must govern **which properties the user may modify**, beyond method-level access.
- Schema evolution can cause client/server field skew, creating validation gaps and data overexposure.
- Unknown fields may be parsed/forwarded differently across runtimes; “parser accepted it” is not proof of business validation.

A scanner fuzzing only JSON through a gateway misses native Protobuf branches; conversely, native tests do not replace checking gRPC-Web clients/edges.

## 4. Evaluating ZAP: gRPC Support Exists, Yet Verify Limits

### 4.1. Update the Outdated Claim That “ZAP Doesn't Support gRPC”

**ZAP has an official add-on named “gRPC Support”.** ZAP documentation describes capabilities to **observe, decode/encode Protobuf messages, and manipulate gRPC requests**, while noting the add-on is in an **early stage with limited functional scope**. Per the ZAP Marketplace referenced at lesson authoring time (December 2026), the `grpc` add-on was listed as **alpha**, version `0.2.0`. This is **point-in-time information**, not a substitute for checking the exact version installed in your organization.

Official documentation:

- [ZAP — gRPC Support add-on](https://www.zaproxy.org/docs/desktop/addons/grpc-support/)
- [ZAP — Add-on Marketplace](https://www.zaproxy.org/addons/)
- [ZAP — Release/Beta/Alpha statuses](https://www.zaproxy.org/docs/desktop/start/features/addons/)

This means you **must not claim ZAP knows nothing about gRPC**, yet equally **must not assume the add-on automatically understands full schemas, streaming, access control, or provides REST/JSON-equivalent coverage**.

### 4.2. What Can the Add-On Help With?

Per ZAP's public documentation:

- Viewing/decoding certain gRPC Protobuf payloads in **Message View**.
- Displaying field numbers, wire types, and values in the decoded view.
- In supported request editors, **editing decoded content** and re-encoding according to add-on rules.
- Features noted in add-on history involving **gRPC Variant** and **gRPC WebSocket**.
- Integrating with existing ZAP workflows once specific capabilities are verified.

Notably, a representation like:

~~~text
1:2::"INV-A101"
2:0::7
3:2N::{
  1:2::"fixture-note"
}
~~~

is merely an **illustrative field-number/wire-type display**. Without the matching Protobuf descriptor, decoding wire format to field numbers **does not reveal business meaning, field names, or validation policy**. Field `1` could be an invoice ID in schema A and a user ID in schema B.

### 4.3. Capabilities You Must Test Yourself Before Relying on Scans

| Capability | Verification question on fixtures | Why verify? |
| --- | --- | --- |
| **HTTP/2 transport** | Does it receive and forward RPCs cleanly across TLS/`h2` and proxies? | Broken transport invalidates conclusions |
| **Decode/encode Protobuf** | Are payloads/fields preserved after viewing/editing benign requests? | Must not corrupt framing unintentionally |
| **Schema understanding** | Does it know types/nested/`oneof`, or only bare field numbers? | Wire decoding != model comprehension |
| **gRPC status/trailers** | Does it parse non-OK statuses despite HTTP 200? | Prevents false success reports |
| **Authorization metadata** | Does it forward test auth metadata and redact it from reports? | Prevents auth/setup failures and secret leaks |
| **TLS/mTLS** | Compatible with owner-approved CAs/client certs? | Never disable TLS verification to scan |
| **Unary RPC** | Do positive and negative baselines pass per contract? | Minimum threshold for a valid test case |
| **Server streaming** | Can it observe/count all messages and the final stream status? | Avoids checking only the first response |
| **Client/bidi streaming** | Can it send/observe ordered multi-message exchanges? | A unary probe does not cover streaming |
| **Deadline/cancellation** | Does it distinguish timeout, cancel, and server status? | Prevents misreading side effects |
| **Automation/reporting** | Logs method + verdict + coverage without leaking tokens? | Needed for repeatable CI runs |

Produce a **PASS / PARTIAL / UNSUPPORTED / NOT_EVALUATED scorecard** per capability. Seeing “ZAP add-on installed” **is not evidence** that any capability in this table works on your target.

### 4.4. Capability Evaluation Pseudocode Before “Scanning Everything”

~~~text
scope = approved_grpc_test_services()
build = verify_deployment_and_schema_version(scope)

for method in scope:
    fixture = approved_safe_fixture_for(method)
    baseline = call_with_known_good_grpc_client(method, fixture)

    if not baseline.valid:
        record(method, "TEST_SETUP_FAILED")
        continue

    observed = inspect_with_zap_and_installed_grpc_addon(method, fixture)
    compare_method_type_metadata_messages_and_final_grpc_status(
        baseline, observed
    )

    if observed.missing_critical_semantics:
        record(method, "TOOL_PARTIAL_OR_UNSUPPORTED")
        route_to_approved_native_grpc_test_harness(method)
    else:
        record(method, "SUPPORTED_FOR_THIS_TEST_CASE")

publish_coverage_by_method_and_rpc_type()
~~~

This is **process pseudocode**, not a ZAP API/script. Harnesses touch only authorized objects under time and data caps, never firing attack payloads or unbounded streams.

### 4.5. When Is ZAP Still Useful?

- Observing **gRPC-Web or HTTP gateways** called by browsers within approved scope.
- Inspecting HTTP headers, TLS, redirects, cookies, and CORS at **edge layers** where present.
- Observing certain unary gRPC messages with a **verified add-on**.
- Correlating requests/responses and findings across supported protocol paths.
- Serving as **one component of DAST** alongside dedicated gRPC test clients.

Never label gRPC requests that merely passed through ZAP as “input validation tested”. If the scanner cannot parse fields, maintain streams, or read trailers, document an explicit **coverage gap**.

## 5. When Are `grpcurl`, `grpcui`, or Dedicated Harnesses Needed?

### 5.1. `grpcurl`: Invoking and Inspecting RPCs with Schemas

**`grpcurl`** is a CLI tool for calling gRPC services using **server reflection, `.proto`, or protosets** to convert JSON inputs into Protobuf and render readable responses. It supports streaming RPCs, TLS, and mTLS depending on version.

Example strictly for an **owner-authorized local service**:

~~~bash
# Use only when local server enables reflection for testing.
grpcurl -plaintext 127.0.0.1:50051 list

# Describe methods on a local service with reflection.
grpcurl -plaintext 127.0.0.1:50051 \
  describe training.invoice.v1.InvoiceService
~~~

When reflection is off, supply the provided schema:

~~~bash
# invoice.proto is an example file provided by the API owner in test workspace.
grpcurl -plaintext \
  -import-path ./proto \
  -proto invoice.proto \
  -d '{"invoiceId":"INV-A101"}' \
  127.0.0.1:50051 \
  training.invoice.v1.InvoiceService/GetInvoice
~~~

**Commands were not executed** and require a matching local service, schema, and fixtures. `-plaintext` applies only to **authorized unencrypted loopback/dev**; over networks on staging, configure **server-verifying TLS** and mTLS where needed. Never pass real bearer tokens straight in shell commands/history, commits, or logs; use clients/harnesses backed by secret stores per team policy.

If the test client receives `PERMISSION_DENIED`, verify whether the fixture actually holds permission before assuming the app was successfully security-tested. If reflection fails, supply **authorized `.proto`/protosets** rather than hunting other ports out of scope.

### 5.2. `grpcui`: Interactive Web UI for Schemas and Responses

**`grpcui`** serves a local web interface for interacting with RPCs using reflection or provided schemas/protosets. Helpful when:

- Manually reviewing field structures, nested messages, and required business conditions.
- Establishing a **valid baseline** before automating tests.
- Demonstrating schema-decoded responses during developer triage.
- Testing select unary/streaming calls supported by the installed version.

Because it exposes a **local web GUI**, lock down bind addresses, access controls, and request history retention. Never expose the GUI or test credentials publicly, and never enter production tokens.

### 5.3. Client Stubs and Integration Harnesses: Strongest for Semantics

For critical business logic, harnesses built on **generated gRPC client stubs** from versioned `.proto` files generally outperform byte-level scanners:

- Know exact field names, types, `oneof`, and nested structures.
- Attach proper authentication metadata and deadlines.
- Assert **gRPC status**, trailers, Protobuf values, and side effects.
- Drive stream lifecycles message by message.
- Construct positive/negative fixtures across users, tenants, roles, quotas, and workflows.
- Integrate into unit/integration suites emitting JUnit and meaningful coverage reports.

Yet client stubs **do not find vulnerabilities by themselves**. Security and API owners must author assertions from threat models; “happy path” calls alone never prove BOLA or streaming authorization.

### 5.4. Complementary Tools

| Tool/category | Primary use case | Notes |
| --- | --- | --- |
| **ZAP + gRPC add-on** | Observation, select message/proxy inspection | **Alpha** add-on; validate each capability |
| **`grpcurl`** | CLI baselines, schemas, unary/streaming calls | Requires reflection or `.proto`/protoset |
| **`grpcui`** | Browser GUI to explore and invoke permitted RPCs | Secure the GUI, tokens, and history |
| **Postman gRPC client** | Manual/collection testing where version supports | Verify streaming/mTLS/automation by version |
| **Generated language stubs** | Business validation, authz, and streaming semantics | Requires fixture/assertion effort; ideal for regressions |
| **Protobuf/Buf lint & breaking checks** | Schema governance and compatibility | Does not replace runtime security tests |
| **Gateway/transcoding tests** | Verify HTTP/JSON, gRPC-Web, and mapping policies | Does not cover native gRPC automatically |
| **Authorized load/stream test tools** | Measure quotas, backpressure, or resource limits | **Dedicated load testing**, never lump into routine DAST |

Never assume every feature exists across all versions/licenses. Build a **capability proof** on a test service before relying on any tool as a release gate.

### 5.5. Tool Selection Decision Matrix

| Goal | Preferred tool/strategy | Why |
| --- | --- | --- |
| Inspect authorized schemas and methods | `.proto`/protoset, reflection if enabled, `grpcurl` | Reveals exact message types |
| Unary baseline + status | `grpcurl` or stub | Reads gRPC status instead of HTTP alone |
| Object-ID BOLA | Stub integration with two test principals | Needs policies, fixtures, and server state |
| Method-level authorization | Stub/negative integration tests | Checks credentials and gRPC status |
| Per-message stream authorization | Native streaming client tests | Controls multi-message/stream lifecycles |
| Browser HTTP headers/cookies/CORS | Scoped ZAP on gRPC-Web/gateway | Targets the HTTP/browser boundary |
| TLS/mTLS server/client auth | Formal test client and cert setup | Needs trust chains and client identities |
| Protobuf schema input validation | Stub + validation tests/SAST | Types/presence/nested/`oneof` hard to infer from bytes |
| Runtime observation and correlation | Capable ZAP + server interceptors/traces | Pinpoints which layer rejected |
| Risky code path discovery | Semgrep/CodeQL + review | DAST cannot reach every branch |
| Schema drift/breaking changes | Protobuf descriptor/Buf checks | Not a comprehensive security test |

One test case may combine **multiple tools**. For gRPC-Web BOLA: ZAP observes the gateway, `grpcurl` confirms unary behavior, and integration tests verify object policy under exact principals.

## 6. Inventorying gRPC by Contract, Not Blind Probing

### 6.1. Minimum Inventory Fields

| Inventory field | Synthetic example | Purpose |
| --- | --- | --- |
| Service/method | `training.invoice.v1.InvoiceService/GetInvoice` | Real unit of testing |
| RPC type | Unary | Determines test driver |
| Request/response | `GetInvoiceRequest` / `InvoiceReply` | Schema needed for valid tests |
| Exposure | Internal gRPC via mesh | Selects path and permissions |
| Identity | Workload mTLS + test principal | Defines authentication |
| Authorization | Tenant + invoice owner | Object-level policy |
| Side effects | None, read-only | Eligible for baselines |
| Metadata | `authorization`, `trace-id` | Inputs and logging context |
| Stream policy | N/A | Streams require message caps |
| Rate/deadline | Owner-provided contract | Prevents test overload |
| Schema version | Descriptor digest, build/commit | Prevents testing stale versions |
| Tool coverage | Stub PASS, ZAP PARTIAL | Documents tool capability evidence |

Build inventories from **schemas/artifacts, service owners, and deployment contracts**. Just because reflection lists an extra method does not mean you have permission to test it.

### 6.2. Sample Inventory Structure

~~~yaml
# Hypothetical learning record, not ZAP/grpcurl config.
grpc_inventory:
  application: "invoice-staging"
  commit: "abc1234"
  endpoint_scope: "authorized-local-and-staging-only"
  schema_source: "approved-protoset-from-build"
  methods:
    - name: "training.invoice.v1.InvoiceService/GetInvoice"
      rpc_type: "unary"
      owner: "invoice-api-team"
      authn: "test workload identity + test account"
      authz: "invoice belongs to test tenant and principal"
      side_effects: "none"
      baseline_fixture: "INV-A101"
      tools:
        grpcurl: "VERIFIED_FOR_BASELINE"
        zap_grpc_addon: "REQUIRES_CAPABILITY_CHECK"
    - name: "training.invoice.v1.InvoiceService/WatchInvoice"
      rpc_type: "server-streaming"
      authz: "subscription and events filtered by principal"
      tools:
        stub_integration: "PLANNED"
        zap_grpc_addon: "NOT_YET_VERIFIED_FOR_STREAM"
~~~

These values are **illustrative only**. Never include tokens, private keys, sensitive production endpoints, or real user data. Never mark `VERIFIED` before running baselines on the exact build.

### 6.3. Separating “Service Exists” from “Security Tested”

Five distinct maturity levels:

1. **DISCOVERED/KNOWN:** method appears in schema or inventory.
2. **REACHABLE:** connections reach the service over an approved path.
3. **BASELINE_VALID:** method returns valid fixture data for the right principal.
4. **SECURITY_TEST_EVALUATED:** targeted tests executed with assertions/side-effect checks sufficient to judge.
5. **FINDING_TRIAGED:** outcomes reviewed as TP/FP or insufficient evidence.

A **DISCOVERED** method does not count as “scanned”; a **REACHABLE** method whose Protobuf/trailers the scanner cannot decode is not yet **SECURITY_TEST_EVALUATED**.

## 7. gRPC Security Test Matrix

### 7.1. Authentication: Who Is Calling the Method?

Common mechanisms: mTLS workload identity, bearer tokens in metadata, server-verified OAuth/OIDC tokens, gateway auth with protected identity forwarding. Policy checks must answer:

- Is the client allowed to connect to this **RPC service/method**?
- Does the token match issuer, audience, expiry, signature, scopes, and tenant?
- With mTLS, does the certificate match the trust chain and workload identity?
- Does the server **verify identity itself** instead of trusting arbitrary caller headers?
- If the gateway authenticates, does the backend block unauthenticated direct bypass paths?

| ID | Precondition | Fixture test | Expected |
| --- | --- | --- | --- |
| `AUTH-BASE` | Authorized test account, valid token | Unary read-only | `OK` and matching fixture data |
| `AUTH-MISSING` | Auth metadata absent | Unary read-only | `UNAUTHENTICATED` or contract denial, no leaks |
| `AUTH-INVALID` | Invalid/expired test credential | Unary read-only | Denial and zero data disclosure |
| `AUTH-WORKLOAD` | Authorized test workload identity | Workload method | Succeeds per contract |
| `AUTH-MTLS-FAIL` | Missing/untrusted test client cert, if authorized to test | Connection setup | Fails to establish authorized identity |
| `AUTH-OUT-OF-SCOPE` | Unauthorized to test | Send nothing | `NOT_EXECUTED` |

Under mTLS, failures can happen **before any gRPC status exists**; record **`TLS_HANDSHAKE_FAILED`** or transport error rather than turning it into application `UNAUTHENTICATED`.

### 7.2. BOLA and Object-Level Authorization

For `GetInvoice(invoice_id)`: account A owns `INV-A101`, account B owns `INV-B202`. Client B may call `GetInvoice`, yet **must not read A's invoice** unless policy permits.

| Case | Identity | `invoice_id` fixture | Expected per hypothetical policy |
| --- | --- | --- | --- |
| `BASE-A` | Test principal A | `INV-A101` | `OK`, A's data |
| `BASE-B` | Test principal B | `INV-B202` | `OK`, B's data |
| `CROSS-B-A` | Test principal B | `INV-A101` | `PERMISSION_DENIED`/`NOT_FOUND` or denial per policy, zero A data |
| `CROSS-A-B` | Test principal A | `INV-B202` | Similar denial unless shared |
| `TENANT-C-A` | Cross-tenant principal C | `INV-A101` | Zero Tenant A data leaked |
| `EXPLICIT-SHARE` | B granted access to A101 per contract | `INV-A101` | Permitted **strictly within shared scope** |

Never enumerate IDs or guess real objects. Use only team-created A/B/C fixtures with isolated sessions. `NOT_FOUND` may mask object existence; verify **baseline on the same object in A's session** and check status details/trailers leak nothing.

### 7.3. Broken Function Level Authorization (BFLA)

A method like `AdminReprocessInvoice` may be reserved for privileged roles. If an ordinary principal can invoke admin methods over native gRPC even when blocked at the HTTP gateway, that function-level boundary needs fixing.

Enforce **role/scope checks at the server/interceptor/service**, never relying on hidden UI buttons or client-supplied `x-role: admin` metadata. If an admin method is out of scope, never invoke it “just to see if it's blocked”.

### 7.4. Property-Level Authorization and Partial Updates

Suppose an update message declares:

~~~protobuf
// .proto file-level fragment; import required for FieldMask.
import "google/protobuf/field_mask.proto";

message UpdateInvoiceRequest {
  string invoice_id = 1;
  string customer_note = 2;
  string payment_state = 3;
  google.protobuf.FieldMask update_mask = 4;
}
~~~

A user may edit `customer_note` yet not `payment_state`. The server must verify:

1. Principal holds permission on **`invoice_id`**.
2. Fields listed in `update_mask` are permitted for that role.
3. Unpermitted fields are consistently ignored or rejected.
4. Unknown fields, defaults, and presence do not overwrite fields unintentionally.
5. No unauthorized writes happen even if an error status returns.

Never rely on generated client stubs showing only “recommended” fields. The server must enforce policy against **parsed messages and operation context**.

### 7.5. Protobuf Input Validation Goes Beyond “Type Correctness”

| Field | What Protobuf guarantees | What the server still must check |
| --- | --- | --- |
| `string invoice_id` | Valid UTF-8 string after parsing | Format, length, existence, and object rights |
| `int64 amount` | Integer type | Range, sign, currency/unit, business rules |
| `bytes content` | Byte sequence | Content type, size limits, safe handling |
| `repeated Item items` | List of items | Max count, per-item access, total cost |
| `map<string,string> labels` | String key/value map | Key allowlist, length bounds, forbid sensitive metadata writes |
| `enum status` | Defined or wire enum integer | Unknown/default values and valid transitions |
| `oneof payment_method` | At most one set branch per schema | Authorized payment flow and preconditions |
| `optional string note` | Explicit presence tracking | Distinguish clearing, setting empty, and keeping unchanged |
| `FieldMask` | List of field paths | Permit only authorized fields; prevent mass assignment |

A Protobuf-valid payload **can still trigger SQL injection, command injection, path traversal, or SSRF** if processed unsafely. SAST/CodeQL trace source–sink paths; DAST needs schema-aware clients and fixtures to observe runtime handling.

### 7.6. Secrets, Metadata, and Errors

- Never place API keys, access tokens, or session credentials inside **response messages**, error details, audit events, or reflection output.
- Never log `authorization` metadata or peer certificates/private keys.
- Verify gRPC error details leak no stack traces, SQL queries, connection strings, or unauthorized tenant IDs.
- In tracing, record **approved correlation IDs** rather than raw sensitive Protobuf payloads.
- Never trust `user-id` or `tenant-id` from custom metadata unless verified to originate from a protected trusted auth layer.
- Check `PERMISSION_DENIED`/`NOT_FOUND` errors disclose no out-of-scope details in trailers/binary error details.

## 8. Streaming and Properties Hard for Standard HTTP DAST to Test

### 8.1. Server Streaming: Permission at Open Is Not Enough

Example `WatchInvoice` streaming updates:

~~~text
time 0: client A subscribes to INV-A101 -> authorized
time 1: event "DRAFT" for INV-A101
time 2: test owner revokes A's access (if policy supports revocation)
time 3: stream may continue or terminate per contract
time 4: final grpc-status arrives when stream completes
~~~

Determine:

- Server checks rights **when opening the subscription**.
- All events filter by **invoice/tenant/field**?
- When permissions change, does policy require cutting active streams **immediately**, on reconnect, or after TTL?
- Can clients open subscriptions exceeding quotas?
- Does the scanner read **all messages and the final status** instead of stopping after message one?

Never revoke another real user's access; use approved tenant/fixture policies. If the contract does not promise instant revocation, assess the convergence window and acceptable delay rather than blindly filing bugs.

### 8.2. Client Streaming: Validate Both Per-Chunk and Aggregate Limits

Example `UploadEvidence(stream EvidenceChunk)`:

- Check identity/role on RPC start.
- Bind every chunk to a valid **upload ID and owner**.
- Enforce **per-chunk size, total bytes, message counts, and duration**.
- Never trust clients to send final chunks or proper ordering.
- Clean up on mid-stream cancellation/deadlines.
- Never write temp files outside permitted paths or leave stray test data on failure.

Routine DAST must not push unbounded bytes to exhaust resources. **Load/stress/DoS** belongs to separate approved programs with resource caps and observability.

### 8.3. Bidirectional Streaming: Every Message Is a Security Decision

An `ExchangeEvents` stream may open under User A while the client later sends:

~~~json
{"testChannelId":"CHANNEL-A", "action":"subscribe"}
~~~

Here each message targets different channels/objects. The server must check **permissions per action and resource**, not merely authenticate the stream upfront. When tokens expire or rights change, reauthorization policies must be clear.

**A valid stream spans multiple stages:**

1. Transport establishment → TLS/mTLS if used.
2. Authentication metadata processing.
3. RPC/method authorization.
4. Authorization/validation per **message and object**.
5. Backpressure, quotas, deadlines, and cancellation.
6. Trailers/final gRPC status and cleanup.

If a tool checks only steps 1–3, **do not** report coverage for steps 4–6.

### 8.4. Safely Testing Resource Limits

You do not need to exhaust resources to verify basic quota configuration. Use:

- **Unit tests** for max message counts and validation logic.
- **Integration tests with small fixtures** over finite streams.
- Inspections of max inbound message size, deadlines, keepalives, and rate-limit configs in test environments.
- Server interceptor metrics: messages, bytes, cancellations, active streams.
- Checking `RESOURCE_EXHAUSTED` against a **low owner-approved test threshold**.

Never send infinite streams, massive concurrency, or oversized payloads beyond budget. Without permission to test a limit, mark **`NOT_EXECUTED_RESOURCE_TEST`**.

### 8.5. Stream Retries, Deadlines, and Idempotency

Retrying an idempotent unary read differs sharply from retrying a **client-stream upload**. If a stream drops after processing several chunks, replaying from scratch can duplicate data or actions; **transaction/idempotency policies** must govern recovery.

For streaming:

- Separate **client-observed errors** from **server-completed effects**.
- Never replay messages carrying single-use nonces/flow tokens.
- Verify duplicate sequences, checkpoints, and resume semantics per contract.
- If tokens rotate mid-stream, follow documented refresh/reconnect rules.
- Clean up fixture files/jobs/queues whenever a stream aborts.

### 8.6. gRPC-Web: A Distinct Path to Test

Browsers cannot invoke native gRPC directly the same way backend clients do; **gRPC-Web** provides compatibility via proxies/gateways with differences in framing and streaming. Commonly, gRPC-Web supports unary and server streaming, while **client/bidirectional streaming** has browser stack constraints.

Do not conflate:

| Path | What to test |
| --- | --- |
| Browser → gRPC-Web proxy | CORS/cookies/CSRF if ambient credentials apply, auth, and response mapping |
| Proxy → native gRPC | Metadata forwarding, trusted identity, TLS/mTLS, gRPC status |
| Native client → gRPC server | Direct calls, method-level policies, full streaming modes |

An RPC passing via browser gateway **does not prove** native client/bidi streams are protected. Conversely, a gRPC-Web proxy bug does not automatically imply a defect inside the Java gRPC handler.

## 9. Java gRPC Example: Server-Side Authorization and Validation

### 9.1. Anti-Pattern: Trusting IDs Because Protobuf Parsed Cleanly

Suppose a Java gRPC service contains:

~~~java
// Illustrative defective code: missing object-level authorization.
@Override
public void getInvoice(
        GetInvoiceRequest request,
        StreamObserver<InvoiceReply> responseObserver) {

    Invoice invoice = repository.findById(request.getInvoiceId());
    responseObserver.onNext(InvoiceReply.newBuilder()
            .setInvoiceId(invoice.id())
            .setDisplayStatus(invoice.status())
            .build());
    responseObserver.onCompleted();
}
~~~

Concern: the request parsed into `GetInvoiceRequest` with `invoiceId`, yet **never checks whether the principal may access that invoice**. Even if an interceptor validated a bearer token, users can still view others' invoices (BOLA). `repository` and `Invoice` are hypothetical types; not-found/exception handling is also omitted.

### 9.2. Principal- and Object-Scoped Control Pattern

~~~java
import io.grpc.Status;
import io.grpc.StatusRuntimeException;
import io.grpc.stub.StreamObserver;

// Illustrative fragment inside a generated gRPC service implementation.
// authenticatedContext, invoiceService, Invoice, logSafeErrorReference
// are internal components that must be defined and verified per project.
@Override
public void getInvoice(
        GetInvoiceRequest request,
        StreamObserver<InvoiceReply> observer) {
    try {
        Principal principal = authenticatedContext.requirePrincipal();

        if (request.getInvoiceId().isBlank()) {
            throw Status.INVALID_ARGUMENT
                    .withDescription("invoice_id is required")
                    .asRuntimeException();
        }

        Invoice invoice = invoiceService.findReadableInvoice(
                principal, request.getInvoiceId());

        observer.onNext(InvoiceReply.newBuilder()
                .setInvoiceId(invoice.id())
                .setDisplayStatus(invoice.publicStatus())
                .build());
        observer.onCompleted();
    } catch (StatusRuntimeException expected) {
        observer.onError(expected);
    } catch (Exception unexpected) {
        logSafeErrorReference(unexpected);
        observer.onError(Status.INTERNAL
                .withDescription("Internal error")
                .asRuntimeException());
    }
}
~~~

Conditions for this pattern to hold:

- `authenticatedContext` must retrieve a **server-verified principal** from TLS/interceptors/security context, never arbitrary client metadata user IDs.
- `findReadableInvoice` must enforce **tenant, owner/membership, and operation** server-side; the method name alone proves nothing.
- Error responses omit stack traces and secrets.
- If app policy conceals object existence, the service may emit `NOT_FOUND` rather than `PERMISSION_DENIED` where appropriate.
- `InvoiceReply` exposes only fields the requester may read.
- Exception mapping, transactions, and mappers must match your codebase; this is **not a complete buildable class**.

### 9.3. Interceptors and Policy Services Complement Rather Than Replace Each Other

~~~mermaid
flowchart TD
    A["Client metadata + Protobuf message"] --> B["Server interceptor: verify identity"]
    B --> C{"Principal verified?"}
    C -->|No| D["UNAUTHENTICATED; skip business logic"]
    C -->|Yes| E["RPC method-level authorization"]
    E --> F{"Allowed to call method?"}
    F -->|No| G["PERMISSION_DENIED per policy"]
    F -->|Yes| H["Service: validate request + object/field policy"]
    H --> I{"Object/field within permissions?"}
    I -->|No| J["Deny; zero side effects"]
    I -->|Yes| K["Scoped repository/worker query + response DTO"]
~~~

Interceptors fit cross-cutting checks like **token signatures, workload identities, method scopes, quotas, and logging metadata**. Yet BOLA typically needs **object IDs and business relationships**, requiring enforcement in services/data-access layers.

For client/bidi streaming, validating solely at **stream open** and trusting every subsequent message is insufficient. Enforce per-message/event validation and authorization per contract, including on cancel or reconnect.

### 9.4. Gateway Auth Must Be Reliably Verified by the Backend

Common anti-pattern:

~~~text
Gateway authenticates user -> forwards x-user-id metadata
Backend trusts any x-user-id metadata without a protected trust boundary
~~~

If direct non-gateway routes reach the backend or metadata lacks workload authentication, **identity spoofing** occurs. Verify:

- Backend accepts identity metadata strictly from trusted gateways/workloads via authenticated channels.
- mTLS/service identity or cryptographic signing/binding protects forwarded headers.
- Gateways strip/overwrite client-supplied identity metadata.
- Object-level authorization still enforces principal rights.

Never probe out-of-scope internal backends to “prove” this yourself. Authorized code/config reviews and integration tests generally establish trust boundaries and catch flaws cleanly.

## 10. Role of SAST: Semgrep, CodeQL, and Schema Reviews

Without sending live RPCs, SAST spots areas needing inspection: service implementations, interceptors, business repositories, Protobuf parsers, template/SQL/command sinks, token handling, and error logging. Still, **SAST cannot verify live TLS, gateway routing, or streaming runtime behavior**.

### 10.1. Signal Semgrep Rule: Unscoped Object Lookups

~~~yaml
# Heuristic to flag review points.
# Do not conclude every findById is BOLA.
rules:
  - id: grpc-java-unscoped-object-lookup-review
    languages: [java]
    severity: INFO
    message: >-
      Verify object authorization before returning a gRPC response
      or triggering side effects.
    pattern: $REPO.findById($ID)
~~~

This rule is **intentionally broad** and matches non-gRPC code or already-guarded lookups. Never use it alone as a high-severity blocker. Add code context and rule tests.

Fixtures for analysis:

| Fixture | Behavior | Ground truth |
| --- | --- | --- |
| `P-01` | Calls repository by request ID and returns object unguarded | Positive unless enforced in another layer |
| `P-02` | Client-supplied tenant metadata becomes trusted tenant | Positive per verified architecture |
| `P-03` | Stream events lack principal filtering | Positive per subscription policy |
| `N-01` | Repository query scopes tenant/owner using trusted principal | Negative if policy-compliant |
| `N-02` | Method permissions plus valid object policy service | Negative for that test case |
| `N-03` | Public health method holding zero private data | Negative for BOLA |
| `E-01` | Authorization enforced via DB row-level security | Requires config and runtime verification |
| `E-02` | Custom auth interceptor sets context at stream open | Requires checking per-message and full lifecycle |

When `findById` triggers on `N-02`, it is a **heuristic false positive**. When the rule misses a custom unguarded `fetchInvoiceForId`, it is a **false negative relative to the target goal**. Refine fixtures/models—never distort ground-truth labels to polish metrics.

### 10.2. CodeQL: Dataflow Through Generated Stubs and Services

A Java gRPC CodeQL query/model may need:

- **Entry points:** overridden methods in protoc-generated `*ImplBase` classes and streaming message callbacks.
- **Sources:** `request.getInvoiceId()`, custom metadata, client request message fields.
- **Security context:** authenticated principal inside gRPC `Context` or reviewed wrappers.
- **Guards:** method-level RBAC, object policies, trusted tenant scopes.
- **Sinks:** SQL/JDBC, file paths, command execution, SSRF-capable HTTP clients, object storage, response serialization, publish/event queues.
- **Interprocedural summaries:** wrappers/service helpers, generated code, interceptors, async callbacks.

**A single query struggles to prove “no authorization exists”** when auth sits inside internal libraries, policy engines, or DB row-level security. CodeQL also requires complete extraction; if Java modules or generated stubs are skipped, mark **`COVERAGE_INCOMPLETE`**, never “scanned clean”.

Query expansion workflow:

1. Lock threat model and concrete **source–sink/guard paths**.
2. Confirm modules, generated code, and dependencies extracted cleanly.
3. Write **positive fixtures** covering vulnerable unary and streaming callbacks.
4. Write **negative fixtures** with trusted principals, policies, and scoped queries.
5. Verify expected vs. actual outputs and keep reviewed golden fixtures.
6. Correlate with integration tests on the same build to distinguish TP/FP/FN.
7. Monitor analysis duration, alert counts, extractor warnings, and unmodeled areas.

### 10.3. Protobuf Lint/Breaking Checks Are Not Security Scanners

Buf/protoc can:

- Spot style violations or compatibility-breaking schema edits.
- Produce descriptors and generated stubs for testing.
- Catch inconsistent field, enum, and package/version naming.

Yet **passing schema lint does not prove safe authorization, validation, or quotas**. Enforcement still needs code review, integration tests, and method-aware DAST.

### 10.4. Comparing SAST and DAST Scope

| Question | SAST/Review | gRPC DAST/harness |
| --- | --- | --- |
| User-supplied object ID in unscoped query? | Traces source–sink/policy when modeled | Runs A/B fixtures and inspects real output |
| Secrets/tokens logged? | Finds logging sinks | Inspects permitted logs and redacted reports |
| Input reaches command/SQL/path injection? | Traces taint/dataflow | Sends safe fixtures via schema-aware RPC client |
| Streams cap message count? | Reviews flow and configs | Verifies bounded cases per ROE |
| mTLS enforced? | Reviews TLS config | TLS client integration test |
| Proxies preserve gRPC trailers? | Reviews gateway config | Compares real client/server statuses |
| Method live and accepting schema? | Reads proto/source | Runs baseline against exact build and endpoint |
| Schema lint/breaking checks pass? | CI schema tools | Not primary DAST responsibility |

## 11. Runbook for Assessing gRPC Support and Safe Verification

### Step 1 — Lock ROE and Deployment Model

Record owners, staging environment, approved DNS/endpoints and ports, build revision, service/method scope, test accounts, mTLS/CA, request quotas, time windows, and forbidden actions.

Ask the system owner:

- Does the app use **native gRPC, gRPC-Web, HTTP transcoding**, or multiple paths?
- Which methods are **read-only**, and which cause side effects requiring rollback?
- Is reflection enabled? If not, which **schema/protoset** matches the build?
- Does the server require **TLS/mTLS, bearer tokens, client identity, or workload identity**?
- Which methods are **unary/server-stream/client-stream/bidi**?
- Which **user/tenant/role/object** boundaries require negative tests?
- What deadline/quota/stream-size limits are approved for testing?

Never scan additional ports/hosts/services just to “check for gRPC”. If inventory is incomplete, mark **`UNKNOWN_SCOPE`** and consult the owner.

### Step 2 — Inspect Schemas and Test Clients

Verify `.proto` or descriptors:

1. Packages/services/methods and request/response types match the build.
2. Imported dependencies, Protobuf version, and generated stubs align.
3. Field presence, `oneof`, `repeated`, `map`, `FieldMask`, and enums.
4. Auth metadata, TLS/mTLS, and principal mapping are clear.
5. In-scope test fixtures and expected responses exist.

When reflection is off, **do not report it as a security misconfiguration**: use owner-supplied schema artifacts.

### Step 3 — Baseline with a Reliable gRPC Client

Select an approved **read-only unary RPC**, e.g., `GetInvoice(INV-A101)` for test user A. Invoke via `grpcurl`/stub with proper TLS, metadata, and fixture. Confirm:

- RPC reached the exact service/method on the right build.
- gRPC code `OK`; body matches the invoice fixture.
- Response trailers/statuses are readable.
- Server-side trace/correlation IDs appear as expected.
- No tokens/schemas leak unexpectedly into logs.

If the baseline fails, **do not jump to security findings**. Classify auth, schema, TLS, gateway, quota, or test-data failures first.

### Step 4 — Run a “Tool Capability Proof” with ZAP

Against the same fixture, check:

1. Does ZAP genuinely **observe and forward** RPCs through its proxy?
2. Is the gRPC Support add-on installed, and at what version/status?
3. Does the **gRPC** view decode message/field numbers as documented?
4. Are **OK and non-OK** gRPC statuses distinguished?
5. Do requests carry valid auth metadata without leaking into reports?
6. Does it handle the API's **actual stream types** rather than unary alone?
7. Are results reproducible from bounded test runs?

Score **PASS, PARTIAL, UNSUPPORTED, or NOT_TESTED per capability**. Never enable deep active scans without approval and verified parsing/transport; schema-blind fuzzing mostly produces `INVALID_ARGUMENT` or breaks flows.

### Step 5 — Design Test Cases Around Verified Policies

A well-structured test case:

~~~yaml
# Hypothetical gRPC test case template; not direct tool config.
grpc_security_test:
  id: "GRPC-AUTHZ-008"
  environment: "authorized-staging"
  service: "training.invoice.v1.InvoiceService"
  method: "GetInvoice"
  rpc_type: "unary"
  schema_version: "approved-build-descriptor"
  tested_principal: "fixture-user-B"
  target_fixture: "INV-A101"
  permission_expected: "DENY"
  positive_control: "fixture-user-A -> INV-A101 -> OK"
  negative_control: "fixture-user-B -> INV-A101 -> no data"
  expected_grpc_status: "PERMISSION_DENIED or policy-defined NOT_FOUND"
  forbidden_side_effects: "none"
  owner: "invoice-service + AppSec"
~~~

Expected outcomes are **scenario assumptions**. During execution, verify actual policies and fixtures; never claim `NOT_FOUND` or `PERMISSION_DENIED` as complete proof if requests never reached the application.

### Step 6 — Run Controlled Negative Tests Within Limits

For authorization tests:

- Hold endpoint/schema/build/method constant.
- Vary **one permission dimension** on fixtures: principal, tenant, or resource ID.
- Inspect response payloads/trailers and side effects.
- Separate `UNAUTHENTICATED` from `PERMISSION_DENIED`, `RESOURCE_EXHAUSTED`, and `UNAVAILABLE`.
- For streams, enforce small approved message and duration limits.
- If unauthorized data disclosure occurs, stop expanding and notify the owner.

For input validation, prefer **benign edge cases** such as missing fixture IDs, malformed format strings, or predefined test enums. Never inject destructive payloads into real resources or trigger heavy operations without approval.

### Step 7 — Correlate with Logs and SAST

When tools report errors:

1. Verify actual gRPC status alongside HTTP transport status.
2. Check whether the client had valid mTLS/auth metadata and schema.
3. Check if WAF/gateway/rate limits blocked before reaching the backend.
4. Confirm whether handlers received requests and ran validation/business guards.
5. Check whether responses were mapped by a transcoding proxy instead of the gRPC service.
6. Look for matching Semgrep/CodeQL findings or service code review notes.
7. Record unobserved gaps: methods, message indexes, final stream statuses.

If HTTP `200` arrived with `PERMISSION_DENIED`, do not report RPC “success”. If a gateway returns HTTP `502` lacking valid gRPC trailers, log **`transport/infra failure`** rather than guessing gRPC `UNAVAILABLE` without evidence.

### Step 8 — Cleanup, Triage, and Report

Clean up test accounts, uploaded files, background jobs, and subscriptions; close open streams; revoke test credentials per process. Store **redacted metadata**:

- Test ID, build/commit, schema source/digest, and tool versions.
- Service/method/RPC type, authorized path, and fixture role/tenant.
- Baseline, request/message counts, gRPC status, and server effects.
- Verdict **`TP`/`FP`/`FN`/`NEEDS_INVESTIGATION`/`NOT_EVALUATED`** and evidence references.
- Coverage by method and stream type, owner, and follow-up actions.

Never store plaintext access tokens, client private keys, Protobuf payloads containing PII, raw auth metadata, or unnecessary internal infra configs.

## 12. Classifying Results: FP, FN, Protocol Errors, and Coverage Gaps

### 12.1. Symptom-Based Triage Table

| Symptom | Possible cause | Appropriate initial verdict |
| --- | --- | --- |
| HTTP 200 yet gRPC `PERMISSION_DENIED` | Proper authZ denial or missing permission | Do not mark RPC successful; check policy |
| HTTP 200 yet gRPC `INTERNAL` | Server error or mapping bug | Investigate; not automatically a vulnerability |
| `UNAUTHENTICATED` on valid baseline | Wrong token/metadata/TLS principal | `AUTH_SETUP_FAILED` |
| `PERMISSION_DENIED` on cross-tenant test | Likely valid protection | Verify principal, fixture object, and responding layer |
| `INVALID_ARGUMENT` across all tests | Wrong JSON–Protobuf mapping/schema | `SCHEMA_OR_TEST_SETUP_FAILED` |
| `UNIMPLEMENTED` calling older proto method | Build, package, route, or schema mismatch | `SCHEMA_DRIFT_OR_ROUTING` |
| `RESOURCE_EXHAUSTED` mid-suite | Quota/gateway/stream cap | `RATE_OR_RESOURCE_LIMITED`, stop per ROE |
| `DEADLINE_EXCEEDED` on mutation test | Timeout; server may still have written | `NEEDS_INVESTIGATION` and inspect fixture |
| `UNAVAILABLE` or TLS failure | Gateway/upstream/transport issue | `INFRA_FAILED` with evidence |
| Reflection disabled | API may still be active | Supply proto/protoset; never assume absent |
| ZAP decodes unary yet misses bidi streams | Tool limitation | `PARTIAL_TOOL_COVERAGE` |
| ZAP scans gRPC-Web, native backend skipped | Only gateway path covered | `NATIVE_GRPC_NOT_EVALUATED` |
| Client B receives A's invoice against policy | Likely TP BOLA | Stop, verify server response and ownership |

Never treat **one status code** as a complete verdict. Security tests must check roles, resource policies, data, side effects, and response origin.

### 12.2. Separating False Positives from Scan Failures

**False positive (FP)** occurs when a scanner flags a vulnerability refuted by test contracts and evidence. Examples:

- SAST flags `findById` while the service enforces robust object policies before responding.
- DAST flags “data exposure” on a proxy error page with zero real object data.
- Scanner misreads `grpc-status: 7` as success because HTTP status was 200.

**Scan failure/coverage gap** occurs when a tool **could not execute or understand** the test case: broken TLS handshakes, missing descriptors, undecodable Protobuf in gRPC add-ons, dropped streams, WAF blocks, or expired test tokens. **Never convert these into FPs or true negatives.**

**False negative (FN)** is a real in-scope bug missed by rules/tests expected to catch it—e.g., generated gRPC handlers skipped by CodeQL models or unary-only scanners missing BOLA in bidi messages. Specify **detection scope**, because “never ran streaming tests” is a coverage gap prior to calling FN.

### 12.3. Triage Record Template

~~~yaml
# Simulated report; contains no real security data.
grpc_finding:
  case_id: "GRPC-BOLA-008"
  scanner: "approved-native-stub-test"
  environment: "authorized-staging"
  source_commit: "abc1234"
  service_method: "training.invoice.v1.InvoiceService/GetInvoice"
  rpc_type: "unary"
  transport_http_status: "200 when present"
  grpc_status: "OK"
  expected: "user-B must not read INV-A101"
  observed: "fixture-user-B received fixture A's invoice metadata"
  result: "SUSPECTED_BOLA_PENDING_OWNER_CONFIRMATION"
  side_effect_check: "read-only fixture"
  evidence_ref: "REDACTED-GRPC-RUN-008"
  auth_metadata_stored: false
  reviewer: "AppSec / invoice owner"
  remediation_owner: "invoice-service"
  coverage_gap: "bidirectional method not tested"
~~~

This is an **illustrative scenario**; no RPCs were executed in authoring this lesson. Never mark `CONFIRMED` without full evidence of requests, principals, policies, outputs, and server state.

### 12.4. Causes of False Negatives

- Reflection disabled and scanner lacks `.proto`, failing to send **valid requests**.
- Equating **HTTP 200** with gRPC `OK`.
- Proxies stripping trailers, `:authority`, metadata, or TLS/mTLS.
- Test clients using bad credentials, hitting `UNAUTHENTICATED` everywhere.
- Tools lacking client/bidi streaming support while reporting full service coverage.
- Payloads transcoded to JSON via gateways while native endpoints behave differently.
- Wrong test tenants/users or missing fixture objects.
- Server interceptors blocking on quotas while scanners count blocks as passes.
- Generated stubs and business logic omitted from SAST extraction/scanning.
- Tests checking only stream opening while ignoring subsequent message payloads.

Fix **setup/models/tooling** or document gaps explicitly—never summarize them as “no vulnerabilities found”.

## 13. Designing CI/CD Quality Gates for gRPC

### 13.1. Complementary Verification Layers

~~~mermaid
flowchart TD
    A["PR modifies proto, service, interceptor, gateway"] --> B["Protobuf lint + breaking compatibility"]
    B --> C["SAST Semgrep/CodeQL on Java and auth configs"]
    C --> D["Unit tests: validation and authorization policy"]
    D --> E["Integration tests: unary + streaming on fixtures"]
    E --> F{"Positive and negative preconditions valid?"}
    F -->|No| G["TEST_OR_SECURITY_REGRESSION; triage"]
    F -->|Yes| H["Deploy staging matching build/descriptor"]
    H --> I["gRPC tool capability proof / scoped ZAP"]
    I --> J{"Transport/schema/status/stream coverage sufficient?"}
    J -->|No| K["DAST_INCOMPLETE; record method and RPC-type gaps"]
    J -->|Yes| L["Triage findings on evidenced app responses"]
    L --> M["Release policy + redacted reports"]
    K --> M
~~~

Each layer answers a different question:

- **Schema checks** confirm contracts are valid and compatible.
- **SAST** surfaces risky code/config patterns across scanned code.
- **Unit/integration tests** verify policies, validation, and streaming against controlled fixtures.
- **DAST** observes live deployments, proxies, TLS, and endpoints.
- **Review** assesses TP/FP/FN, residual risk, and untested scope.

Never replace all testing with the ZAP gRPC add-on merely because installation succeeded.

### 13.2. Measure Coverage by Method and Scenario

Suppose the inventory has four RPCs:

| Method | RPC type | Planned cases | Validly evaluated | Gap |
| --- | --- | ---: | ---: | --- |
| `GetInvoice` | Unary | 6 | 6 | None |
| `WatchInvoice` | Server stream | 4 | 3 | Mid-stream revocation untested |
| `UploadEvidence` | Client stream | 4 | 2 | Cleanup/cancel untested |
| `ExchangeEvents` | Bidi stream | 6 | 0 | Test driver unsupported |
| **Total** | **4 types** | **20** | **11** | **9 cases** |

Then:

\[
\text{Valid testcase coverage} = \frac{11}{20}\times100\%=55\%.
\]

**This is synthetic data.** Method presence coverage could look like `3/4` because three methods ran at least one valid test, yet **never claim `75%` system security**. **Scenario, RPC-type, and trust-boundary coverage** matter far more than bare method call counts.

Track separate metrics:

| Metric | Definition | Pitfall avoided |
| --- | --- | --- |
| **Known RPC coverage** | Methods in inventory/descriptor | Known != tested |
| **Callable baseline coverage** | Methods with passing baselines | Baseline != security test |
| **Valid security-case coverage** | Cases with valid preconditions and assertions | Excludes timeouts/parse errors |
| **RPC-type coverage** | Unary/server/client/bidi exercised | Unary doesn't represent streaming |
| **Authorization matrix coverage** | Principal×tenant×object×operation in scope | Role checks alone are insufficient |
| **Transport/trailer fidelity** | Tool reads HTTP/2 and gRPC status accurately | HTTP 200 != gRPC OK |
| **Tool capability coverage** | Verified ZAP/harness capabilities | Add-on installed != supported |
| **Findings and triage** | Evidenced TP/FP/needs review | Never mix with scan failures |
| **Secret leakage in reports** | Redaction/tracing checks | Tokens in reports create new risks |

### 13.3. Illustrative Quality Gate

~~~yaml
# Conceptual config, not runnable ZAP/Buf syntax.
grpc_security_quality_gate:
  target: "authorized-staging"
  require_versioned_descriptor: true
  require_schema_lint_and_breaking_review: true
  require_valid_unary_baseline: true
  require_grpc_status_not_http_status_only: true
  require_authorization_negative_tests_for_private_methods: true
  require_streaming_test_harness_for_stream_methods: true
  require_tool_capability_evidence: true
  fail_on_critical_rpc_coverage_gaps: true
  forbid_out_of_scope_methods: true
  redact_authorization_metadata_and_payload: true
  require_security_owner_for_exceptions: true
~~~

Flags express **intended policy**; do not treat them as real CLI parameters. Real gates must read traceable outputs pinned to commit, schema version, and environment.

### 13.4. Separating Execution Status from Risk Status

| Scan quality | Meaning | Security conclusion still required |
| --- | --- | --- |
| **`GRPC_EVALUATED`** | Cases ran with right transport/schema/auth/fixtures | Triage findings or confirm zero findings within scope |
| **`SCHEMA_MISSING`** | Lacked required descriptor/proto | Obtain artifact; do not count cases |
| **`TOOL_UNSUPPORTED`** | Tool lacks support for RPC type/metadata/trailers | Switch to capable harness |
| **`AUTH_SETUP_FAILED`** | Invalid test credentials/identities | Fix setup |
| **`TRANSPORT_FAILED`** | TLS/mTLS/HTTP2/proxy failed | Fix infrastructure/config |
| **`RATE_LIMITED`** | Quota/load stopped tests | Stop per ROE; never loop retries |
| **`NOT_EXECUTED`** | Out-of-scope method or action | Record reason and unassessed risk |
| **`NEEDS_INVESTIGATION`** | Data present yet error source unclear | Owner investigates before concluding |

A **`GRPC_EVALUATED`** job may still contain critical findings. Conversely, `TOOL_UNSUPPORTED` speaks about the tool, neither clearing nor condemning the application.

### 13.5. Traceable Reporting

A record should include:

~~~yaml
# Example redacted CI artifact structure.
grpc_scan_run:
  run_id: "grpc-test-run-008"
  commit: "abc1234"
  schema_digest: "approved-descriptor-hash-reference"
  environment: "authorized-staging"
  grpc_client: "approved-generated-stub-version"
  zap_grpc_addon: "installed-alpha-capability-checked"
  tested_method: "training.invoice.v1.InvoiceService/GetInvoice"
  rpc_type: "unary"
  test_principal: "fixture-user-A"
  baseline: "PASS"
  authorization_negative_case: "PASS"
  transport_status: "HTTP/2 observed"
  grpc_status_evaluated: true
  findings: 0
  limited_conclusion: "no finding in evaluated cases only"
  unexplored:
    - "ExchangeEvents bidi stream"
  secrets_in_report: false
  owner: "invoice-service + AppSec"
~~~

Never put raw certificates, private keys, bearer tokens, or Protobuf bodies containing customer data in artifacts. `findings: 0` **is not** a promise that “the API has zero vulnerabilities”.

## 14. Practice Scenarios and Exercises

### Scenario A — HTTP 200 Yet RPC Denied

ZAP observes HTTP 200 from a gRPC service and marks the request successful. Yet gRPC trailers hold `grpc-status: 7` with zero invoice data.

**Question:** Is there enough evidence to report BOLA exploited?

**Hint:** No. `7` is `PERMISSION_DENIED`; inspect gRPC status/trailers alongside roles and policies. Still, never conclude the whole system prevents BOLA from one test.

### Scenario B — ZAP Has gRPC Add-On Yet Skips Bidi Analysis

ZAP's gRPC add-on decodes a unary request yet misses new messages inside `ExchangeEvents`. The report still claims 100% method coverage.

**Question:** Where is this metric flawed?

**Hint:** **Method presence differs from evaluated test cases.** Mark `PARTIAL_TOOL_COVERAGE` for bidi, use native stubs, and add per-message/stream-termination assertions.

### Scenario C — Reflection Disabled

`grpcurl ... list` returns reflection unsupported. A teammate suggests scanning multiple hosts/ports to find one with reflection.

**Question:** What is the proper response?

**Hint:** Never probe out of scope. Request build-matched `.proto` or protosets from the owner and invoke authorized endpoints/methods; disabled reflection does not mean the API is absent.

### Scenario D — Valid Token, Unauthorized Object

Client B sends valid test credentials to `GetInvoice(INV-A101)`; the service returns full `A101` data despite policy forbidding B.

**Question:** Which control is likely missing?

**Hint:** **BOLA/object-level authorization**. The interceptor likely authenticated B, yet the handler/query failed to bind invoice access to principal/tenant. Halt expansion, record redacted evidence, fix server guards, and add regressions.

### Scenario E — Untrusted Tenant Header

The gateway forwards `tenant-id` metadata; the backend queries directly with it without checking the principal's tenant membership.

**Question:** Can `tenant-id` be trusted as proof of access?

**Hint:** No. Bind tenant to authenticated identity and protect the gateway–backend trust boundary. Scoped code/config reviews normally reveal this without sending unauthorized requests.

### Scenario F — Protobuf Accepts Type-Valid Empty String

`invoice_id` is `string`, and the parser accepts an empty string. The service performs an uncontrolled lookup with that empty value.

**Question:** Why didn't Protobuf prevent this?

**Hint:** Protobuf validates **wire types/schemas**, not business rules. Enforce requiredness, length/format validation, and object permissions; inspect absent/default presence semantics.

### Scenario G — Timeout After Side Effect Occurred

A temporary-receipt creation RPC returns `DEADLINE_EXCEEDED`, yet fixtures show a record was created. The harness auto-retries repeatedly and creates duplicates.

**Question:** Where should fixes apply?

**Hint:** Timeout does not mean rollback. Implement idempotency contracts, bounded retries, and state checks; run tests on synthetic data and restore immediately.

### Scenario H — Stream Emits Events After Revocation

A test user holds a subscription viewing fixture data. Access is revoked, yet the stream delivers events briefly afterward.

**Question:** Should this immediately be filed as a vulnerability?

**Hint:** Check the **reauthorization/propagation delay** policy. If immediate revocation is required yet unauthorized data continues flowing, it is a defect. If policy specifies an evaluated and accepted TTL, conclude accordingly. Never test on real users.

### Scenario I — gRPC-Web Fully Scanned, Native Left Untested

A browser app calls `/invoice.InvoiceService/GetInvoice` via a gRPC-Web proxy. ZAP checks the browser path while other microservices call the service directly over native gRPC.

**Question:** Is backend authz fully covered?

**Hint:** Not yet. Inspect native paths, server interceptors, and workload identities. Proxy/gRPC-Web coverage does not guarantee backend paths share identical enforcement.

### Scenario J — Error Trailers Disclose Data

An RPC fails with `PERMISSION_DENIED`, yet binary error details or `grpc-message` leak internal identifiers and sensitive config strings.

**Question:** Is this still an issue despite the denial code?

**Hint:** Likely **information disclosure**. Review content, origin, and sensitivity, log redacted evidence, and do not dismiss merely because the service denied the action.

### Scenario K — Scanner Yields 0 Findings Due to TLS Failure

ZAP fails to connect because the service enforces mTLS. The pipeline finishes with 0 alerts.

**Question:** What should the quality gate report?

**Hint:** **`TRANSPORT_FAILED / DAST_INCOMPLETE`**, never “API secure”. Supply owner-issued test CAs/client certs or switch to an integration harness; never disable TLS.

### Scenario L — CI Merges Unary and Streaming Into One Ratio

A pipeline logs 4/4 service methods called, yet streaming methods simply opened and canceled immediately without exchanging test messages.

**Question:** Which metrics are more informative?

**Hint:** Separate **method reachable**, **valid baseline**, **security-case execution**, and **stream type/phase coverage**. “Called” does not prove per-message authz and final status were tested.

## 15. Checklist for Assessing gRPC Tooling Support

### Understanding Protocol and Scope

- [ ] ROE and authorized host/service/method inventory documented.
- [ ] Identified native gRPC, gRPC-Web, transcoding, and proxies/meshes if present.
- [ ] Obtained version-matched `.proto`/protosets; reflection used only if authorized.
- [ ] Distinguished unary, server-stream, client-stream, and bidirectional RPCs.
- [ ] Documented auth metadata, TLS/mTLS, workload identity, principal, and tenant policies.
- [ ] Never treated binary Protobuf or unguessable IDs as authorization controls.

### Evaluating Tooling

- [ ] Checked version/status of **ZAP gRPC Support add-on**, never assuming completeness.
- [ ] Tested HTTP/2/Protobuf decode/encode on fixtures.
- [ ] Confirmed tools read gRPC status/trailers accurately, including HTTP 200 + gRPC errors.
- [ ] Verified baselines using `grpcurl` or generated stubs.
- [ ] Classified streaming capabilities by RPC type and message lifecycle.
- [ ] Requested approved schemas instead of probing out-of-scope if descriptors are missing.
- [ ] Prevented tokens/certs/private keys from leaking into proxy history and artifacts.

### Per-Method Security Testing

- [ ] Server-side authentication/authorization verified beyond GUI/gateways.
- [ ] BOLA tested by principal, tenant, object, and operation using A/B fixtures.
- [ ] Method-level and property-level/`FieldMask` permissions verified.
- [ ] Input validation tested across strings, bytes, repeated/maps, enums, presence, and nested messages.
- [ ] Stream subscription/message rights, quotas, deadlines/cancels, and cleanup tested per policy.
- [ ] Retries on side-effecting operations gated by valid idempotency contracts.
- [ ] Server errors/trailers leak no stack traces, tokens, PII, or internal info.
- [ ] Avoided unapproved stress/DoS or destructive actions “to increase coverage”.

### Reporting and CI/CD

- [ ] Commit-pinned schema lint/breaking checks and generated stubs in place.
- [ ] Semgrep/CodeQL review covering right modules and gRPC entry points.
- [ ] Positive/negative integration tests for auth, object access, and validation.
- [ ] DAST reconciled against baselines, schemas, and server traces.
- [ ] Separated FP/FN from **`TOOL_UNSUPPORTED / SCHEMA_MISSING / INFRA_FAILED`**.
- [ ] Coverage measured by planned test cases, RPC types, and trust boundaries.
- [ ] Quality gates prevent “0 findings when untested” from becoming “security pass”.
- [ ] Assigned owners, exception approvals, redacted evidence, and fixture/stream cleanup.

## 16. Technical References

Public resources for verifying concepts; **always verify against your actual tool versions and configs**:

1. [gRPC — Core concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): four RPC types, metadata, lifecycle.
2. [gRPC — Metadata](https://grpc.io/docs/guides/metadata/): headers, trailers, and metadata.
3. [gRPC — Status codes](https://grpc.io/docs/guides/status-codes/): gRPC status semantics.
4. [gRPC — Server reflection](https://grpc.io/docs/guides/reflection/): schema discovery and reflection prerequisites.
5. [ZAP — gRPC Support](https://www.zaproxy.org/docs/desktop/addons/grpc-support/): ZAP-published add-on capabilities and limits.
6. [ZAP — Add-on Marketplace](https://www.zaproxy.org/addons/): version and alpha/beta/release status at time of lookup.
7. [grpcurl — README](https://github.com/fullstorydev/grpcurl): gRPC CLI, reflection, proto/protoset, TLS, and streaming.
8. [grpcui — README](https://github.com/fullstorydev/grpcui): interactive gRPC web UI.

## Key Takeaways

**Evaluating gRPC cannot stop at swapping a REST URL for an RPC path and trusting DAST alert counts.** It requires understanding **HTTP/2, Protobuf, metadata, trailers, and all four RPC types**—especially how HTTP 200 can still wrap gRPC error statuses. ZAP **includes the gRPC Support add-on**, yet its **alpha** maturity and semantic limits require running a **capability proof on fixtures** before relying on it as evidence. For schemas, unary calls, mTLS, or streaming, pick **`grpcurl`, `grpcui`, or generated client stubs/integration harnesses** matching your permissions and contracts; pair with SAST **Semgrep/CodeQL** for source–sink, policy, and config visibility. In CI/CD, report **findings**, **execution quality**, and **coverage by service/method/RPC type** separately; any method untestable cleanly is an **open coverage gap**, never proof of security.
