# SETUP Rejected Due to MIME Type, Version, or Access Policy

When an RSocket client opens a connection, it sends a `SETUP` frame to declare the protocol version, keepalive settings, data and metadata MIME types, and optional setup data/metadata. The server can accept or reject SETUP before the client is allowed to send business interactions. Therefore, errors appearing immediately during `connectTcp(...)` or `connectWebSocket(...)` usually need to be diagnosed at the session establishment boundary rather than treated as an error of an `@MessageMapping` route.

In module `INTEGRATION_REALTIME_RSOCKET`, Spring Boot and `RSocketRequester` help create reactive clients and servers over TCP or WebSocket. This article focuses on three common root causes of SETUP rejection: unsupported or misdeclared MIME types, incompatible protocol versions, and access/authentication policies rejecting setup credentials. It is also important to separate true SETUP errors from codec or authorization errors that only appear after the session has been established.

## 1. What Does SETUP Do Before Business Requests?

SETUP is the first frame used to initialize a logical RSocket connection. It provides the foundational information so both sides know how to exchange payloads within the session:

- **Protocol version:** Major/minor version of the RSocket protocol used by the client.
- **Keepalive settings:** Interval for sending KEEPALIVE frames and maximum lifetime before a peer is expected to respond.
- **Data MIME type:** Default format of payload data, such as JSON, CBOR, or Protobuf.
- **Metadata MIME type:** Default metadata format, such as composite metadata or a specific metadata type.
- **Setup data:** Optional application initialization data.
- **Setup metadata:** Optional initialization metadata, which may contain authentication information or session context according to the contract between both sides.

General sequence:

```text
RSocket client                         RSocket server
     |                                       |
     |------ SETUP ------------------------->|
     |       protocol version                |
     |       data/metadata MIME type         |
     |       keepalive                       |
     |       setup data/metadata             |
     |                                       |
     |                         validate version, MIME,
     |                         metadata, and access policy
     |                                       |
     |<----- SETUP success / rejection ------|
     |                                       |
     |------ request frames after setup ---->|
```

If SETUP is rejected, routes like `devices.status.get` have not been processed yet. If SETUP succeeds but the first request fails decoding or authorization, that belongs to the payload/request handling phase and requires a different diagnostic branch.

## 2. Distinguish Transport, SETUP, and Request Errors

Before changing MIME types or tokens, identify which phase the error occurred in.

| Phase | Common symptoms | Areas to check |
|---|---|---|
| TCP connect | Connection refused, DNS failure, connect timeout | Host/port, firewall, service discovery, server listener. |
| WebSocket handshake | HTTP 404/400/401/403/426, TLS error, no `101 Switching Protocols` | URL/path, WSS certificate, proxy Upgrade, Origin, cookie/handshake policy. |
| RSocket SETUP | Server sends setup/rejection error or closes session right after SETUP | Protocol version, MIME type, setup metadata/data, authentication, and access policy. |
| First request | SETUP succeeded; request fails decode, route, or authorization | Codec, payload MIME, route metadata, request-level security. |
| Active stream | Some items received, then stream errors/closes | Application error, timeout, cancellation, connection loss, or backpressure. |

Do not assume every `connect...()` failure is caused by SETUP. For example, `connectWebSocket(...)` can fail before any RSocket frame is sent because a proxy does not support Upgrade or the TLS certificate is invalid.

## 3. Read SETUP Error Codes Correctly

The RSocket protocol distinguishes connection-level errors from per-stream errors. Connection-level error codes related to session setup include:

| Protocol error code | Name | General meaning |
|---|---|---|
| `0x00000001` | `INVALID_SETUP` | SETUP is invalid according to protocol structure or constraints. |
| `0x00000002` | `UNSUPPORTED_SETUP` | Server does not support part of the requested SETUP configuration. |
| `0x00000003` | `REJECTED_SETUP` | Server actively rejects session establishment. |
| `0x00000004` | `REJECTED_RESUME` | Server rejects a Resume request; this is not a normal new SETUP error. |

Exact codes and how libraries map them to exceptions can vary by implementation/version. When diagnosing, record the error code, error type, and phase where it occurred. Do not rely solely on the exception message string.

