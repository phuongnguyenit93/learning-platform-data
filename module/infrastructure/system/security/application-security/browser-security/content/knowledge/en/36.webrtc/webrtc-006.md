# WebRTC DataChannel security: protecting peer-to-peer data

**Chapter:** WebRTC  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzes security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practices defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying actual behavior.

**WebRTC DataChannel** is a bidirectional data transport channel between endpoints within an `RTCPeerConnection`. It is commonly used for chat, collaborative state, control signals, game synchronization, and file transfer. DataChannel runs SCTP over DTLS, transported across the ICE-selected path. DTLS encrypts and integrity-protects data in transit, but it does not authenticate accounts, authorize actions, validate content, or guarantee the application receives data only from the person displayed in the UI.

Major risks usually live at the application layer: unauthorized peers sending messages, malformed or oversized messages, malicious files, flooded send queues, replayed stale messages, payload rendered as HTML, or applications trusting DataChannel payloads simply because the channel is encrypted. When an SFU or gateway terminates SCTP/DTLS, verify whether the server can read payloads; DataChannel does not inherently imply end-to-end encryption across every architecture.

This lesson focuses on the security boundaries of DataChannel: authenticating peers via signaling, designing message protocols, validation, reliability/ordering, size and rate limits, backpressure, file transfer, lifecycle management, and abuse testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe DataChannel's place in WebRTC architecture: ICE, DTLS, SCTP, and DCEP.
2. Distinguish transport encryption from peer authentication and business authorization.
3. Design a message envelope with version, type, ID, and correlation to prevent context confusion.
4. Validate messages by schema, size, frequency, and session state.
5. Choose ordered/unordered and reliable/partially reliable modes matching data requirements.
6. Use `bufferedAmount` and `bufferedAmountLowThreshold` to control backpressure.
7. Design chunked file transfers with quotas, checksums, and cancellation handling.
8. Prevent XSS, injection, replay, resource exhaustion, and data leakage over DataChannel.
9. Handle DataChannel closure, reconnects, peer departure, and permission revocation.
10. Test DataChannel using a loopback lab, DevTools, and a test matrix.

## 2. Where does DataChannel fit in WebRTC?

### 2.1. Transport stack

DataChannel uses an SCTP association running over DTLS. DTLS provides transport security; SCTP provides streams, message boundaries, reliability, ordering, and congestion control. ICE discovers the path between endpoints or through a TURN relay. Data is never sent as plain SCTP over public networks in standard WebRTC.

```mermaid
flowchart TD
  A["Application protocol and message validation"] --> B["RTCDataChannel API"]
  B --> C["SCTP streams and messages"]
  C --> D["DTLS encryption and integrity"]
  D --> E["ICE selected candidate pair"]
  E --> F["Direct peer path or TURN relay"]
  G["Signaling: identity, SDP, room authorization"] --> H["RTCPeerConnection setup"]
  H --> C
```

A DataChannel belongs to a specific `RTCPeerConnection`. A peer connection can host multiple DataChannels with distinct labels, protocols, and reliability options. Label/protocol attributes help the application dispatch handling, but they are not credentials or proof of peer identity.

### 2.2. SCTP, DTLS, and DCEP

- **ICE** finds the network path; candidate pairs can be direct paths or relayed through TURN.
- **DTLS** establishes keys and protects SCTP data in transit.
- **SCTP** transports messages across streams, supporting ordering and configurable retransmission modes.
- **DCEP** is the Data Channel Establishment Protocol used to negotiate channels in-band when the app calls `createDataChannel()` without `negotiated: true`.
- **SDP** carries parameters needed to negotiate the application media section, SCTP port, and related settings.

A DataChannel opens only after negotiation and transport setup succeed. The `open` event means the channel is ready to transmit; it does not mean the peer has been verified against product identity or granted all business privileges.

### 2.3. Key properties

| Property/API | Meaning | Security perspective |
| --- | --- | --- |
| `label` | Application-assigned channel name | Never use as identity or authorization |
| `protocol` | Application-chosen subprotocol string | Validate version/protocol; not authentication |
| `ordered` | Whether message ordering is enforced | Choose per semantics; never assume all channels are ordered |
| `maxRetransmits` | Caps retransmission attempts | Messages can drop; handle missing data |
| `maxPacketLifeTime` | Caps retransmission time window (milliseconds) | Suitable for real-time data that can expire |
| `bufferedAmount` | Bytes queued in the user agent awaiting send | Used for backpressure and capping memory |
| `readyState` | connecting/open/closing/closed | Send only when open; handle closure/reconnect |
| `binaryType` | Binary type when receiving data | Validate Blob/ArrayBuffer and enforce byte limits |
| `RTCSctpTransport.maxMessageSize` | Negotiated max message size | Never send payloads exceeding the limit |

### 2.4. DataChannel is not signaling

Signaling normally uses HTTPS/WSS to exchange SDP, ICE candidates, room membership, and call events. DataChannel works only after the peer connection is established. Do not send access tokens, TURN secrets, or authentication material simply because DataChannel is encrypted.

If DataChannel triggers call control actions—such as muting peers, kicking participants, starting recording, or altering roles—the server must still enforce authorization. Never grant admin privileges simply because a message arrived over an open DataChannel.

## 3. Transport encryption and peer authentication

### 3.1. DTLS protects the transport path

When a DataChannel opens, SCTP messages travel over DTLS. This protects confidentiality and integrity on the transport between the DTLS endpoints. A network eavesdropper cannot read DataChannel payloads the way they would read plaintext TCP/UDP.

However, encryption protects data only up to the negotiated endpoint. If signaling lets an attacker replace SDP/fingerprints or bind a peer connection to the wrong account, both sides may establish an encrypted transport to an unintended endpoint. DTLS has no inherent awareness of account usernames, room roles, or user relationships displayed in the product.

### 3.2. Binding DataChannel to an authenticated identity

Before creating or accepting a peer connection, the signaling server must:

1. Authenticate the client's session or access token.
2. Verify the user is authorized to join the room/call.
3. Create a unique call ID or connection generation.
4. Bind the peer ID to the identity derived from the server-side session.
5. Relay offers/answers/candidates only between authorized peers.
6. Revoke membership and reject messages when users leave or access is revoked.

Never trust client-supplied `senderId`, `targetId`, `roomId`, or roles without cross-checking server state. DataChannel events contain no authenticated business identity.

### 3.3. SFUs and E2EE limitations

In direct peer-to-peer connections, DTLS/SCTP terminates at the two browsers. In architectures with an SFU/gateway, transport may terminate at the server; implementations can terminate the DataChannel and relay messages over another connection. In that case, the server can read application-layer payloads.

If intermediary servers must not read contents, add application-payload E2EE with key management, peer authentication, rotation/rekeying on membership changes, and replay protection. Payload E2EE does not encrypt metadata such as room ID, timestamps, message size, or IP addresses; nor does it protect endpoints compromised by XSS.

