# RPC, Message Encoding, and Compatibility Across Protocol Changes

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect knowledge of processes, networking, operating systems, and distributed systems to explain how components exchange data and maintain reliability. In the **Application Protocols** chapter, this lesson focuses on Remote Procedure Calls (RPC), how messages are represented on the wire, and how communication contracts evolve without breaking running service versions.

RPC allows one program to ask another program to execute an operation across a network using an interface resembling a local function call. This familiarity makes it convenient for developers, yet an RPC call is subject to latency, dropped connections, server failures, timeouts, and version mismatches. Protocol design must address those conditions explicitly rather than assuming remote calls always complete like in-process function calls.

## 1. What is RPC and what steps does a call go through?

**RPC (Remote Procedure Call)** is a mechanism enabling a client to invoke a procedure or operation on a server via a communication protocol. The client calls a local proxy or stub. That component packages the method name and arguments into a message, sends it across the network, and receives the response to return the result to the caller.

A typical RPC round trip involves these steps:

1. The client invokes a method on the stub or client library.
2. A serializer converts arguments into a transmittable byte representation.
3. The transport layer sends the message to the server. The protocol must specify message framing, such as a length prefix or delimiter.
4. The server receives the bytes, identifies the method, decodes arguments, and validates inputs.
5. The server executes business logic, possibly accessing a database or downstream service.
6. The server encodes the result or error into a response and sends it back to the client.
7. The client decodes the response and returns the result to the caller.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy / Stub
    participant N as Network
    participant S as RPC Server
    participant A as Application / Data
    C->>P: Call method with arguments
    P->>P: Serialize request
    P->>N: Send message
    N->>S: Deliver request
    S->>S: Decode and validate
    S->>A: Execute operation
    A-->>S: Result or error
    S->>S: Serialize response
    S->>N: Send reply
    N->>P: Deliver response
    P->>P: Decode response
    P-->>C: Return result or error
~~~

In real systems, steps can be optimized or combined. For instance, clients and servers may use long-lived connections, multiplex multiple RPCs on one connection, or stream payloads. Still, the core responsibilities remain: identifying the method, encoding data, framing messages, transporting bytes, validating inputs, and representing outcomes.

### Components of an RPC contract

An RPC contract typically specifies:

- **Service and method names:** operations offered by the server, e.g., `GetOrder` or `CreatePayment`.
- **Request:** fields the client must send, data types, and field semantics.
- **Response:** data returned when the operation succeeds.
- **Errors:** stable error codes and supplementary details clients may rely upon.
- **Operational rules:** deadlines, size limits, authentication, authorization, retries, and idempotency.
- **Versioning and compatibility rules:** how clients and servers on different versions still understand messages.

The contract forms the boundary between independently developed and deployed components. If a client relies on internal server details rather than the public contract, implementation changes can silently break integrations.

## 2. How does RPC differ from a local function call?

A local function call normally passes arguments within the same process address space and returns results through memory. RPC must cross a process or machine boundary, introducing failure modes local calls do not encounter in the same way.

| Aspect | Local function call | RPC |
|---|---|---|
| Latency | Usually extremely low | Adds serialization, network, queuing, and server processing time |
| Memory | Can pass in-process references | Normally passes encoded copies of data |
| Failures | Program bugs or in-process exceptions | Adds timeouts, dropped connections, server crashes, and lost replies |
| Outcome | Function returns or throws inside process | Client may not know whether the server executed the action |
| Versioning | Components are usually built and deployed together | Client and server may run different versions |
| Security | Can rely on process isolation and local permissions | Requires authentication, authorization, and transport security |

A critical case is **indeterminate outcomes for the client**. The client sends a create-order request. The server saves the order, then the connection drops before the reply reaches the client. The client hits a timeout and cannot tell whether the operation succeeded. Retrying blindly could create a duplicate order.

Therefore, a timeout never proves the server did not run the operation. Clients must design retries around operation semantics, request IDs, and duplicate detection.

## 3. Message encoding: serialization and framing