Some errors such as application authorization may be surfaced as an application error on a request after SETUP succeeds, rather than `REJECTED_SETUP`. If the client receives an error from a route after the connection is already working, check request-level authentication/authorization before changing the protocol version.

## 4. MIME Type: Distinguish Data and Metadata

One of the most common configuration errors is client and server disagreeing on MIME types or lacking the corresponding codecs. Distinguish two fields in SETUP:

| Field | Role | Examples |
|---|---|---|
| Data MIME type | How payload data is encoded/decoded | `application/json`, `application/cbor`, `application/x-protobuf` |
| Metadata MIME type | How the metadata section is interpreted | `message/x.rsocket.composite-metadata.v0` or an appropriate metadata MIME type |

The data MIME type is not the routing metadata MIME type. When using composite metadata, the composite container can hold multiple entries with separate MIME types, such as routing metadata or authentication metadata. Do not change the data MIME type to the routing MIME type just because requests need routing.

### 4.1. Signs of Incompatible MIME Types

- Server immediately rejects SETUP because the declared MIME type is not on the supported list.
- SETUP succeeds, but the first request fails decoding because the server has no decoder for the data MIME type.
- Route or authentication metadata is unreadable because the metadata MIME type/container is wrong.
- Server treats metadata as an opaque blob while the application expects composite metadata.
- Client sends Protobuf while the server attempts to decode JSON, or vice versa.
- MIME string has a typo, casing mismatch per implementation conventions, or differs from the MIME type registered by the codec.

Key point: not every codec mismatch causes a SETUP rejection. SETUP may only advertise the MIME type; depending on the server/acceptor and policy, support checking may happen at setup time or only when decoding the first request. Use the failure timing and server logs to pinpoint the exact cause.

### 4.2. Example of Consistent JSON Configuration

A Spring client can declare the data MIME type explicitly:

```java
RSocketRequester.Builder builder = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON);

Mono<RSocketRequester> requesterMono = builder
    .connectTcp("rsocket-service", 7000);
```

The server must have a matching JSON encoder/decoder in `RSocketStrategies`. In Spring Boot, default codecs may be auto-configured based on the classpath; if customizing strategies, ensure Jackson JSON encoder/decoder are registered on both sides.

Illustrative strategies configuration:

```java
RSocketStrategies strategies = RSocketStrategies.builder()
    .encoders(encoders -> encoders.add(new Jackson2JsonEncoder()))
    .decoders(decoders -> decoders.add(new Jackson2JsonDecoder()))
    .build();
```

Package/class names and default settings must match the Spring Framework version in the project. Do not arbitrarily add duplicate codecs if Spring Boot has already registered them.

### 4.3. CBOR or Protobuf Examples

If the client uses CBOR, both sides must agree on `application/cbor` and register a CBOR encoder/decoder. If using Protobuf, both sides must agree on the Protobuf MIME type and schema-compatible generated messages.

```java
MimeType cborMime = MimeTypeUtils.parseMimeType("application/cbor");

RSocketRequester.Builder cborBuilder = RSocketRequester.builder()
    .dataMimeType(cborMime);
```

```java
MimeType protobufMime =
    MimeTypeUtils.parseMimeType("application/x-protobuf");

RSocketRequester.Builder protobufBuilder = RSocketRequester.builder()
    .dataMimeType(protobufMime);
```

The two snippets above only configure the MIME type. They do not register codecs automatically. Add the corresponding encoder/decoder to `RSocketStrategies` on both client and server, then verify the generated classes/schemas or object models in use.

### 4.4. Composite Metadata and Routing

If the application uses routing metadata alongside authentication metadata in a payload, both sides must agree on the metadata container. A common setup is the composite metadata MIME type:

```java
MimeType compositeMetadata = MimeTypeUtils.parseMimeType(
    "message/x.rsocket.composite-metadata.v0");

RSocketRequester.Builder builder = RSocketRequester.builder()
    .metadataMimeType(compositeMetadata);
```

Routing metadata is an entry inside composite metadata, not the data MIME type. If the client sends raw routing metadata while the server expects composite metadata, the server may fail to read the route or metadata entries. Verify the encoding/decoding behavior of the client and server libraries in use.