## 4. Designing a secure message protocol

### 4.1. Explicit, versioned envelope

Do not send ad-hoc strings and guess meaning using prefixes or character splitting. Define a consistent envelope:

```json
{
  "version": 1,
  "type": "chat.message",
  "messageId": "msg-7f21",
  "callId": "call-42",
  "sequence": 18,
  "sentAt": 1790000000000,
  "payload": {
    "text": "Hello"
  }
}
```

Each field serves a clear purpose:

- `version`: protocol version so clients reject or negotiate unsupported versions.
- `type`: allowlist of permitted message types.
- `messageId`: unique ID for deduplication or matching acknowledgements.
- `callId`: binds the message to the active call.
- `sequence`: application-layer sequence number if workflows need gap/replay detection.
- `sentAt`: observability metadata; never trust client timestamps as an authoritative source.
- `payload`: per-type schema.

Never let the payload self-declare authoritative sender identity. If sender display is needed, bind identity at the server via the signaling session or sign/authorize metadata by design.

### 4.2. Parse and validate before processing

Data received from a peer is untrusted input, even when DTLS-encrypted. Parse JSON inside a try/catch and validate object shape, allowlisted fields, types, string lengths, numeric ranges, nesting depth, and total bytes. Reject unexpected fields if disallowed by the protocol; never pass arbitrary objects directly into business logic.

Example minimal validator for chat:

```javascript
function parseChatMessage(data) {
  if (typeof data !== "string") {
    throw new TypeError("Expected a text message");
  }

  if (new TextEncoder().encode(data).byteLength > 16 * 1024) {
    throw new RangeError("Message is too large");
  }

  let value;
  try {
    value = JSON.parse(data);
  } catch {
    throw new TypeError("Invalid JSON");
  }

  if (
    value === null ||
    typeof value !== "object" ||
    value.version !== 1 ||
    value.type !== "chat.message" ||
    typeof value.messageId !== "string" ||
    value.messageId.length > 80 ||
    typeof value.callId !== "string" ||
    value.callId.length > 80 ||
    value.payload === null ||
    typeof value.payload !== "object" ||
    typeof value.payload.text !== "string" ||
    value.payload.text.length > 4000
  ) {
    throw new TypeError("Invalid chat message schema");
  }

  return {
    version: 1,
    type: "chat.message",
    messageId: value.messageId,
    callId: value.callId,
    text: value.payload.text
  };
}
```

This validator is a basic example. Production needs consistent client/server schema validation, per-message-type authorization checks, rate limiting, and total memory caps. Never treat successful `JSON.parse` as proof a payload is valid.

### 4.3. Render data as text

Chat text, filenames, peer names, and error messages must be treated as data. Use `textContent` or safe framework rendering. Never concatenate payloads into `innerHTML`, arbitrary HTML templates, or unvalidated URL schemes.

```javascript
function renderChatMessage(container, message) {
  const item = document.createElement("p");
  item.textContent = message.text;
  container.append(item);
}
```

If the application requires rich text, use a maintained allowlist parser and sanitizer. Never let DataChannel messages inject scripts, iframes, event handlers, or dangerous links.


## 5. Reliability, ordering, and message semantics

### 5.1. Reliable vs. partially reliable

By default, DataChannel provides ordered delivery and reliable retransmission. Channels can be configured to limit retransmissions or cap retransmission lifetime:

```javascript
const chatChannel = pc.createDataChannel("chat", {
  ordered: true
});

const liveStateChannel = pc.createDataChannel("live-state", {
  ordered: false,
  maxPacketLifeTime: 300
});

const telemetryChannel = pc.createDataChannel("telemetry", {
  ordered: false,
  maxRetransmits: 0
});
```

`maxPacketLifeTime` and `maxRetransmits` are mutually exclusive options. Setting either makes the channel partially reliable; messages may be dropped. Chat, business commands, or file chunks normally require reliable delivery. Ephemeral real-time state like cursor positions or telemetry can afford dropping stale updates.

Do not use unreliable mode for operations with side effects unless the protocol adds acknowledgements, retries, and idempotency. Do not assume SCTP reliable delivery replaces business confirmation: a channel can close after a message is queued locally but before the receiving application finishes processing it.

### 5.2. Transport ordering vs. application sequence

`ordered: true` guarantees message order within a single DataChannel stream per SCTP semantics. It does not order messages across multiple DataChannels, multiple peer connections, or session reconnects. If workflows require ordering across reconnects, use application-level sequence/generation numbers.

When `ordered: false`, messages can arrive out of order or be dropped if partially reliable. The protocol must define which messages may be skipped, which require fresh snapshots, and how to detect gaps. Never apply one reliability profile to every data type.

### 5.3. Creating channels with intentional options

```javascript
const controlChannel = pc.createDataChannel("control-v1", {
  ordered: true,
  protocol: "app-control-v1"
});

const cursorChannel = pc.createDataChannel("cursor-v1", {
  ordered: false,
  maxPacketLifeTime: 150,
  protocol: "app-cursor-v1"
});
```

`protocol` is simply a subprotocol string helping both sides interpret data. A malicious peer can send messages violating the declared protocol; receivers must still enforce schemas and permissions.

### 5.4. Negotiated channels and channel IDs

If using `negotiated: true`, both peers must create matching channels with the same ID according to application flow. Matching IDs do not prove peer trustworthiness. Verify channel label, protocol, reliability settings, and state after opening; reject channels outside an allowlist.

Never create unlimited new channels on peer events or messages. Cap allowed channels, streams, and channel types per peer connection.

## 6. Message limits, backpressure, and preventing resource exhaustion

### 6.1. Maximum message size

Message limits depend on browser, SCTP association, and the `max-message-size` parameter negotiated in SDP. You can inspect `pc.sctp.maxMessageSize` once the SCTP transport is ready. Never assume every browser permits sending multi-megabyte payloads in a single `send()` call.

```javascript
function getSafeChunkSize(pc) {
  const negotiated = pc.sctp?.maxMessageSize;
  const transportLimit =
    Number.isFinite(negotiated) && negotiated > 0
      ? negotiated
      : 64 * 1024;

  // Application cap smaller than transport limit to curb memory spikes.
  return Math.min(16 * 1024, transportLimit);
}
```

Choosing a 16 KiB chunk in the example simplifies memory management and retries; it is not a universal limit for all applications. Set separate application caps for text, binary, files, and message types. Reject oversized messages before parsing or allocating extra buffers.

### 6.2. bufferedAmount is a queue, not an acknowledgement

`bufferedAmount` reports the number of bytes queued by the application via `send()` that the browser has not yet pushed down to transport. It does not prove the peer received, validated, or processed the message. To confirm peer processing, the protocol needs application-level acknowledgements tied to `messageId`.