To transmit an RPC call, both ends must agree on data representation. Converting an in-memory object into a byte sequence is called **serialization** (or encoding). The reverse is **deserialization** (or decoding).

For example, a logical object might contain:

- `order_id`: order identifier string.
- `customer_id`: customer identifier string.
- `total`: total amount.
- `currency`: currency code.
- `items`: product list.

The serializer turns these fields into bytes according to a specific format. The server must apply matching rules to decode them.

### Serialization alone is not enough to delimit messages

A TCP stream is an ordered byte stream that does not preserve individual write boundaries. One `send` on the client may arrive across multiple `recv` calls; conversely, multiple sends may be read together. Thus, an RPC over TCP must define **framing** (how message boundaries are marked).

Common framing methods:

| Framing method | How it works | Pros and limits |
|---|---|---|
| Fixed length | Every message has a known byte size | Simple when all messages match size; wasteful or rigid for variable data |
| Length prefix | Header specifies the payload byte count | Easy to read variable-sized messages; must cap length against over-allocation |
| Delimiter | Ends messages with a reserved byte/sequence | Convenient for text; requires escaping if payloads contain delimiters |
| Protocol-level framing | Protocol headers and rules define frames | Supports multiple frame types, multiplexing, or streaming; more complex |

For example, a length-prefixed protocol can put payload length in a 4-byte header in network byte order (big-endian), followed immediately by the payload:

~~~text
+----------------------+------------------------------+
| Payload length (4 B) | Payload (N bytes)            |
+----------------------+------------------------------+
~~~

If the header encodes 42, the receiver reads the next 42 bytes to extract one message. Implementations must clarify whether the header length includes itself, byte order, maximum size limits, and behavior on invalid headers. Never trust an arbitrary length from the network to allocate unbounded memory.

### Common serialization formats

**JSON** is a human-readable text format widely used in HTTP APIs. Example:

~~~json
{
  "order_id": "ORD-1042",
  "customer_id": "CUS-81",
  "total": 125000,
  "currency": "VND"
}
~~~

JSON is easy to debug and broadly supported across languages. In exchange, repeating field names and text encoding enlarge payloads compared to binary formats; numeric types, nulls, missing fields, and coercion rules must also be specified clearly.

**Protocol Buffers (Protobuf)** is a schema-driven binary format. Each field is assigned a field number in the schema. Wire messages omit repeating field names like JSON, yielding compact encoding and well-defined schema evolution rules.

~~~proto
syntax = "proto3";

message OrderRequest {
  string order_id = 1;
  string customer_id = 2;
  int64 total_minor_units = 3;
  string currency = 4;
}

message OrderResponse {
  string order_id = 1;
  bool accepted = 2;
}
~~~

In the example above, `total_minor_units` expresses money in the currency's smallest unit, such as dong for VND or cents for USD. Using integer minor units avoids floating-point rounding errors.

Other formats like Avro, MessagePack, or CBOR are also used. Choice depends on human readability, payload size, encoding/decoding speed, schema management, and compatibility needs. No single format solves every protocol concern on its own.

### Serialization and schema are related responsibilities

A serializer defines how values become bytes. A schema defines fields, data types, semantics, and interpretation rules. Two versions might parse the exact same bytes yet disagree on field meaning. Hence, compatibility is not merely parsing without error; both sides must agree on semantics.

For example, if a `timeout` field originally meant milliseconds and a new version interprets it as seconds, messages still deserialize cleanly while behavior shifts by a factor of a thousand. Changing units or semantics is a breaking contract change.

## 4. Common RPC protocols

Different RPC systems use different protocols and formats:

| Technology | Common characteristics | Use cases |
|---|---|---|
| JSON-RPC | Request/response convention using JSON; specifies method, params, request ID, and error | Simple integrations, tooling, and services favoring readable messages |
| gRPC | RPC over HTTP/2, commonly using Protobuf, supporting unary and streaming | Service-to-service communication, strict schema contracts, polyglot clients |
| XML-RPC | RPC using XML to represent requests and responses | Legacy systems or integrations needing XML-RPC compatibility |
| REST/HTTP APIs | Organizes resources and actions over HTTP; not strictly RPC in the narrow sense | Public APIs, web integrations, resource-oriented services |