## 5. Protocol Version Is Not Application Schema Version

SETUP carries the RSocket protocol version. Distinguish at least three kinds of versions:

| Version | Examples | Impact |
|---|---|---|
| RSocket protocol version | Major/minor in SETUP | Determines whether both implementations understand framing/connection semantics. |
| Library version | Version of `rsocket-core`, Spring Framework, RSocket JS | Determines APIs and protocol/feature implementation capabilities. |
| Application schema/API version | `telemetry.v1`, Protobuf schema, or DTO version | Determines how business payloads are interpreted after connecting. |

You cannot fix a protocol version mismatch by renaming a route or bumping a DTO version. Conversely, if SETUP succeeds but Protobuf decoding fails due to incompatible fields/schema, that is not necessarily a protocol version mismatch.

### 5.1. When Major/Minor Protocol Versions Are Incompatible

If client and server do not share a compatible protocol version per implementation rules, the server may reject SETUP or close the connection. Check:

- The actual running versions of RSocket client and server, not just versions declared in source.
- Whether `rsocket-core`, transport, and Spring integration dependencies are aligned compatibly.
- Whether a JS client uses a protocol version/feature set supported by the server.
- Whether the server was recently upgraded or rolled back around the time of the failure.
- Whether a proxy/gateway terminates or translates the protocol in between.

Do not force a protocol version by manually editing frames or arbitrarily downgrading versions. Align libraries to a compatible release set, then run client-server tests before deploying.

### 5.2. Library Mismatch and Dependency Conflicts

An application may compile cleanly while the runtime classpath contains incompatible versions of RSocket/Reactor due to transitive dependencies. Symptoms can include startup failures, `NoSuchMethodError`, `ClassNotFoundException`, codec errors, or different handshake behavior between local and production environments.

Inspect the dependency tree using the project's build tool as a separate diagnostic step; confirm that Spring Framework, Spring Boot, RSocket Java, Reactor, and transport modules belong to a supported set of versions. Do not arbitrarily mix a new `rsocket-core` with older transport or Spring integration artifacts.

## 6. SETUP Rejected by Authentication or Access Policy

The server may require the client to authenticate immediately when opening a logical connection. In that case, credentials can be sent in SETUP metadata according to the application's security contract. Common causes include:

- Missing authentication metadata in SETUP.
- Wrong authentication metadata MIME type or unsupported by the server decoder.
- Expired token, wrong issuer/audience, invalid signature, or wrong tenant.
- Server requires one authentication scheme while the client sends another.
- Valid principal, but not permitted to open this session/transport type.
- Policy rejects the client by tenant, network, Origin, or account status.
- Clock skew between client and server causes the token to be not yet valid or already expired during time checks.

### 6.1. Authentication at SETUP vs. Per-Request Authentication

The two approaches check credentials at different times:

| Authentication mode | Timing | Typical failure |
|---|---|---|
| Connection-level authentication | During SETUP or upon session creation | Connection is rejected before any business request. |
| Request-level authentication | Metadata of each request after SETUP | Connection opens successfully; specific requests are rejected. |

If the server requires connection-level auth, the client must send credentials in the right place and MIME type during SETUP. If auth is designed per request, do not assume a SETUP rejection is caused by the first request's token.

Conceptual example with Spring requester:

```java
MimeType authenticationMime = MimeTypeUtils.parseMimeType(
    "message/x.rsocket.authentication.v0");

RSocketRequester.Builder builder = RSocketRequester.builder()
    .setupMetadata(authenticationMetadata, authenticationMime);
```

`authenticationMetadata` is an object supported by the corresponding encoder, such as bearer-token metadata per the system contract. The snippet contains no real token. The server needs a matching decoder/converter and authentication handler registered. When using composite metadata, the authentication entry must be encoded properly inside the composite container.

Do not send passwords/tokens in plaintext setup data or in routes. Use formatted authentication metadata per the mutual security mechanism and transmit only over a TLS-protected transport.

### 6.2. Access Policy Is Not Always a SETUP Error