If a producer sends faster than the network drains, the queue grows and memory consumption rises. Pause producers when the queue exceeds a high-water mark; resume when `bufferedamountlow` signals the queue dropped below threshold.

### 6.3. Sending with backpressure

```javascript
function waitForBufferedAmountLow(channel) {
  if (channel.bufferedAmount <= channel.bufferedAmountLowThreshold) {
    return Promise.resolve();
  }

  return new Promise((resolve, reject) => {
    const cleanup = () => {
      channel.removeEventListener("bufferedamountlow", onLow);
      channel.removeEventListener("close", onClose);
    };

    const onLow = () => {
      cleanup();
      resolve();
    };

    const onClose = () => {
      cleanup();
      reject(new Error("DataChannel closed while waiting"));
    };

    channel.addEventListener("bufferedamountlow", onLow, { once: true });
    channel.addEventListener("close", onClose, { once: true });
  });
}

async function sendWithBackpressure(channel, data) {
  const HIGH_WATER = 256 * 1024;
  const LOW_WATER = 64 * 1024;

  if (channel.readyState !== "open") {
    throw new Error("DataChannel is not open");
  }

  channel.bufferedAmountLowThreshold = LOW_WATER;

  if (channel.bufferedAmount > HIGH_WATER) {
    await waitForBufferedAmountLow(channel);
  }

  if (channel.readyState !== "open") {
    throw new Error("DataChannel closed before send");
  }

  channel.send(data);
}
```

This is a baseline for a single producer. If multiple tasks call `sendWithBackpressure` concurrently, serialize them through a single queue; otherwise concurrent producers can push past the high-water mark simultaneously. Always catch `send()` errors: `InvalidStateError` when closed, `TypeError` when exceeding size limits, and `OperationError` when buffers cannot accept more data.

### 6.4. Preventing memory exhaustion

Beyond per-message limits, cap total queued bytes, total received bytes per session, messages per second, concurrent files, pending chunks, and completion timeouts. Never accumulate unbounded messages in arrays or UI DOM nodes. Quotas can be enforced per user, room, device, and account tier.

Upon anomalous messages, reject early, close the channel or peer connection per policy, log a redacted event, and rate-limit the sender. Never log raw payloads or file bytes.

### 6.5. Application acknowledgements, retries, and idempotency

If a message triggers a business action, send an ACK only after the receiver validates and finishes processing. ACKs include `messageId` or an operation ID; senders retry on timeout with capped attempts. Receivers store deduplication keys scoped to call/session so side effects never apply twice.

For example, a `document.update` command may be retransmitted after a reconnect. Without deduplication on the receiver, the same mutation could apply multiple times. For critical operations, the server remains the source of truth and authorization; DataChannel never replaces server-side transactions or audit logs.

## 7. Safe file and binary data transfer

### 7.1. Never send an entire file in one message

Large files must be chunked. Initial metadata may look like:

```json
{
  "version": 1,
  "type": "file.start",
  "transferId": "transfer-91",
  "name": "report.pdf",
  "size": 5242880,
  "mediaType": "application/pdf",
  "chunkSize": 16384,
  "chunkCount": 320,
  "sha256": "..."
}
```

Peer metadata is untrusted. The receiver must verify:

- The user is authorized to send files in the room and the recipient is permitted to receive.
- The recipient has consented to accept the file if required by the product.
- `size` is within quota, e.g., a 10 MiB limit in a lab.
- `chunkSize` and `chunkCount` align, are positive, and stay within bounds.
- `name` is display-only; strip path separators, control characters, and deceptive names.
- `mediaType` is only a hint; never trust sender-declared MIME types.
- `transferId` is unique, has a timeout, and does not collide with an active transfer.

### 7.2. Chunk framing

Metadata can be sent as JSON text, followed by binary chunks under a defined protocol. If only one transfer runs at a time per channel, each binary message can carry a 4-byte sequence header and payload. Receivers verify sequence, byte count, and transfer state before keeping a chunk.

Never interleave raw binary chunks with text messages without framing. If concurrent transfers are supported, frames must carry a transfer ID; otherwise bytes from two files can intermix.

Example sender reading slices and respecting backpressure:

```javascript
async function sendFileChunks(channel, file, chunkSize) {
  const totalChunks = Math.ceil(file.size / chunkSize);

  for (let index = 0; index < totalChunks; index += 1) {
    if (channel.readyState !== "open") {
      throw new Error("Transfer interrupted");
    }

    const start = index * chunkSize;
    const end = Math.min(start + chunkSize, file.size);
    const payload = new Uint8Array(await file.slice(start, end).arrayBuffer());

    const frame = new Uint8Array(4 + payload.byteLength);
    new DataView(frame.buffer).setUint32(0, index, false);
    frame.set(payload, 4);

    await sendWithBackpressure(channel, frame);
  }
}
```

This example sends one transfer at a time; the receiver binds incoming chunks to the active transfer metadata. Real protocols should include a transfer ID inside each frame if multiplexing is needed.

### 7.3. Validating files on the receiving side

The receiver must reject out-of-sequence chunks, oversized chunks, total bytes exceeding `size`, expired transfers, or unaccepted files. Construct a Blob only after all chunks arrive and the digest matches per the agreed algorithm.

`Blob.type`, filename, and sender-supplied MIME type do not prove a file is safe. Never render HTML/SVG or open files directly inside the application origin without proper isolation. Download as an attachment, manage object URLs carefully, and revoke URLs when no longer needed.

### 7.4. Integrity and malware scanning

Hashes like SHA-256 detect truncated or altered data relative to agreed metadata; they do not prove the sender is trustworthy if an attacker can forge both the file and the hash. If files are stored in the system, upload to an authorized server, verify actual file signatures, scan for malware, cap storage size, and isolate storage.

Where strong authenticity is required, sign metadata or digests with keys bound to verified identities. Signatures require clear signer attribution, key rotation, and revocation. DTLS integrity protects packets only on the transport to the endpoint; it does not replace application signatures or malware scanning.

### 7.5. Canceling and resuming transfers

Support a `file.cancel` message, expire idle transfers, and free buffered chunks. Upon reconnect, never resume transfers based solely on an old transfer ID; re-verify call generation, user permissions, and file state. Resuming requires a protocol tracking received chunks, per-chunk checksums or final digests, quotas, and idempotency.

## 8. Signaling, SOP/CORS, and protective layers around DataChannel

### 8.1. DataChannel does not pass through CORS

CORS controls whether JavaScript can read cross-origin HTTP responses; it does not govern which messages may be sent over a DataChannel. DataChannel runs over a peer connection established via ICE/DTLS/SCTP. Room participation and message authorization are governed by signaling and the application protocol.

SOP does not authenticate remote peers either. A peer on another origin can still send messages once signaling allows the connection. Conversely, same-origin XSS scripts can manipulate any DataChannel held by the page. Never confuse Same-Origin Policy with peer authorization.

