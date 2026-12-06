# Protocol Version and Handling Incompatible Setup

When a client opens a transport connection to an RSocket server, the client sends a `SETUP` frame to declare the protocol version and connection parameters it wants to use. The server inspects this information and decides whether to accept or reject the setup. If the version or parameters are incompatible, the server returns a connection-scoped `ERROR` frame and closes the connection.

RSocket does not perform a multi-round negotiation process for both sides to discover a common version. The client sends the version supported by its implementation; the server decides whether it can serve that version. Therefore, managing client/server library versions and compatibility testing are essential parts of upgrading a realtime system.

## Learning Objectives

After this lesson, learners can:

- Locate the major version and minor version in the `SETUP` frame.
- Explain how RSocket specifies compatibility between versions.
- Distinguish `INVALID_SETUP`, `UNSUPPORTED_SETUP`, and `REJECTED_SETUP` errors.
- Describe the sequences for successful setup, rejected setup, and LEASE usage.
- Distinguish protocol version errors from transport, MIME type, or setup parameter errors.
- Plan client/server upgrades and handle setup errors in Java/Spring Boot.

## 1. Why Must SETUP Carry the Protocol Version?

Transports like TCP or WebSocket only provide a data-transfer channel. Once the channel is open, both peers still need to agree on how to interpret RSocket frames: what headers mean, how interaction models operate, how metadata is encoded, and which rules govern session parameters.

The `SETUP` frame carries initialization information so the server knows how the client intends to operate. The protocol version is part of this information. If the client and server follow different rules, continuing to exchange frames may cause one side to decode incorrectly or execute wrong semantics.

Therefore, separate two questions:

- **Can the transport connect?** For example, has the TCP socket opened or the WebSocket handshake succeeded.
- **Is the RSocket session accepted?** Has the server validated `SETUP` and accepted the version and parameters.

A successful TCP/WebSocket connection does not prove an RSocket session has been established.

## 2. Major and Minor Version in SETUP

`SETUP` is the first frame the client sends after the transport connection is established. This frame always uses `stream ID = 0`, because it initializes the entire connection rather than belonging to an individual request stream.

In the `SETUP` header, the protocol version consists of two unsigned integer fields:

| Field | Size | Meaning |
|---|---:|---|
| Major Version | 16 bits | Major version component declared by the client |
| Minor Version | 16 bits | Minor version component declared by the client |

Both fields are encoded in the `SETUP` frame. The client sends the version pair used by its protocol implementation; the server reads that pair to decide whether to accept it.

### RSocket Compatibility Rules

The versioning rule in the RSocket specification requires careful attention: **the specification assumes all version changes, both major and minor, are backwards incompatible**. Do not apply by default the common SemVer assumption that minor versions only add features and remain compatible with previous versions.

The client transmits the version it supports in `SETUP`. The server may accept clients using a lower version than the server supports. Acceptance depends on the server's actual capabilities; there is no guarantee that all older versions will be supported indefinitely.

Illustrative examples, not current RSocket version numbers:

| Client Sends | Server Supports | How Server May Handle |
|---|---|---|
| Lower version | Higher version and still supports client version | May accept the older client |
| Higher version | Server does not yet support client version | May reject because SETUP is invalid for the older server |
| Same version | A parameter in SETUP is not supported | Reject because parameter is unsupported |
| Same version | SETUP is malformed or has invalid required values | Reject because SETUP is invalid |

The server is the party that decides whether to accept the client's version. The client does not send a list of versions for the server to pick from, and the server does not return a separate frame announcing a "negotiated version" in the normal SETUP flow.

## 3. Other Information in SETUP

The version is only one part of the frame. The server must also inspect the other parameters the client intends to use.