Some policies apply at the connection level, while others only apply when the client invokes a route. For example:

- Blocking a client by identity or tenant at SETUP time: can result in setup rejection.
- Allowing connection but blocking `admin.device.shutdown`: SETUP succeeds, request to that route receives access denied.
- Invalid WebSocket Origin: proxy/server may reject the HTTP handshake before RSocket SETUP is sent.
- Token in SETUP was valid but expires mid-session: later requests may be rejected if the server re-validates tokens/credentials per policy.

Identify which policy layer is rejecting: HTTP handshake, RSocket SETUP, request authentication, or route authorization. Fixing the wrong layer will not resolve the issue and can unintentionally weaken security.

## 7. Ordered Diagnostic Procedure

Follow these steps to isolate the error without changing multiple settings at once.

### Step 1: Confirm the Transport Connected

- For TCP, check DNS, host, port, firewall, and server listener.
- For WebSocket, check URL/path, TLS certificate, proxy Upgrade, and HTTP status.
- Verify the client actually sends RSocket SETUP after the transport opens.

If there is no transport connection yet, do not investigate codecs or routes yet.

### Step 2: Record the SETUP Error Code and Timing

- Capture the exception type, error code, and timestamp when the client receives the failure.
- Correlate server logs using the same correlation/connection ID.
- Distinguish `INVALID_SETUP`, `UNSUPPORTED_SETUP`, `REJECTED_SETUP` from application errors on requests.
- Do not log raw SETUP metadata or tokens while troubleshooting.

### Step 3: Compare Protocol Versions and Libraries

- Identify the protocol version actually used by client and server.
- Inspect the runtime dependency set and transport modules.
- Confirm both sides support the required protocol/features.
- If recently deployed, check which nodes are running old vs. new versions.

### Step 4: Compare Data MIME Types

- Record the MIME type declared by the client in SETUP.
- Check whether the server has a matching encoder/decoder.
- Confirm JSON/CBOR/Protobuf are configured identically.
- Check whether the failure occurs at SETUP or only when decoding the first payload.

### Step 5: Compare Metadata MIME Types and Entries

- Determine whether the client sends composite metadata or single metadata.
- Verify the server supports the right container and per-entry MIME types.
- Verify routing/authentication entries are encoded correctly.
- Do not confuse route metadata with data MIME type.

### Step 6: Check Authentication/Access Policy

- Confirm credentials are sent in the expected location.
- Check authentication scheme, issuer, audience, expiry, and clock skew.
- Check tenant/principal and connection-opening policies.
- For WebSocket, check Origin at the HTTP handshake separately.
- Distinguish SETUP authentication from per-route authorization.

### Step 7: Minimal Reproduction Test

Create a test client using the known transport and MIME types, without custom metadata if the server permits anonymous setup. If the minimal client connects, add one setting at a time: data MIME, metadata MIME, authentication metadata, then setup data. Whichever step triggers the failure isolates the root cause.

Do not disable authentication in production just to test. Use a test environment or a controlled test endpoint with an explicit policy.

## 8. Symptom and Resolution Matrix

| Symptom | Possible cause | How to verify | Resolution |
|---|---|---|---|
| SETUP fails with `UNSUPPORTED_SETUP` | Unsupported protocol/MIME/feature | Read error code and SETUP config on both sides | Choose a supported protocol/MIME; align libraries. |
| SETUP fails with `INVALID_SETUP` | Malformed SETUP frame/config or invalid metadata | Check version, fields, and metadata encoding | Fix structure/encoding per protocol and implementation. |
| SETUP fails with `REJECTED_SETUP` | Server policy or authentication rejected it | Inspect sanitized server-side rejection reason | Send valid auth metadata or adjust policy per security requirements. |
| SETUP succeeds, first request fails decode | Codec or data MIME mismatch | Inspect decoder exception and actual MIME type | Register matching codecs on both client and server. |
| Route not found | Wrong routing metadata or handler mapping mismatch | Check route entry and `@MessageMapping` | Fix composite/routing metadata or route. |
| WebSocket gets 401/403 before SETUP | Cookie, Origin, or HTTP auth policy | Check secret-filtered access logs and proxy policy | Fix handshake auth/Origin per contract. |
| WebSocket does not receive 101 | Proxy Upgrade/path/TLS | Inspect handshake response | Fix reverse proxy, path, or certificate. |
| Only some nodes reject SETUP | Nodes running different versions/configs | Compare deployment/config per node | Synchronize versions, MIME codecs, and access policies. |
| Token valid, yet SETUP rejected | Wrong auth MIME/decoder, issuer/audience, or clock | Check safe auth failure code and clock | Fix metadata encoding or validation config. |
| Connection opens, yet route gets 403 | Request-level authorization | Check principal, authorities, and route policy | Grant appropriate permissions or fix security mapping. |