### 8.2. Signaling server must check Origin and permissions

If signaling uses WebSockets, validate `Origin` during the handshake, authenticate cookies/tokens, prevent CSRF when using cookies, and check room membership. CORS does not replace WebSocket origin validation. The server must attach sender identity from the session and relay SDP/candidates only to authorized peers.

Once a peer connection opens, the server may not see individual DataChannel messages if the connection is direct peer-to-peer. Hence, join-time authorization alone is insufficient for every workflow: sensitive message types may require server-mediated authorization, short-lived capability tokens, or signed E2EE protocols as needed.

### 8.3. XSS on endpoints can read data before/after encryption

Same-origin XSS can read messages prior to `send()`, register `onmessage` listeners, spoof UI, send messages on the user's behalf, and access files selected in the page. DTLS cannot stop malicious code executing inside a legitimate endpoint.

Defenses:

- Use safe DOM APIs and output encoding; never render DataChannel payloads as HTML.
- Use CSP nonces/hashes, Trusted Types, and minimize third-party scripts.
- Do not store tokens/secrets inside DataChannel messages or the DOM longer than needed.
- Require user confirmation before sensitive actions like accepting files, enabling recording, or controlling devices.
- Bind channels to authenticated call IDs, user sessions, and generations.
- Reject messages when room membership is revoked or old peer connections close.

### 8.4. CSP and signaling endpoints

CSP can restrict scripts and fetch/WebSocket endpoints via `connect-src`:

```http
Content-Security-Policy:
  default-src 'self';
  script-src 'self' 'nonce-random-per-response';
  connect-src 'self' https://api.example.test wss://signal.example.test;
  object-src 'none';
  base-uri 'self';
  frame-ancestors 'self'
```

Nonces must be randomly generated per response and attached strictly to authorized scripts. `connect-src` limits web connections like fetch/XHR/WebSockets to the signaling service; it does not replace peer authentication, message validation, or DataChannel authorization.

### 8.5. CSRF and sensitive actions

If the app uses cookie-based sessions, state-changing HTTP endpoints—creating rooms, minting TURN credentials, saving files, enabling recording, inviting peers, or revoking participants—need CSRF defenses. Use CSRF tokens, SameSite cookies, Origin/Referer validation as designed, and server-side authorization.

Never execute sensitive actions solely because a DataChannel message arrived. Peers can send forged commands or replay old ones; receivers must verify capabilities, call generation, roles, nonces/sequences, and confirm with the server when needed.

### 8.6. E2EE payloads and key management

If DataChannels traverse a gateway/SFU that could read payloads and the product requires hiding content from intermediaries, payloads can be encrypted at the application layer. Design requirements include:

- Session keys generated and distributed to authorized peers.
- Binding keys to identities verified through signaling.
- Authenticated encryption (AEAD) with unique nonces per key.
- Sequence/counters and replay protection.
- Re-keying when participants join/leave, access is revoked, or devices change.
- Handling reconnects, multi-device setups, key rotation, and recovery.
- Explicitly documenting metadata still visible to signaling/relays.

Never roll your own cryptographic primitives or reuse nonces. Use vetted libraries/protocols and conduct threat modeling. Payload E2EE does not prevent XSS from reading plaintext at endpoints or malicious recipients from saving received data.

## 9. Lifecycle, reconnect, and cleanup

### 9.1. DataChannel states

Key states:

| readyState | Meaning | Action |
| --- | --- | --- |
| `connecting` | Not ready yet | Do not call `send()` |
| `open` | Ready to send messages | Validate and apply backpressure |
| `closing` | Closing down | Stop enqueueing new data |
| `closed` | Closed | Free queues/tasks and reject new messages |

Monitor `open`, `message`, `bufferedamountlow`, `error`, and `close` events. `error` does not always provide granular diagnostic details; combine states, redacted signaling logs, and `getStats()` for observability.

### 9.2. Leaving a room or permission revocation

When a user leaves a room, is kicked, or a session expires:

1. Server revokes membership and rejects new messages.
2. Stop or cancel active transfers.
3. Send a termination notice if the channel is still open.
4. Close DataChannels and peer connections.
5. Free file chunks, Blobs/object URLs, and listeners.
6. Revoke tokens/capabilities and TURN credentials per expiry/revocation policies.
7. Log an audit event free of sensitive payloads.

Do not merely hide the chat UI. If the channel remains open, peers can still transmit messages and consume resources.

### 9.3. Reconnects must not trust stale sessions

After a reconnect, create a new call generation or confirm the prior generation remains valid. Reject messages with mismatched call IDs/generations. Never automatically reuse message IDs or transfer IDs if the deduplication store expired. Resuming file transfers must re-verify the user, receiver permissions, digest, and received chunks.

### 9.4. Cleaning up event listeners and object URLs

When a channel closes, clear timers, buffer wait promises, queues, and transfer state. When creating file download links with `URL.createObjectURL`, revoke URLs once no longer needed. Do not keep large Blobs in memory after transfers finish.

```javascript
function cleanupDataChannel(channel, handlers = []) {
  for (const [eventName, handler] of handlers) {
    channel.removeEventListener(eventName, handler);
  }

  if (channel.readyState !== "closed") {
    channel.close();
  }
}
```

In applications with multiple producers, use a centralized queue/dispatcher so cleanup can cancel all pending work instead of letting Promises and callbacks keep enqueueing after the channel closes.

## 10. Local lab: DataChannel loopback and file chunks

The lab runs on `http://localhost:8080` and creates two peer connections inside the same page. It uses no signaling server, STUN/TURN, or external peers. The goal is to observe DataChannel, message validation, backpressure, and small chunked file transfers.

### 10.1. Create the HTML file