| Component | Role |
|---|---|
| Frame type `SETUP` (`0x01`) | Indicates this is the session initialization frame |
| Stream ID `0` | Marks connection scope |
| Major/Minor Version | Protocol version declared by the client |
| Time Between KEEPALIVE Frames | Interval the client expects between sending keepalive frames, in milliseconds; value must be greater than 0 |
| Max Lifetime | Duration the client waits for keepalive responses before considering the peer dead; value must be greater than 0 |
| Metadata MIME type | Format of metadata the client will send |
| Data MIME type | Format of data the client will send |
| Setup payload | Initial data and metadata describing endpoint context or capabilities |

Some flags in `SETUP`:

- `M` (Metadata): setup payload contains metadata.
- `R` (Resume Enable): client requests resume capability and provides a resume identification token.
- `L` (Lease): client announces it will honor the peer's LEASE mechanism.

Metadata MIME type and data MIME type are declared separately. The RSocket protocol does not interpret the schema or contents of MIME types itself; decoding data/metadata is the responsibility of the application and configured codecs.

If the client sets the `R` flag but the server does not support resume, the server must reject SETUP with `ERROR[REJECTED_SETUP]`. This illustrates that the protocol version can match while a requested capability is still unsupported by the server.

## 4. How Is SETUP Accepted?

After the transport connection opens, the client must send `SETUP` or `RESUME` with stream ID 0 before any other frames. This lesson focuses on establishing a new session with `SETUP`.

If the server accepts `SETUP`:

- If the client does not set the `L` flag, the client can start sending requests immediately after `SETUP`.
- If the client sets the `L` flag, the server must send a `LEASE` frame; the client must wait for LEASE before sending requests.
- The server can also initiate requests under RSocket's requester/responder rules once the session is accepted.

There is no mandatory universal `SETUP_ACK` frame for every successful session. The client can treat SETUP as accepted when it receives a response to a request, a `LEASE` frame, or a request initiated by the peer. If it receives `ERROR` during this phase, the client considers SETUP rejected.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as TCP / WebSocket
    participant S as Server
    C->>T: Open transport connection
    T-->>C: Connection established
    C->>S: SETUP (stream ID 0, version, MIME types, parameters)
    alt Server accepts, LEASE not required
        C->>S: REQUEST (stream ID > 0)
        S-->>C: PAYLOAD / ERROR per stream
    else Server accepts, client sets L flag
        S-->>C: LEASE (stream ID 0)
        C->>S: REQUEST (after receiving LEASE)
        S-->>C: PAYLOAD / ERROR per stream
    else Server rejects SETUP
        S-->>C: ERROR (stream ID 0)
        S--xC: Close transport connection
    end
```

The client must not send requests before the setup process completes. Nor must the server emit response payloads before connection establishment completes.

## 5. Three Types of Setup Rejection Errors

When the server does not accept the contents of `SETUP`, the server sends an `ERROR` frame with `stream ID = 0`, then closes the connection. The specification distinguishes the following error codes:

| Error code | Value | Meaning | Example Scenario |
|---|---:|---|---|
| `INVALID_SETUP` | `0x00000001` | SETUP frame is invalid to the server | Malformed SETUP or client uses a version too new for an older server |
| `UNSUPPORTED_SETUP` | `0x00000002` | One or more parameters requested by the client are not supported by the server | MIME type or capability not supported by the server |
| `REJECTED_SETUP` | `0x00000003` | Server actively rejects setup and may explain why in Error Data | Server policy disallows the session or client requests resume when server does not support it |

All three codes are connection-scoped errors, so stream ID must equal 0. Error Data is typically a UTF-8 string describing the reason. Clients should record the error code and diagnostic info, but should not rely on free-form message text to drive compatibility logic because message formatting can be implementation-dependent.

### Distinguishing the Three Cases

**`INVALID_SETUP`** generally indicates SETUP data cannot be understood or accepted by the server under the protocol. The specification cites the example of a client being too new for an older server.

**`UNSUPPORTED_SETUP`** indicates the server understands the request but does not support one or more declared parameters. For example, the server may not support a specific MIME type or capability.

**`REJECTED_SETUP`** indicates the server decided to reject the session. The reason may relate to policy, operational state, or a specific capability; Error Data may provide further explanation.

Do not lump all errors together as "wrong version". A setup error can come from version, MIME type, resume, lease, keepalive parameters, or server policy.

## 6. Sequence When Versions Are Incompatible

For example, the client has been upgraded to a newer protocol version, while a server node in the cluster still runs an older implementation. The client opens TCP or WebSocket successfully and sends `SETUP` with the new version. The older server node does not support that version and rejects setup.

```mermaid
sequenceDiagram
    participant C as New Client
    participant LB as Load balancer
    participant S as Old Server
    C->>LB: Open transport connection
    LB->>S: Forward connection
    C->>S: SETUP (stream ID 0, new version)
    S-->>C: ERROR[INVALID_SETUP] (stream ID 0)
    S-xC: Close connection
    Note over C,S: No request stream is established