## 9. Safe Logging and Observability

Diagnosing SETUP requires enough logging to distinguish errors without leaking credentials. You can record:

- Transport: `tcp` or `websocket`.
- Endpoint with sensitive query strings stripped.
- Normalized protocol version.
- Data MIME type and metadata MIME type.
- SETUP error code and exception class.
- Authentication scheme or normalized reason code, without logging tokens.
- Client/app version and server node.
- Correlation ID/connection ID without secrets.

Do not log:

- Bearer tokens, passwords, API keys, cookies, or refresh tokens.
- Raw SETUP metadata or composite metadata.
- Raw setup data if it can contain PII or secrets.
- Unchecked full exception message/cause chains.

If you need DEBUG/wiretap logging to inspect frames, use it only in a test environment with dummy credentials. Disable payload-level logging after investigating. In production, rely on error codes, allowlisted metadata, and sanitized server logs.

## 10. Example Analysis of a Specific Failure

Suppose a client succeeds at TCP connect but receives `REJECTED_SETUP`. Both sides declare JSON for data. The server logs a normalized code `AUTHENTICATION_FAILED`.

Investigation flow:

1. TCP connect succeeded, so host/port and listener are working.
2. SETUP was read by the server, so this is not a transport error.
3. Data MIME types match; there is no evidence of a codec causing rejection.
4. The server rejection code indicates the authentication policy rejected it.
5. Check whether the client sends authentication metadata in SETUP.
6. Verify the metadata MIME type is an authentication entry supported by the server decoder; if composite metadata is required, confirm the entry is inside the composite container.
7. Check issuer, audience, expiry, signature, and clock skew via safe error codes; do not print tokens to logs.
8. Re-run in a test environment with valid and invalid mock tokens to confirm behavior.

If replacing the token still fails, inspect the encoder/decoder and MIME type of the authentication metadata. If the server actually requires authentication per request instead, do not force credentials into SETUP; inspect the request-level security contract.

## 11. Pre-Release Client/Server Checklist

- Client and server use compatible protocol versions and libraries.
- Data MIME type is declared consistently and matching codecs exist on both sides.
- Metadata MIME type matches the single or composite metadata in use.
- Routing/authentication entries have dedicated MIME types matching the contract.
- SETUP data/metadata do not contain malformed fields or exceed limits.
- SETUP authentication and per-request authentication are clearly separated.
- Origin/HTTP handshake policy is verified separately from RSocket SETUP when using WebSocket.
- Error codes and server logs clearly distinguish `INVALID_SETUP`, `UNSUPPORTED_SETUP`, and `REJECTED_SETUP`.
- Raw tokens, cookies, metadata, and sensitive payloads are never logged.
- Integration tests cover MIME mismatch, protocol mismatch, missing/invalid auth metadata, and route-level denial.
- Multi-node deployments run uniform configuration and dependencies.

## 12. Conclusion

SETUP initializes the logical RSocket connection, where the client advertises the protocol version, keepalive settings, and default MIME types for data and metadata. When rejected, first verify the transport connected, then read the error code and compare both sides' configurations. A MIME mismatch may be rejected immediately at SETUP or only surface when decoding the first request; protocol version differs from library version and application schema version. Authentication may be checked at SETUP or per request, while Origin is usually checked during the WebSocket handshake. Classifying the failing layer, using compatible MIME types/codecs, aligning dependencies, and verifying access policies resolve failures without weakening security or guessing configuration changes.