Create `datachannel-security-lab.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DataChannel security lab</title>
  <style>
    body { font: 16px system-ui, sans-serif; max-width: 850px; margin: 2rem auto; padding: 0 1rem; }
    button { margin: .25rem; padding: .6rem .9rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f4f4f4; padding: 1rem; }
    section { border: 1px solid #aaa; padding: 1rem; margin: 1rem 0; }
  </style>
</head>
<body>
  <h1>DataChannel security lab</h1>
  <p id="status">Not connected</p>

  <section>
    <h2>Connection</h2>
    <button id="connect">Connect local peers</button>
    <button id="close" disabled>Close</button>
  </section>

  <section>
    <h2>Message validation</h2>
    <input id="chat-text" maxlength="4000" value="Hello from DataChannel">
    <button id="send-chat" disabled>Send chat message</button>
    <button id="send-invalid" disabled>Send invalid message</button>
  </section>

  <section>
    <h2>Chunked file transfer</h2>
    <input id="file" type="file">
    <button id="send-file" disabled>Send file (max 1 MiB)</button>
    <p id="file-state">No file transferred</p>
  </section>

  <section>
    <h2>Received messages</h2>
    <pre id="received"></pre>
  </section>

  <section>
    <h2>Event log</h2>
    <pre id="log"></pre>
  </section>

  <script>
    const statusNode = document.querySelector("#status");
    const receivedNode = document.querySelector("#received");
    const logNode = document.querySelector("#log");
    const fileState = document.querySelector("#file-state");

    let leftPeer = null;
    let rightPeer = null;
    let sendChannel = null;
    let receiveChannel = null;
    let incomingTransfer = null;
    let connectGeneration = 0;

    const MAX_FILE_BYTES = 1024 * 1024;
    const CHUNK_SIZE = 16 * 1024;
    const HIGH_WATER = 256 * 1024;
    const LOW_WATER = 64 * 1024;

    function log(message) {
      logNode.textContent += message + "\n";
    }

    function setConnected(connected) {
      document.querySelector("#send-chat").disabled = !connected;
      document.querySelector("#send-invalid").disabled = !connected;
      document.querySelector("#send-file").disabled = !connected;
      document.querySelector("#close").disabled = !connected;
      document.querySelector("#connect").disabled = connected;
    }

    function waitForIceGatheringComplete(peer) {
      if (peer.iceGatheringState === "complete") return Promise.resolve();

      return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => {
          peer.removeEventListener("icegatheringstatechange", onChange);
          reject(new Error("ICE gathering timed out"));
        }, 15000);

        const onChange = () => {
          if (peer.iceGatheringState === "complete") {
            clearTimeout(timeoutId);
            peer.removeEventListener("icegatheringstatechange", onChange);
            resolve();
          }
        };

        peer.addEventListener("icegatheringstatechange", onChange);
      });
    }

    function waitForOpen(channel) {
      if (channel.readyState === "open") return Promise.resolve();

      return new Promise((resolve, reject) => {
        const timeoutId = setTimeout(() => {
          reject(new Error("DataChannel open timed out"));
        }, 10000);

        channel.addEventListener("open", () => {
          clearTimeout(timeoutId);
          resolve();
        }, { once: true });

        channel.addEventListener("close", () => {
          clearTimeout(timeoutId);
          reject(new Error("DataChannel closed before open"));
        }, { once: true });
      });
    }

    function waitForLowBuffer(channel) {
      if (channel.bufferedAmount <= channel.bufferedAmountLowThreshold) {
        return Promise.resolve();
      }

      return new Promise((resolve, reject) => {
        const cleanup = () => {
          channel.removeEventListener("bufferedamountlow", onLow);
          channel.removeEventListener("close", onClose);
        };
        const onLow = () => {
          cleanup();
          resolve();
        };
        const onClose = () => {
          cleanup();
          reject(new Error("Channel closed while waiting for buffer"));
        };

        channel.addEventListener("bufferedamountlow", onLow, { once: true });
        channel.addEventListener("close", onClose, { once: true });
      });
    }

    async function sendData(data) {
      if (!sendChannel || sendChannel.readyState !== "open") {
        throw new Error("Channel is not open");
      }

      sendChannel.bufferedAmountLowThreshold = LOW_WATER;
      if (sendChannel.bufferedAmount > HIGH_WATER) {
        await waitForLowBuffer(sendChannel);
      }

      if (sendChannel.readyState !== "open") {
        throw new Error("Channel closed before send");
      }

      sendChannel.send(data);
    }

    function appendReceived(value) {
      receivedNode.textContent += value + "\n";
    }

    function validateChat(data) {
      if (typeof data !== "string" || new TextEncoder().encode(data).byteLength > 8192) {
        throw new Error("Message type/size rejected");
      }

      const message = JSON.parse(data);
      if (
        message?.version !== 1 ||
        message?.type !== "chat.message" ||
        typeof message?.payload?.text !== "string" ||
        message.payload.text.length > 4000
      ) {
        throw new Error("Message schema rejected");
      }

      return message;
    }

    function safeFileName(name) {
      return String(name)
        .replace(/[\\/]/g, "_")
        .replace(/[\u0000-\u001f\u007f]/g, "_")
        .slice(0, 120) || "download.bin";
    }

    function toHex(buffer) {
      return Array.from(new Uint8Array(buffer), byte =>
        byte.toString(16).padStart(2, "0")
      ).join("");
    }

    async function receiveFileStart(message) {
      if (incomingTransfer) throw new Error("Another transfer is active");

      const { transferId, name, size, chunkSize, chunkCount, sha256 } = message;
      if (
        typeof transferId !== "string" ||
        transferId.length > 80 ||
        typeof name !== "string" ||
        !Number.isSafeInteger(size) ||
        size < 1 ||
        size > MAX_FILE_BYTES ||
        chunkSize !== CHUNK_SIZE ||
        !Number.isSafeInteger(chunkCount) ||
        chunkCount !== Math.ceil(size / chunkSize) ||
        typeof sha256 !== "string" ||
        !/^[a-f0-9]{64}$/i.test(sha256)
      ) {
        throw new Error("File metadata rejected");
      }

      incomingTransfer = {
        transferId,
        name: safeFileName(name),
        size,
        chunkSize,
        chunkCount,
        sha256,
        nextIndex: 0,
        receivedBytes: 0,
        chunks: []
      };

      fileState.textContent = "Receiving " + incomingTransfer.name;
    }

    async function receiveBinary(data) {
      if (!(data instanceof ArrayBuffer) || !incomingTransfer) {
        throw new Error("Unexpected binary frame");
      }

      if (data.byteLength < 5 || data.byteLength > CHUNK_SIZE + 4) {
        throw new Error("Invalid chunk size");
      }

      const view = new DataView(data);
      const index = view.getUint32(0, false);
      const payload = data.slice(4);
      const expectedLength = Math.min(
        incomingTransfer.chunkSize,
        incomingTransfer.size - incomingTransfer.receivedBytes
      );

      if (index !== incomingTransfer.nextIndex || payload.byteLength !== expectedLength) {
        throw new Error("Unexpected chunk sequence or length");
      }

      if (incomingTransfer.receivedBytes + payload.byteLength > incomingTransfer.size) {
        throw new Error("Transfer exceeds declared size");
      }

      incomingTransfer.chunks.push(payload);
      incomingTransfer.receivedBytes += payload.byteLength;
      incomingTransfer.nextIndex += 1;

      if (incomingTransfer.nextIndex === incomingTransfer.chunkCount) {
        const transfer = incomingTransfer;
        incomingTransfer = null;

        if (transfer.receivedBytes !== transfer.size) {
          throw new Error("File size mismatch");
        }

        const combined = new Uint8Array(transfer.size);
        let offset = 0;
        for (const chunk of transfer.chunks) {
          combined.set(new Uint8Array(chunk), offset);
          offset += chunk.byteLength;
        }

        const digest = toHex(await crypto.subtle.digest("SHA-256", combined));
        if (digest.toLowerCase() !== transfer.sha256.toLowerCase()) {
          throw new Error("SHA-256 mismatch");
        }

        const blob = new Blob([combined], { type: "application/octet-stream" });
        const objectUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = objectUrl;
        link.download = transfer.name;
        link.textContent = "Download received file: " + transfer.name;
        receivedNode.append(link, document.createTextNode("\n"));
        fileState.textContent = "Received and verified " + transfer.name;
        link.addEventListener("click", () => {
          setTimeout(() => URL.revokeObjectURL(objectUrl), 60000);
        }, { once: true });
        log("File received; SHA-256 verified.");
      }
    }

    function configureReceiveChannel(channel) {
      receiveChannel = channel;
      receiveChannel.binaryType = "arraybuffer";

      receiveChannel.addEventListener("message", async event => {
        try {
          if (typeof event.data === "string") {
            const message = JSON.parse(event.data);

            if (message?.version !== 1) {
              throw new Error("Unsupported protocol version");
            }

            if (message?.type === "chat.message") {
              const valid = validateChat(event.data);
              appendReceived("Chat: " + valid.payload.text);
            } else if (message?.type === "file.start") {
              await receiveFileStart(message);
            } else {
              throw new Error("Unsupported message type");
            }
          } else {
            await receiveBinary(event.data);
          }
        } catch (error) {
          log("Rejected incoming message: " + error.message);
          incomingTransfer = null;
        }
      });

      receiveChannel.addEventListener("close", () => {
        incomingTransfer = null;
        log("Receive channel closed.");
      });
    }

    document.querySelector("#connect").addEventListener("click", async () => {
      const generation = ++connectGeneration;

      try {
        leftPeer = new RTCPeerConnection({ iceServers: [] });
        rightPeer = new RTCPeerConnection({ iceServers: [] });

        rightPeer.addEventListener("datachannel", event => {
          configureReceiveChannel(event.channel);
        });

        sendChannel = leftPeer.createDataChannel("lab-data-v1", {
          ordered: true,
          protocol: "lab-data-v1"
        });

        const offer = await leftPeer.createOffer();
        await leftPeer.setLocalDescription(offer);
        await waitForIceGatheringComplete(leftPeer);

        await rightPeer.setRemoteDescription(leftPeer.localDescription);
        const answer = await rightPeer.createAnswer();
        await rightPeer.setLocalDescription(answer);
        await waitForIceGatheringComplete(rightPeer);
        await leftPeer.setRemoteDescription(rightPeer.localDescription);

        await waitForOpen(sendChannel);

        if (generation !== connectGeneration) return;
        statusNode.textContent = "Local DataChannel is open";
        setConnected(true);
        log("Local peers connected over DTLS/SCTP.");
      } catch (error) {
        log("Connection failed: " + error.name + " " + error.message);
        closePeers();
      }
    });

    document.querySelector("#send-chat").addEventListener("click", async () => {
      try {
        const text = document.querySelector("#chat-text").value;
        const message = {
          version: 1,
          type: "chat.message",
          messageId: crypto.randomUUID(),
          payload: { text }
        };

        await sendData(JSON.stringify(message));
        log("Chat message sent.");
      } catch (error) {
        log("Send failed: " + error.message);
      }
    });

    document.querySelector("#send-invalid").addEventListener("click", async () => {
      try {
        await sendData(JSON.stringify({
          version: 1,
          type: "admin.grant",
          payload: { role: "admin" }
        }));
        log("Invalid message sent for receiver-side rejection test.");
      } catch (error) {
        log("Send failed: " + error.message);
      }
    });

    document.querySelector("#send-file").addEventListener("click", async () => {
      const file = document.querySelector("#file").files[0];
      if (!file) {
        fileState.textContent = "Choose a file first";
        return;
      }
      if (file.size < 1 || file.size > MAX_FILE_BYTES) {
        fileState.textContent = "Choose a non-empty file up to 1 MiB";
        return;
      }

      try {
        const transferId = crypto.randomUUID();
        const chunkCount = Math.ceil(file.size / CHUNK_SIZE);
        const bytes = await file.arrayBuffer();
        const digest = toHex(await crypto.subtle.digest("SHA-256", bytes));

        await sendData(JSON.stringify({
          version: 1,
          type: "file.start",
          transferId,
          name: file.name,
          size: file.size,
          chunkSize: CHUNK_SIZE,
          chunkCount,
          sha256: digest
        }));

        for (let index = 0; index < chunkCount; index += 1) {
          const start = index * CHUNK_SIZE;
          const end = Math.min(start + CHUNK_SIZE, file.size);
          const payload = new Uint8Array(bytes.slice(start, end));
          const frame = new Uint8Array(4 + payload.byteLength);

          new DataView(frame.buffer).setUint32(0, index, false);
          frame.set(payload, 4);
          await sendData(frame);
        }

        fileState.textContent = "Sent " + file.name;
        log("File chunks sent.");
      } catch (error) {
        fileState.textContent = "Transfer failed: " + error.message;
        log("File transfer failed.");
      }
    });

    function closePeers() {
      connectGeneration += 1;
      if (sendChannel && sendChannel.readyState !== "closed") sendChannel.close();
      if (receiveChannel && receiveChannel.readyState !== "closed") receiveChannel.close();
      if (leftPeer) leftPeer.close();
      if (rightPeer) rightPeer.close();

      sendChannel = null;
      receiveChannel = null;
      leftPeer = null;
      rightPeer = null;
      incomingTransfer = null;
      statusNode.textContent = "Disconnected";
      setConnected(false);
    }

    document.querySelector("#close").addEventListener("click", closePeers);
    window.addEventListener("pagehide", closePeers);
  </script>
</body>
</html>
```