```

The client may observe that the transport opened but an RSocket session could not be created. If logs only record "connection refused" or "connect failed", diagnostic information will lack precision. Distinguish the failure phase: TCP/WebSocket connect, SETUP validation, or request after the session is ready.

## 7. Handling on the Java Client

In Java applications, the protocol library typically generates the `SETUP` header and writes the version its implementation supports. With Spring Boot, `RSocketRequester` or the corresponding connector creates the session and sends setup information. Applications usually configure the setup payload, data MIME type, metadata MIME type, keepalive, or resume via the API of the library version in use; do not manually alter version bytes in the frame.

When connection fails during the setup phase, the client should:

1. Classify the error as a transport error or an RSocket setup error.
2. Log the endpoint, timestamp, client application/library version, RSocket error code, and server node if available.
3. If it is `INVALID_SETUP`, check the protocol version sent by the client library and what the server supports.
4. If it is `UNSUPPORTED_SETUP`, check MIME types, resume, lease, and other requested parameters.
5. If it is `REJECTED_SETUP`, read Error Data for diagnostics and check server policy.
6. Retry only after a meaningful change, such as connecting to a compatible node or disabling an optional capability the server does not support.

Do not retry continuously with the exact same unchanged SETUP. Reopening TCP/WebSocket will not make the protocol version compatible.

### When Can Version Fallback Be Used?

Fallback is valid only if the client implementation genuinely supports constructing frames for the older version and the server confirms that version is supported. Not every library allows applications to arbitrarily choose major/minor versions. If the API does not expose version configuration, do not fake fallback by altering bytes on the wire; use a compatible library version or upgrade the server.

If the error stems from an optional parameter, the client may retry with a more minimal configuration only when dropping that parameter preserves business requirements and the protocol implementation permits it. For example, omit resume if the server does not support resume and the application accepts losing resumability. Any fallback must be clearly logged to avoid silently downgrading security or reliability behavior.

## 8. Handling on the Server

The server should validate SETUP in an order that is easy to diagnose:

1. Validate frame type, stream ID, and required structure.
2. Validate the major/minor version sent by the client.
3. Validate data MIME type and metadata MIME type.
4. Validate keepalive interval, max lifetime, and required values.
5. Validate capabilities such as resume and lease against server configuration.
6. Apply the application's authentication or connection-acceptance policy.
7. Accept the session or send the appropriate connection-level ERROR and close the connection.

Server log information should include:

- Version declared by the client in SETUP.
- Version and build of the server-side RSocket implementation.
- Error code sent (`INVALID_SETUP`, `UNSUPPORTED_SETUP`, or `REJECTED_SETUP`).
- Rejected parameter/capability at a level sufficient for operational diagnosis.
- Transport, endpoint, node, and connection correlation ID if available.

Do not log resume tokens, credentials, sensitive setup metadata, or authentication payloads in plaintext. When returning Error Data to the client, include only necessary information; do not send internal stack traces or infrastructure details that could be exploited.

## 9. Client/Server Upgrade Strategy

Because the RSocket specification treats every major and minor change as backwards incompatible, upgrades need to be tested like a protocol change.

### Maintain a Compatibility Matrix

Create a matrix documenting the RSocket implementation versions on client and server, the protocol version each side emits in SETUP, enabled capabilities, and test results. Do not infer the protocol version solely from the Spring Boot version; determine the actual resolved RSocket dependency in the build.

### Phased Upgrades

A common process:

1. Check running client versions and supported server versions.
2. Upgrade servers to accept the client versions that must be maintained during the transition period.
3. Test connections from old and new clients against each type of server node.
4. Upgrade clients in batches, monitoring rates of `INVALID_SETUP`, `UNSUPPORTED_SETUP`, and `REJECTED_SETUP`.
5. Remove support for old clients only after verifying no clients remain dependent on it.

If compatible servers cannot be deployed first, coordinate the rollout so new clients do not connect to old server nodes. Load balancers may need to route by pool or client version during the transition, based on trustworthy identity/authentication info and clear operational configuration.

### Matrix Testing

| Scenario | What to Verify |
|---|---|
| Client and server on same version | SETUP is accepted and basic requests work |
| Old client, new server | Server accepts if the older version is still supported |
| New client, old server | Server rejects clearly if the client version is unsupported |
| Valid version but unsupported MIME type | `UNSUPPORTED_SETUP` or appropriate error code per implementation/spec |
| Client requests resume but server lacks support | `REJECTED_SETUP` |
| SETUP missing/invalid required fields | `INVALID_SETUP` |
| One node in cluster running old server | Monitor errors per node to detect uneven rollout |

## 10. Distinguishing Setup Errors from Errors in Other Phases

| Symptom | Phase | Where to Check |
|---|---|---|
| Cannot open TCP socket | Transport connect | Host, port, DNS, firewall, listener |
| WebSocket handshake fails | Transport handshake | URL/path, HTTP Upgrade, proxy, TLS, and handshake auth |
| Receive `ERROR` stream ID 0 right after SETUP | RSocket connection establishment | Version, MIME types, setup parameters, resume/lease, and server policy |
| SETUP succeeds but route does not exist | Request/stream | Routing metadata, `@MessageMapping`, and handler |
| A stream returns `APPLICATION_ERROR` | Request processing | Business logic and payload data |
| Connection drops after operating | Transport/session lifecycle | Keepalive, proxy timeout, network, server restart, and resume |

Reconnecting only creates a new setup attempt. If the cause is an incompatible version, reconnecting to the same node with the same client library will keep failing. Change the version/capability or connect to a compatible server before retrying.

## 11. Pre-Release Checklist

- Identify the exact RSocket implementation and protocol version the client sends in SETUP.
- Record the versions supported by servers across the entire cluster.
- Check both major and minor; do not assume minor is always backwards compatible.
- Synchronize data MIME type and metadata MIME type between both sides.
- Verify resume/lease flags and keepalive parameters.
- Have logs distinguishing transport errors from `INVALID_SETUP`, `UNSUPPORTED_SETUP`, and `REJECTED_SETUP`.
- Have tests covering old client/new client against old server/new server.
- Have a rollback plan and routing to avoid incompatible nodes during rollout.
- Do not silently fall back versions or disable capabilities.

## Conclusion

The client declares a major/minor version in `SETUP` with stream ID 0. The RSocket specification treats all major and minor changes as backwards incompatible; the server decides whether to accept the client version. When rejecting, the server sends a connection-level `ERROR` such as `INVALID_SETUP`, `UNSUPPORTED_SETUP`, or `REJECTED_SETUP`, then closes the connection. To upgrade safely, manage actual library versions, verify MIME types and capabilities, test the client/server matrix, and monitor error codes throughout rollout.

## References

- [RSocket Protocol – Versioning Scheme, SETUP Frame and Connection Establishment](https://rsocket.io/about/protocol/)