gRPC supports multiple interaction patterns:

- **Unary RPC:** one request and one response.
- **Server streaming:** one request, server emits a stream of messages.
- **Client streaming:** client sends a stream of messages, server returns one response.
- **Bidirectional streaming:** both sides send multiple messages over the same stream.

Streaming fits event feeds, large payloads, or continuous updates. However, it requires rules for ordering, backpressure, cancellation, timeouts, and disconnect handling. Never treat streaming as unrelated individual RPCs without tracking stream state.

## 5. RPC errors, timeouts, retries, and idempotency

Protocols should distinguish business errors from communication errors.

- **Business errors:** valid protocol requests that cannot succeed semantically, e.g., order ID not found or insufficient balance.
- **Authentication or authorization errors:** client lacks identity or permission for the method/resource.
- **Input validation errors:** missing required fields, wrong types, or out-of-range values.
- **Operational errors:** server overload, unavailable downstream dependency, or internal failure.
- **Transport/communication errors:** timeouts, connection resets, DNS failures, or lost replies.

A strong contract supplies stable error codes and structured details so clients can decide whether to retry. Never force clients to parse free-form error text to drive control flow.

### Timeouts and deadlines

A **timeout** bounds how long a client waits for an operation. A **deadline** is an absolute timestamp by which the operation must complete. Deadlines can be propagated from clients through intermediate services so work stops instead of wasting resources after the caller has given up.

When a call fans out across services, each service should honor the remaining deadline budget. Otherwise, service A could wait longer on service B than the client permits, causing wasted work and resource pileups.

Tune timeouts around operation characteristics, typical latency, tail latency, and UX requirements. Overly short timeouts trigger needless retries; overly long timeouts hold resources hostage during outages.

### Retrying does not guarantee exactly-once execution

When a client times out, at least two possibilities exist:

1. The server never received or executed the operation.
2. The server executed the operation, then the reply was lost.

Therefore, retrying a write operation can duplicate side effects. Automatically retry only when method policy allows and duplicate protection exists.

At the application level, distinguish two common goals. **At-most-once** avoids duplicate execution but may drop operations if requests fail to arrive. **At-least-once** keeps retrying until an acknowledgment arrives or limits expire, meaning an operation may run multiple times unless deduplicated. Neither TCP nor receiving an HTTP/RPC response guarantees a business effect occurs exactly once. Achieving effective exactly-once semantics typically combines unique request IDs, durable deduplication state updated atomically with business state, and dedicated coordination when external systems are involved.

**Idempotency** means executing an operation once or repeating it multiple times yields the same intended final system state within defined conditions. For example, `SetUserStatus(user_id, "active")` can be idempotent since it sets the target status to active. Conversely, `IncrementBalance(100)` is not idempotent if each call adds 100.

A standard safeguard for writes is an **idempotency key**:

- The client generates a unique key for a business intent, e.g., `request_id`.
- The client sends the exact same key on every retry.
- The server persists the key alongside the outcome in durable storage.
- Upon seeing the same key again, the server returns the stored result or in-progress status instead of re-executing side effects.

Idempotency keys need scoping, retention lifetimes, payload matching, and rules when the same key arrives with a different payload. Storing keys purely in server RAM fails if servers restart or requests land on another instance.

### Backoff and retry limits

If many clients retry immediately against an overloaded server, traffic surges and deepens the outage. **Exponential backoff** increases delays between retries, usually paired with jitter to spread retry spikes across time.

For instance, a client might wait roughly 100 ms, 200 ms, 400 ms, capped at a maximum delay with finite attempts. Actual policies depend on remaining deadline, error type, system load, and retry safety.

Do not retry every error:

- Invalid inputs or permission denials will not resolve on retry.
- Overload errors may allow retrying after a delay.
- Connection failures leave indeterminate outcomes; writes need idempotency or status lookup.
- Once deadlines expire, further retries merely add load.

## 6. Compatibility when changing protocols

Services rarely upgrade every client and server simultaneously. During rollouts, old and new versions run side by side. **Protocol compatibility** is the ability of different versions to exchange and accurately interpret data under the contract.

Two compatibility directions are commonly discussed:

- **Backward compatibility:** newer readers/servers can understand messages produced by older writers/clients.
- **Forward compatibility:** older readers/servers can handle messages containing new fields or features produced by newer writers/clients, within format rules.

Exact terminology occasionally shifts across ecosystems depending on writer/reader perspective. When evaluating a change, specify which version sends and which receives rather than saying "compatible" vaguely.

### Changes that usually preserve compatibility

These changes generally preserve compatibility when schemas and implementations obey format rules:

- Adding a new optional field with a default or safe missing-value handling.
- Adding a new method that old clients do not call.
- Adding an enum value if old readers handle unknown values gracefully.
- Adding optional metadata that old receivers can safely ignore.

For example, a new version adds `delivery_note` to an order request. Old clients omit it; new servers supply a default when absent. When new clients send it to old servers, success depends on whether old servers ignore unknown fields or reject them. Always verify exact parser and protocol behavior.

### Changes that easily break compatibility

High-risk breaking changes include:

- Removing fields still used by clients or servers.
- Changing a field's data type, unit, or semantics.
- Renaming methods or changing how error codes are interpreted.
- Making an optional field required without defaults or migration steps.
- Reordering or changing argument meanings in positional protocols.
- Narrowing valid value ranges so previously valid inputs fail.
- Altering the meaning of existing enum values or status codes.

A change can preserve wire serialization while breaking semantics. For instance, switching an `amount` field from single currency units to thousands without renaming or versioning still parses as an integer while silently corrupting calculations.

### Schema evolution rules in Protobuf

Protobuf identifies fields in wire format by field number. When evolving messages:

- Never change the field number of a published field.
- Never reuse the field number of a deleted field.
- Mark deleted field numbers and names as `reserved` to prevent accidental reuse.
- Prefer adding new fields with unused field numbers.
- Pick wire-compatible types with matching semantics; changing types is not always safe.
- Readers must handle unknown fields and unknown enum values appropriately for their language, runtime, and library version.

For example, if removing `customer_id` at field number 2, never assign number 2 to `region` later:

~~~proto
syntax = "proto3";

message OrderRequest {
  string order_id = 1;

  reserved 2;
  reserved "customer_id";

  int64 total_minor_units = 3;
  string currency = 4;
  string delivery_note = 5;
}
~~~

Reserving deleted numbers prevents old messages from decoding into completely wrong fields in newer versions.

### Missing fields, null, and default values

Formats do not handle absent fields identically. In JSON, an omitted field, an explicit `null`, and a default value can carry distinct meanings per schema and app logic. In Protobuf, presence semantics depend on syntax, field type, and runtime version; for certain scalar fields in proto3, defaults may be indistinguishable from omitted fields unless explicit presence is enabled.

If business logic distinguishes "leave unchanged," "clear value," and "set to empty," express those three states explicitly in the contract. Never assume every language or serializer distinguishes them alike.

### Enums and unknown values

When adding a new enum value, old clients may receive a value they do not recognize. Resilient designs define handling—such as preserving the numeric value, mapping to `UNKNOWN`, or failing with a diagnostic error. Never assume an unknown value can safely default to a valid business state.

For safety-critical or financial states, a reader encountering an unknown state should halt processing rather than guess. Fallback rules must reflect business risk.

## 7. Rolling out new versions without service disruption

Schema compatibility goes hand in hand with rollout ordering. An **expand and contract** workflow is commonly used when upgrading multi-version systems:

1. **Expand:** deploy servers supporting both old and new formats without requiring old clients to send new fields.
2. **Migrate:** roll out new clients or shift traffic gradually to use the new field/method while monitoring errors and live payloads.
3. **Observe:** confirm no old clients still depend on the soon-to-be-removed field or method.
4. **Contract:** only after removing all legacy dependencies, delete old fields or code paths in a subsequent release.

~~~mermaid
flowchart TD
    A["Contract version N active"] --> B["Expand: server supports N and N+1"]
    B --> C["Roll out N+1 clients in waves"]
    C --> D["Monitor errors and old field usage"]
    D --> E{"Any clients still on old contract?"}
    E -->|Yes| D
    E -->|No| F["Contract: remove legacy paths in next release"]
    F --> G["New contract stabilized"]
~~~

During rollouts, test the key version combinations:

| Client | Server | Question to verify |
|---|---|---|
| Old | Old | Does existing behavior keep working? |
| Old | New | Does the new server process old requests and reply in a way old clients understand? |
| New | Old | Does the new client send fields or call methods the old server rejects? |
| New | New | Does the new contract work properly and preserve intended semantics? |

If new clients cannot talk to old servers, coordinate upgrade order or use version negotiation/capability detection. Never let clients emit new features before target servers support them.

### API-level versioning

Common versioning approaches:

- **URL versioning:** e.g., `/v1/orders` and `/v2/orders`. Clear and easy to route, though it can create multiple API branches to maintain.
- **Header or metadata versioning:** shares an endpoint while selecting the contract per request.
- **Compatible schema evolution:** keeps one endpoint and extends fields without breaking old clients.
- **Capability negotiation:** client and server exchange supported capabilities to pick common features.

Versioning does not replace compatible design. Creating `/v2` separates contracts, yet teams still need traffic migration plans, legacy support windows, and controlled deprecation.

## 8. Security and reliability of RPC messages

Network messages must be treated as untrusted input, even on internal service-to-service connections.

An RPC server should:

- Authenticate client identity and authorize each method or resource access.
- Protect data in transit with TLS or equivalent environment-appropriate security.
- Limit request size, nesting depth, list element counts, and decoding time.
- Validate types, value ranges, required fields, and cross-field invariants before acting.
- Never deserialize arbitrary untrusted objects via mechanisms capable of code execution.
- Keep tokens, credentials, and sensitive personal data out of logs.
- Propagate correlation IDs or trace context across services for log linking, without treating IDs as authentication proof.

Size limits are especially crucial with length prefixes. If a client declares a gigabyte-sized payload, the server must never allocate that memory solely from the header value. Enforce bounds before reading or allocating, optionally scoped by method or client identity.

For write RPCs, authorize before executing, enforce transactions, and persist request IDs to support investigation, deduplication, and recovery.

## 9. Designing evolvable RPC contracts

Durable contracts generally follow these principles:

- **Use stable semantic names:** name methods and fields after intent rather than implementation details.
- **Specify types, units, and ranges explicitly:** e.g., durations in milliseconds, money in minor units, explicit ID formats.
- **Distinguish required vs. optional fields:** define behavior for missing, null, and default values.
- **Design errors as part of the contract:** use stable error codes separating retryable from non-retryable failures.
- **Enforce resource bounds:** request/response sizes, item counts, processing deadlines, and concurrency limits.
- **Make retries safe:** declare which operations are idempotent and which require idempotency keys.
- **Prefer compatible extensions:** add fields with defaults, preserve field numbers, and never reuse deleted tags.
- **Test mixed-version pairs:** test old-client/new-server and new-client/old-server before rollout.
- **Track contract usage:** measure active clients, versions, fields, and methods before deprecation.

Evaluate protocol changes across three layers: can bytes decode, does the schema interpret fields accurately, and does business meaning stay intact? All three must hold for two versions to be genuinely compatible.

RPC offers a convenient interface for cross-process and cross-service communication. Serialization and framing align how peers exchange bytes; schemas define data meaning; deadlines, retries, and idempotency handle network uncertainty; and schema evolution with phased rollouts lets services evolve over time without breaking communication.