### 10.2. Serve the file on localhost

Create `server.mjs`:

```javascript
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const server = createServer(async (request, response) => {
  const url = new URL(request.url, "http://localhost:8080");

  if (
    request.method !== "GET" ||
    !["/", "/datachannel-security-lab.html"].includes(url.pathname)
  ) {
    response.writeHead(404);
    response.end("Not found");
    return;
  }

  try {
    const html = await readFile("./datachannel-security-lab.html");
    response.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store"
    });
    response.end(html);
  } catch {
    response.writeHead(500);
    response.end("Lab file not found");
  }
});

server.listen(8080, "localhost", () => {
  console.log("Open http://localhost:8080");
});
```

Run server:

```bash
node server.mjs
```

### 10.3. Execute the lab

1. Open `http://localhost:8080`.
2. Click **Connect local peers** and wait for DataChannel to open.
3. Send a chat message; the content appears in the received area as plain text.
4. Click **Send invalid message**. The receiver must reject message type `admin.grant` because it is outside the allowlist.
5. Choose a file smaller than 1 MiB and click **Send file**.
6. The receiver verifies chunk ordering, total bytes, and SHA-256, then displays a download link.
7. Try selecting a file larger than 1 MiB; the lab must reject it before sending.
8. Click **Close** and confirm the channels/peer connections closed.

This lab only tests DataChannel loopback within the same browser. It does not test signaling authorization, TURN relays, SFUs, real peer identities, or application-level E2EE. The hash in the lab verifies integrity against metadata sent in the same session; it does not authenticate the sender.

### 10.4. Clean up the lab

Stop the Node server with Ctrl+C, close peer connections and tabs. Delete lab files from the test directory when no longer needed. Never send real files, sensitive data, or untrusted files through demo environments.

## 11. Testing DataChannel security

### 11.1. Test matrix

Run tests across browsers/versions in the support matrix and varied networks. Record channel states, message types/sizes, queue depths, and handling outcomes; never log raw payloads, file bytes, or private data.

| ID | Scenario | Expected result |
| --- | --- | --- |
| DC-01 | Send text while channel is not open | Application rejects; does not call send |
| DC-02 | Send schema-valid message | Receiver validates and handles matching type |
| DC-03 | Send malformed JSON | Receiver catches parse error without crashing |
| DC-04 | Send non-allowlisted type like admin.grant | Receiver rejects; no side effects occur |
| DC-05 | Send unsupported protocol version | Receiver rejects or negotiates version per design |
| DC-06 | Send message exceeding byte limit | Receiver rejects before deep processing |
| DC-07 | Send string containing HTML/script | Rendered as text; never executes |
| DC-08 | Send duplicate message ID | Deduplication prevents executing side effect twice |
| DC-09 | Send stale call ID/generation | Receiver rejects stale message |
| DC-10 | Ordered reliable channel | Messages on the same stream are processed in order |
| DC-11 | Unordered/partially reliable channel | Application tolerates gaps, reordering, or dropped messages |
| DC-12 | Send faster than network rate | Backpressure keeps queue within bounds |
| DC-13 | Channel closes while awaiting bufferedamountlow | Promise rejects cleanly; producer stops |
| DC-14 | Send payload exceeding maxMessageSize | Client handles send exception without crashing |
| DC-15 | Peer opens excessive DataChannels | Channel/stream caps and rate limits are enforced |
| DC-16 | File metadata declares oversized size | Receiver rejects before allocating buffers |
| DC-17 | Chunk out of sequence or wrong length | Transfer cancels and buffers are freed |
| DC-18 | File with mismatched SHA-256 | Receiver refuses to present file as valid transfer |
| DC-19 | Filename contains path separators/control characters | Display/download filename is sanitized |
| DC-20 | HTML/SVG file or spoofed MIME | File is not rendered inside trusted origin; attachment/isolation applied |
| DC-21 | User revoked mid-transfer | Server rejects new rights; client cancels transfer and closes channel per policy |
| DC-22 | Same-origin XSS reads/sends DataChannel | Threat model confirms XSS can manipulate endpoint; CSP/XSS defense curbs injection |
| DC-23 | DataChannel traverses SFU/gateway | Verify DTLS/SCTP termination points and server payload visibility |
| DC-24 | Reconnect after call ends | Stale generation and stale transfer IDs are rejected |
| DC-25 | Multiple concurrent producers sending | Single dispatcher/queue bounds bufferedAmount and memory |
| DC-26 | Browser tab frozen/discarded | Server lease/heartbeat cleans stale peer; does not rely solely on unload |

### 11.2. Inspecting with DevTools

In Chromium:

1. Open `chrome://webrtc-internals` before starting the connection.
2. Create the peer connection and DataChannel.
3. Observe PeerConnection state, SCTP transport, ICE candidate pair, and statistics.
4. Use DevTools Console to inspect `readyState`, `bufferedAmount`, `ordered`, `maxRetransmits`, `maxPacketLifeTime`, and `pc.sctp.maxMessageSize` where available.
5. Inspect signaling WebSockets under Network → WS if the app uses signaling.
6. Check whether logs/telemetry accidentally contain payloads, filenames, candidates, or sensitive user identifiers.

Firefox provides `about:webrtc` to inspect PeerConnections, DataChannels, and statistics depending on version. Never share internal dumps without redacting IPs, candidates, SDP, room IDs, and user metadata.

### 11.3. Checking queues and message sizes

Record `bufferedAmount` before/after burst tests. Confirm producers pause past the high-water mark and resume on `bufferedamountlow`. Test text and binary messages near application byte limits; do not measure character length alone because UTF-8 can take multiple bytes per character.

Check `pc.sctp.maxMessageSize` on supporting browsers; if unavailable, enforce a conservative application limit. Never rely on a single hardcoded number as a universal limit across all browsers and peers.

### 11.4. Browser automation

With Playwright, you can verify received content and channel states:

```javascript
await page.goto("http://localhost:8080");
await page.getByRole("button", { name: "Connect local peers" }).click();

await expect(page.locator("#status")).toContainText("open");

await page.getByRole("button", { name: "Send chat message" }).click();
await expect(page.locator("#received")).toContainText("Hello");

await page.getByRole("button", { name: "Send invalid message" }).click();
await expect(page.locator("#log")).toContainText("Unsupported message type");

await page.getByRole("button", { name: "Close" }).click();
await expect(page.locator("#status")).toContainText("Disconnected");
```

This is a test skeleton for the lab. When running browser automation, confirm localhost access, WebRTC support, and ICE loopback are permitted. Reset pages/contexts between tests to avoid leaking channel or transfer state from prior runs.

## 12. Common misconceptions

**"DataChannel is encrypted, so messages are trustworthy."** False. DTLS protects transport; peers can still send malicious, malformed, or unauthorized payloads.

**"Channel label or protocol proves who the peer is."** False. These are application-supplied metadata, not authentication.

**"CORS controls who can send DataChannel messages."** False. CORS applies to HTTP responses; peer authorization is governed by signaling and application protocols.

**"A reliable DataChannel guarantees business logic executes once."** False. Transport reliability does not replace ACKs, idempotency, deduplication, and business transactions.

**"An ordered channel orders every message across all channels."** False. Ordering applies per stream/channel; cross-channel and reconnect flows need application-level sequences.

**"bufferedAmount is the number of bytes received by the peer."** False. It is the byte count queued in the browser's send buffer; application ACKs are needed to confirm peer processing.

**"send() accepts arbitrarily large files."** False. Negotiated message limits and memory limits apply; chunking, backpressure, and quotas are required.

**"SHA-256 proves a file was sent by a trusted person."** False. Hashes verify content matches a digest; attackers can craft both a file and its matching digest. Authenticity requires identity/signatures.

**"Sender-provided MIME type is safe enough to open files."** False. Filenames and MIME types can be spoofed; content verification, attachment download, and isolation are required.

**"Peer-to-peer means no server ever reads the data."** False. Signaling always sees metadata; SFUs/gateways can terminate DTLS/SCTP and read payloads depending on architecture.

**"DataChannel is immune to XSS because it's encrypted."** False. XSS executing in the endpoint can read plaintext, send messages, and manipulate channels.

**"Closing the tab always cleans up the session immediately."** False. Browsers may freeze/discard tabs; servers need leases/heartbeats and timeouts to clean stale peers.

## 13. DataChannel security implementation checklist

Before release, verify:

1. **Peer identity:** bind peer connections to authenticated signaling identities; never trust labels/protocols.
2. **Authorization:** enforce room membership, roles, and per-message-type permissions.
3. **Protocol version:** include version, type allowlist, message ID, and call generation.
4. **Schema validation:** validate types, lengths, ranges, nested data, and total bytes.
5. **Safe rendering:** render text via safe DOM APIs; never pass payloads to HTML sinks.
6. **Transport:** understand DTLS/SCTP endpoints and where an SFU/gateway can read payloads.
7. **E2EE:** where needed, use vetted AEAD and key management; unique nonces and replay protection.
8. **Reliability:** choose ordered/reliable or partially reliable according to semantics.
9. **Acknowledgements:** use ACKs, bounded retries, idempotency, and deduplication for side effects.
10. **Message size:** respect maxMessageSize and application caps.
11. **Backpressure:** monitor bufferedAmount, high/low water marks, and serialize concurrent producers.
12. **Rate limit:** cap messages/second, channel count, queue depth, and processing time.
13. **File transfer:** verify consent, quotas, sequence, size, digest, and transfer timeouts.
14. **File handling:** sanitize filenames, distrust MIME types, never render peer HTML/SVG.
15. **Reconnect:** mint fresh generations and reject stale messages/transfers.
16. **Cleanup:** close channels, peer connections, queues, listeners, timers, and revoke object URLs.
17. **Signaling:** HTTPS/WSS, Origin validation, authentication, authorization, and CSRF defenses.
18. **XSS defense:** CSP, Trusted Types, safe DOM, and dependency controls.
19. **Observability:** log redacted state/errors/metrics; never log raw payloads, file bytes, or raw SDP.
20. **Abuse controls:** per-user/room quotas, bandwidth caps, and anomaly monitoring.
21. **Browser coverage:** test target browsers/versions, NAT/firewall networks, and real SFUs/gateways.
22. **Incident response:** ability to revoke peers, close rooms, halt transfers, and revoke credentials/capabilities.

## 14. Self-check questions

**Question 1.** Which transport layers does DataChannel run on?  
**Answer:** SCTP running over DTLS; DTLS is transported over the selected ICE path.

**Question 2.** Does DTLS authenticate user accounts?  
**Answer:** No. Applications must bind peer connections to identities authenticated via signaling.

**Question 3.** Are DataChannel labels and protocols credentials?  
**Answer:** No. They are merely application-chosen channel/subprotocol descriptors.

**Question 4.** Does CORS decide which peer can send messages?  
**Answer:** No. That is enforced by signaling authorization and the application protocol.

**Question 5.** Are DataChannels ordered and reliable by default?  
**Answer:** Yes, unless partially reliable options are configured.

**Question 6.** Can maxPacketLifeTime and maxRetransmits be set at the same time?  
**Answer:** No. Both options are mutually exclusive.

**Question 7.** What does bufferedAmount indicate?  
**Answer:** Bytes queued in the browser's send buffer; it does not prove the peer received or processed them.

**Question 8.** Why is backpressure necessary?  
**Answer:** So producers do not queue data faster than the network drains and grow memory/queues unboundedly.

**Question 9.** Where does maxMessageSize come from?  
**Answer:** From the max-message-size parameter negotiated in SCTP/SDP and exposed via RTCSctpTransport when available.

**Question 10.** Why should file transfers be chunked?  
**Answer:** To keep messages under size limits, control memory, track progress, retry, and support cancellation.

**Question 11.** Does SHA-256 prove the sender's identity?  
**Answer:** No. It verifies content matches a digest; authenticating the sender requires identity/signatures or another trust mechanism.

**Question 12.** Why are messageId and idempotency needed?  
**Answer:** To deduplicate retried messages and avoid executing side effects multiple times.

**Question 13.** Is an SFU always unable to read DataChannel payloads?  
**Answer:** No. Depending on architecture, an SFU/gateway can terminate transport and read payloads.

**Question 14.** What can same-origin XSS do with a DataChannel?  
**Answer:** Read plaintext messages, send messages as the user, manipulate channels, and access endpoint files.

**Question 15.** What should the application do when a peer is revoked mid-file-transfer?  
**Answer:** Server denies new rights; client cancels the transfer, frees buffers, and closes channels/peers per policy.

## 15. Key takeaways

DataChannel is a messaging API over SCTP/DTLS via an ICE path. DTLS secures data in transit; SCTP provides streams, ordering, reliability, and congestion control. These mechanisms do not authenticate accounts or authorize messages.

Bind peers to identities via signaling, validate every message, enforce type/version allowlists, cap bytes and rates, handle replay/idempotency, apply backpressure via bufferedAmount, and pick reliability matching semantics. For file transfers, enforce chunk framing, quotas, sequences, digests, consent, and treat files as untrusted content.

CSP/XSS defenses protect endpoints; signaling authorization controls rooms/peers; payload E2EE is needed only when the threat model requires protecting data from readable SFUs/gateways. When leaving a call, halt transfers, close channels/peers, and release all buffers/timers/listeners.

**DataChannel encrypts the pipe, while the application must protect the meaning, permissions, and lifecycle of every message.**

### References

- [MDN — RTCDataChannel](https://developer.mozilla.org/en-US/docs/Web/API/RTCDataChannel).
- [MDN — Using data channels](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API/Using_data_channels).
- [MDN — RTCPeerConnection.createDataChannel()](https://developer.mozilla.org/en-US/docs/Web/API/RTCPeerConnection/createDataChannel).
- [MDN — RTCSctpTransport](https://developer.mozilla.org/en-US/docs/Web/API/RTCSctpTransport).
- [W3C — WebRTC 1.0](https://www.w3.org/TR/webrtc/).
- [IETF RFC 8831 — WebRTC Data Channels](https://www.rfc-editor.org/rfc/rfc8831).
- [IETF RFC 8832 — WebRTC Data Channel Establishment Protocol (DCEP)](https://www.rfc-editor.org/rfc/rfc8832).
- [IETF RFC 8261 — SCTP over DTLS](https://www.rfc-editor.org/rfc/rfc8261).
- [IETF RFC 8841 — SDP Offer/Answer Procedures for SCTP over DTLS](https://www.rfc-editor.org/rfc/rfc8841).
- [IETF RFC 8827 — WebRTC Security Architecture](https://www.rfc-editor.org/rfc/rfc8827).
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html).
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).
