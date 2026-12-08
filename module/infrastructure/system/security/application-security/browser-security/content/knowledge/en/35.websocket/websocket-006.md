# Message payload validation: verifying data exchanged over WebSocket

WebSocket maintains a bidirectional connection for clients and servers to exchange messages after the handshake completes. An established connection does not mean every message sent over it is trustworthy. Clients can be modified via DevTools, same-origin scripts can be exploited via XSS, and any custom client can send malformed, oversized, or unauthorized action messages.

**Message payload validation** is the process of verifying that each message meets data contracts, resource limits, and business rules before the application processes it. The server must validate every message independently; client-side validation only improves UI ergonomics. A syntactically valid JSON message can still be invalid in terms of permissions, state, or business logic.

This lesson belongs to the **WebSocket** chapter, covering **Message payload validation**, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between browsers, origins, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish WebSocket handshakes, frames, and messages.
2. Build a message envelope with explicit type, version, request ID, and payload.
3. Validate text messages, JSON, and binary payloads before processing.
4. Use schema validation to restrict fields, data types, lengths, and values.
5. Add semantic validation, authentication, and authorization for each message.
6. Limit size, rate, nesting depth, and processing cost to mitigate DoS risks.
7. Handle invalid messages with appropriate close codes without leaking internal data.
8. Prevent XSS when displaying content received from WebSocket.
9. Design idempotency, sequencing, and replay protection for state-changing messages.
10. Test valid, schema-invalid, oversized, unauthorized, and binary payloads using DevTools.

## 2. WebSocket messages are an untrusted data boundary

WebSocket begins with an HTTP handshake, then transitions to the WebSocket protocol to exchange frames. A single message can span one or more frames; WebSocket libraries typically reassemble fragments into a complete message before passing the data up to the application API.

In the browser, the `message` event delivers data already decoded by the browser according to message type:

- Text messages usually appear as JavaScript strings.
- Binary messages appear as `Blob` or `ArrayBuffer` depending on `binaryType`.

On the server, the library may supply a `Buffer` or equivalent byte type along with a flag indicating whether the message is binary. Details depend on the library, but the application must explicitly specify whether the protocol accepts text, binary, or both.

### Handshake does not validate payloads

The handshake can authenticate the user, check Origin, and decide whether to accept the connection. Once the connection opens, every message remains fresh input and must be checked:

1. Is the message of a supported type?
2. Does the payload conform to the expected format and schema?
3. Are size and structure within bounds?
4. Is the current user permitted to perform the action?
5. Does business state permit the action at this moment?

Do not infer that because a connection is authenticated, every message from that connection is valid. Permissions can differ by room, resource, tenant, or action.

### Frames differ from messages

A frame is the unit of transmission at the protocol layer. A message is the application data received after related frames are reassembled. Payload limits should be enforced at the WebSocket server/library layer before the application parses or allocates further memory.

Do not write your own fragment reassembler if the WebSocket library already handles it. Use a maintained library and configure explicit message limits.

## 3. Designing the message contract

An easy-to-validate protocol should have a consistent envelope. Example:

```json
{
  "type": "chat.send",
  "version": 1,
  "requestId": "req_7f82a9c4",
  "payload": {
    "text": "Xin chào"
  }
}
```

Fields have distinct roles:

| Field | Purpose | Rules to apply |
| --- | --- | --- |
| type | Distinguishes action/message type | Accept only values in an allowlist. |
| version | Schema/protocol version | Support only deployed versions. |
| requestId | Correlates request/response and prevents duplicate processing | Bounded length/format; unique within appropriate scope. |
| payload | Message-type-specific data | Specific schema per type. |

Do not accept `userId`, `role`, `tenantId`, or permissions from payloads to determine identity. The server must retrieve the principal from the connection's authenticated session and check resource access server-side.

### Use discriminated message types

Instead of one large object with many optional fields, define each message type separately:

```json
{
  "type": "presence.update",
  "version": 1,
  "requestId": "req_7f82a9c5",
  "payload": {
    "status": "away"
  }
}
```

Two message type examples:

- chat.send: payload contains `text`.
- presence.update: payload contains `status`.

Each type accepts only the fields it requires. This reduces ambiguity and makes it straightforward for the server to enforce per-action validation and authorization.

### Versioning and unknown fields

The protocol must specify how unsupported versions and unknown fields are handled:

- Reject unsupported versions with an appropriate protocol/application error.
- For sensitive messages, prefer rejecting undefined fields with `additionalProperties: false`.
- If backward compatibility is needed, explicitly define which extension fields are allowed and how unknown fields are ignored.
- Never silently interpret unknown fields as new actions or permissions.

Do not change the meaning of an existing field across versions without a migration/compatibility plan.

## 4. Payload validation layers

Validation should proceed from cheap checks and resource caps first to semantic and permission checks later:

```mermaid
flowchart TD
    A["Receive WebSocket message"] --> B["Cap bytes / message type"]
    B --> C{"Valid text/binary type?"}
    C -->|No| X["Reject or close connection"]
    C -->|Yes| D["Decode and parse"]
    D --> E{"Valid syntax?"}
    E -->|No| X
    E -->|Yes| F["Schema validation"]
    F --> G{"Matches schema?"}
    G -->|No| X
    G -->|Yes| H["Semantic validation"]
    H --> I{"Valid business logic?"}
    I -->|No| Y["Return appropriate app error"]
    I -->|Yes| J["Authentication / authorization"]
    J --> K{"Authorized?"}
    K -->|No| Y
    K -->|Yes| L["Rate limit / replay / state checks"]
    L --> M["Process message"]
    M --> N["Send acknowledgement"]
```

Layers can be organized differently in code, but byte limits, schema checks, and authorization must never be skipped.

### 4.1. Size limits before parsing

Large payloads can consume memory and CPU during reception, decoding, parsing, or validation. Configuring max message size in the WebSocket server/library is the first line of defense.

Afterward, the application can re-check byte length against per-message-type limits. Use byte length rather than character count alone because UTF-8 can use multiple bytes per character.

### 4.2. Syntax checking

For text protocols using JSON, parsing can fail:

```js
function parseJsonMessage(raw) {
  try {
    return { ok: true, value: JSON.parse(raw) };
  } catch {
    return { ok: false, reason: 'invalid-json' };
  }
}
```

Never send raw exceptions or stack traces back to the client. Log sanitized error codes and request/connection IDs without logging sensitive payloads.

### 4.3. Schema validation

Schemas verify structure, data types, required fields, lengths, value ranges, and extra fields. JSON Schema is a popular choice; validators like Ajv can compile schemas and validate each message.

Example schema for two message types:

```js
const messageSchema = {
  oneOf: [
    {
      type: 'object',
      additionalProperties: false,
      required: ['type', 'version', 'requestId', 'payload'],
      properties: {
        type: { const: 'chat.send' },
        version: { const: 1 },
        requestId: {
          type: 'string',
          minLength: 8,
          maxLength: 64,
          pattern: '^[A-Za-z0-9_-]+$'
        },
        payload: {
          type: 'object',
          additionalProperties: false,
          required: ['text'],
          properties: {
            text: {
              type: 'string',
              minLength: 1,
              maxLength: 2000
            }
          }
        }
      }
    },
    {
      type: 'object',
      additionalProperties: false,
      required: ['type', 'version', 'requestId', 'payload'],
      properties: {
        type: { const: 'presence.update' },
        version: { const: 1 },
        requestId: {
          type: 'string',
          minLength: 8,
          maxLength: 64,
          pattern: '^[A-Za-z0-9_-]+$'
        },
        payload: {
          type: 'object',
          additionalProperties: false,
          required: ['status'],
          properties: {
            status: {
              enum: ['online', 'away']
            }
          }
        }
      }
    }
  ]
};
```

Compile the schema with Ajv:

```js
const Ajv = require('ajv');
const ajv = new Ajv({ allErrors: true });
const validateMessage = ajv.compile(messageSchema);

function validateSchema(message) {
  const valid = validateMessage(message);
  if (valid) return { ok: true };

  return {
    ok: false,
    errors: (validateMessage.errors || []).map((item) => ({
      path: item.instancePath,
      keyword: item.keyword
    }))
  };
}
```

The schema above sets bounds for `requestId`, `text`, and `status`, while rejecting undefined fields. In production, split schemas into separate modules and compile once at startup rather than recompiling per message.

Never put raw messages or user data into error logs. If diagnostics are required, log the controlled path/keyword and correlation ID.

### 4.4. Semantic validation

A message can pass schema validation while still violating business logic. Examples:

- `chat.send` has valid text, but the room is closed.
- `presence.update` requests a valid status, but the user's session has expired.
- `order.cancel` has a properly formatted ID, but the order is already completed.
- `cursor.move` has numeric coordinates, but they fall outside allowed bounds.

Semantic validation checks current state, business limits, cross-field relationships, and authoritative server data.

### 4.5. Per-message authorization

Handshake authentication determines which user owns the connection. Authorization must check whether that user is permitted to perform the action on the specific resource.

For example, do not trust a client-sent `roomId` merely because it is a valid string. The server must verify the principal belongs to that room before broadcasting messages.

## 5. Validating text messages in the browser

The browser WebSocket API receives messages via events:

```js
const socket = new WebSocket('wss://chat.example.test/ws');
socket.binaryType = 'arraybuffer';

socket.addEventListener('message', (event) => {
  console.log(typeof event.data, event.data);
});
```

Text frames typically yield strings. Binary frames are represented according to `binaryType`. Applications must check data type before parsing.

### Byte limits and JSON parsing

Client example handling JSON text:

```js
const MAX_MESSAGE_BYTES = 64 * 1024;

function getTextByteLength(value) {
  return new TextEncoder().encode(value).byteLength;
}

function parseIncomingText(raw) {
  if (typeof raw !== 'string') {
    return { ok: false, reason: 'unexpected-message-type' };
  }

  if (getTextByteLength(raw) > MAX_MESSAGE_BYTES) {
    return { ok: false, reason: 'message-too-large' };
  }

  try {
    return { ok: true, value: JSON.parse(raw) };
  } catch {
    return { ok: false, reason: 'invalid-json' };
  }
}
```

Client-side limits avoid unnecessary processing, but the browser has already received the message and passed it to JavaScript before the handler runs. Therefore, limits must be enforced at the server/network library before parsing and allocating large structures.

### Validating received messages

```js
socket.addEventListener('message', (event) => {
  const parsed = parseIncomingText(event.data);

  if (!parsed.ok) {
    console.warn('Rejected server message:', parsed.reason);
    return;
  }

  const message = parsed.value;
  if (!validateServerMessage(message)) {
    console.warn('Server message did not match the client schema.');
    return;
  }

  handleServerMessage(message);
});
```

`validateServerMessage` represents a compiled validator matching the schema supported by the client. Client validation prevents UI bugs and malformed data; the server remains the authority deciding whether incoming messages are accepted.

### Never insert message text directly into HTML

Payloads can contain HTML or scripts. When displaying chat messages, use a text sink:

```js
function appendChatText(container, text) {
  const item = document.createElement('p');
  item.textContent = text;
  container.append(item);
}
```

Do not assign message data to `innerHTML` or unsanitized HTML templates. JSON parsing and schema validation do not stop XSS; a valid string can still carry dangerous markup.

## 6. Validating outbound client messages

Clients should validate before sending to improve UX, but this must never be treated as a security boundary.

```js
const MAX_OUTBOUND_BYTES = 16 * 1024;
const MAX_BUFFERED_BYTES = 256 * 1024;

function sendChatMessage(socket, text, requestId) {
  const message = {
    type: 'chat.send',
    version: 1,
    requestId,
    payload: { text }
  };

  if (typeof text !== 'string' ||
      text.length < 1 ||
      text.length > 2000) {
    throw new TypeError('Message text is outside allowed limits.');
  }

  const raw = JSON.stringify(message);
  const byteLength = new TextEncoder().encode(raw).byteLength;

  if (byteLength > MAX_OUTBOUND_BYTES) {
    throw new RangeError('Message is too large.');
  }

  if (socket.readyState !== WebSocket.OPEN) {
    throw new Error('WebSocket is not open.');
  }

  if (socket.bufferedAmount > MAX_BUFFERED_BYTES) {
    throw new Error('WebSocket send queue is full.');
  }

  socket.send(raw);
}
```

`bufferedAmount` is the amount of data queued to send but not yet transmitted. Capping the queue keeps the client from flooding messages over slow networks. The server must still enforce independent rate limits and message caps.

Never take `requestId` or user identity from untrusted data to grant permissions. Request IDs are used only for correlation/deduplication; the server must validate and scope them appropriately.

## 7. Validating binary payloads

WebSocket can transmit binary data as `ArrayBuffer`, `TypedArray`, or `Blob`. If the protocol accepts only JSON text, the server should reject binary messages rather than guessing how to decode them.

If the application requires a binary protocol, explicitly define:

- Magic bytes or protocol identifier.
- Version.
- Message type.
- Lengths of each section and byte order (endianness).
- Total and per-field size limits.
- How trailing bytes, missing bytes, or unsupported fields are handled.
- How actual contents such as images, audio, or files are verified.

### Safe binary reading

Example client receiving an `ArrayBuffer` and validating sizes before decoding:

```js
const MAX_BINARY_BYTES = 64 * 1024;

function inspectBinaryMessage(data) {
  if (!(data instanceof ArrayBuffer)) {
    return { ok: false, reason: 'expected-array-buffer' };
  }

  if (data.byteLength > MAX_BINARY_BYTES) {
    return { ok: false, reason: 'message-too-large' };
  }

  if (data.byteLength < 4) {
    return { ok: false, reason: 'header-too-short' };
  }

  const view = new DataView(data);
  const protocolVersion = view.getUint8(0);
  const messageType = view.getUint8(1);
  const payloadLength = view.getUint16(2, false);

  if (protocolVersion !== 1) {
    return { ok: false, reason: 'unsupported-version' };
  }

  if (payloadLength !== data.byteLength - 4) {
    return { ok: false, reason: 'invalid-payload-length' };
  }

  return {
    ok: true,
    messageType,
    payload: new Uint8Array(data, 4, payloadLength)
  };
}
```

This illustrates a sample format: one byte for version, one byte for type, and two bytes for big-endian payload length. Production protocols must explicitly define bounds and semantics for every message type.

### Validating file/image payloads

If binary messages carry files or images:

- Do not trust client-supplied filenames, MIME types, or declared sizes.
- Inspect magic bytes and parse using an appropriate library.
- Cap decompressed size and element counts.
- Watch out for images with huge pixel dimensions despite small compressed file sizes.
- Never execute or deserialize formats capable of code execution.
- Store files outside the web root or in object storage with proper access controls.

A small compressed payload can expand enormously. Transport byte limits do not replace decompressed size limits or parsing cost caps.

## 8. Server-side validation is mandatory

Clients can be tampered with, bypassed, or replaced entirely. Users can send WebSocket messages with custom scripts, testing tools, or non-browser clients. Therefore, all security rules must be enforced on the server.

Node.js example with the `ws` library:

```js
const { WebSocketServer, WebSocket } = require('ws');
const Ajv = require('ajv');

const MAX_MESSAGE_BYTES = 64 * 1024;
const wss = new WebSocketServer({
  port: 8080,
  maxPayload: MAX_MESSAGE_BYTES,
  perMessageDeflate: false
});

const ajv = new Ajv({ allErrors: true });
const validateMessage = ajv.compile(messageSchema);

function closeWithPolicyError(socket, code, reason) {
  if (socket.readyState === WebSocket.OPEN) {
    socket.close(code, reason);
  }
}

wss.on('connection', (socket, request) => {
  const principal = getAuthenticatedPrincipal(request);

  if (!principal) {
    closeWithPolicyError(socket, 1008, 'Authentication required');
    return;
  }

  socket.on('message', async (data, isBinary) => {
    if (isBinary) {
      closeWithPolicyError(socket, 1003, 'Text messages only');
      return;
    }

    if (data.length > MAX_MESSAGE_BYTES) {
      closeWithPolicyError(socket, 1009, 'Message too large');
      return;
    }

    let raw;
    try {
      raw = new TextDecoder('utf-8', {
        fatal: true
      }).decode(data);
    } catch {
      closeWithPolicyError(socket, 1007, 'Invalid UTF-8 data');
      return;
    }

    let message;
    try {
      message = JSON.parse(raw);
    } catch {
      closeWithPolicyError(socket, 1008, 'Invalid JSON message');
      return;
    }

    if (!validateMessage(message)) {
      closeWithPolicyError(socket, 1008, 'Invalid message schema');
      return;
    }

    try {
      const allowed = await authorizeMessage(principal, message);
      if (!allowed) {
        closeWithPolicyError(socket, 1008, 'Message not permitted');
        return;
      }

      await handleMessage(principal, message);
    } catch {
      closeWithPolicyError(socket, 1011, 'Message processing failed');
    }
  });
});
```

This is an illustrative skeleton for Node.js and `ws`; `getAuthenticatedPrincipal`, `authorizeMessage`, and `handleMessage` must be implemented by your application. In production setups, authentication must complete per handshake/session policy and the principal must be bound reliably to the connection. Never read the principal from client-sent fields. The example separates unauthorized outcomes (1008) from internal processing failures (1011).

`maxPayload` caps message size at the library layer before the application callback runs. Checking `data.length` is defense-in-depth. If using another library, locate the equivalent option to limit messages before parsing.

`perMessageDeflate: false` disables message compression in the example. Enable compression only after assessing CPU/memory cost, decompressed size, and risks involving secrets; do not enable it by default on every connection.

### UTF-8 and JSON validation

For text messages, data must be valid text per the protocol. For example, using `TextDecoder` in `fatal` mode rejects invalid UTF-8 byte sequences. Even if the server library already validates UTF-8 at the protocol layer, you must still handle JSON parsing and schema errors.

Never blindly convert binary to strings. A binary payload can contain invalid bytes or data outside the text protocol.

## 9. Semantic validation, permissions, and state

A schema only answers whether the data has the right shape. The server must also verify whether the message is allowed in the current context.

Example `chat.send`:

1. Principal is authenticated and the session has not expired.
2. Principal is a member of the requested room.
3. The room is active and the user is not muted/banned.
4. Text meets business limits and rate limits.
5. Request ID has not already been processed within the deduplication window.
6. The server attaches sender identity from the principal, never taking a client-declared name/role.

### Never trust client-sent IDs

A properly formatted ID does not mean the user has permission to access that resource. For every `roomId`, `documentId`, `accountId`, or `tenantId`, the server must verify ownership/membership against the authenticated principal.

### Never trust timestamps and roles from payloads

Clients can alter timestamps, roles, prices, balances, or statuses. If business logic needs a timestamp, the server generates it. If it needs a role, the server reads it from the session/database. If it needs a price or balance, the server loads authoritative data.

### Idempotency and replay

A client may resend the same message due to retries, reconnects, or intentional replay. For state-changing messages:

- Use a `requestId`/idempotency key unique within the user/action scope.
- Store the processing outcome or consumed status on the server.
- Check sequence/version if the protocol requires ordering.
- Set a TTL on the deduplication table and bound the number of retained IDs.
- Never use `requestId` as a secret or proof of authorization.

### State machine

A valid message may be invalid in the current state. For example, `order.confirm` is allowed only while the order is in `pending` state. Validate state transitions on the server and perform updates inside transactions to prevent race conditions.

## 10. Resource limits and DoS protection

Validation is not limited to data types. A payload can satisfy a schema yet still consume excessive resources.

### Limits to enforce

| Limit | Example control | Purpose |
| --- | --- | --- |
| Message bytes | Cap total message size on the server | Prevents oversized payloads. |
| Field length | `maxLength` for text/IDs | Avoids massive strings. |
| Array/object size | `maxItems`, `maxProperties` | Reduces traversal and storage cost. |
| Nesting depth | Cap parser/schema depth or use flat formats | Prevents deeply nested objects. |
| Numeric range | `minimum`/`maximum`, finite numbers | Prevents out-of-range values and business overflows. |
| Message rate | Token bucket per connection/user/IP | Prevents spam and CPU exhaustion. |
| Concurrent work | Limit in-flight tasks | Prevents unbounded queues. |
| Send queue | Monitor `bufferedAmount` and server backpressure | Prevents accumulation of unsent data. |
| Decompression | Cap decompressed size and consider disabling compression | Mitigates decompression bombs. |

### Avoid expensive validators

- Compile schemas once and reuse them.
- Avoid complex regexes vulnerable to catastrophic backtracking.
- Do not parse payloads multiple times.
- Do not run unbounded database queries for every field.
- Enforce depth/size limits before running business logic.
- Set timeouts or budgets for asynchronous tasks.

### Per-action rate limiting

Not all message types need the same limits. `presence.update` can be coalesced and tightly capped; `chat.send` has per-user/room quotas; control messages may require separate limits.

Rate limits must be enforced on the server. Client throttling only prevents accidental bursts; it does not stop malicious clients.

## 11. Error handling and WebSocket close codes

The server can return an application error inside a message envelope or close the connection if the payload severely violates protocol/policy. Choose consistent behavior:

| Close code | Standard name | When to consider |
| --- | --- | --- |
| 1002 | Protocol Error | WebSocket protocol violation. |
| 1003 | Unsupported Data | Server rejects data type, e.g., accepts only text but client sends binary. |
| 1007 | Invalid frame payload data | Payload data invalid by encoding/format. |
| 1008 | Policy Violation | Message violates policy/schema/usage rules. |
| 1009 | Message Too Big | Message exceeds size limit. |
| 1011 | Internal Error | Server encountered an internal error preventing further processing. |

Close reasons should be brief and never contain stack traces, queries, tokens, PII, or internal schema details. Some close codes are reserved and must not be sent arbitrarily by applications; use only valid codes per the WebSocket protocol.

### Business errors do not always require closing the socket

For a structurally valid message rejected due to missing permissions or business state, the server can return an application error:

```json
{
  "type": "error",
  "version": 1,
  "requestId": "req_7f82a9c4",
  "payload": {
    "code": "NOT_ALLOWED",
    "message": "Operation not permitted."
  }
}
```

Do not disclose whether a resource exists if doing so creates an enumeration risk. Use stable error codes for clients and controlled details in server logs.

### Avoid error-response loops

If a client sends a malformed message and the server returns a schema-invalid error message, the client might send an error back and create a loop. Define the error envelope clearly, cap repeated errors, and never reply endlessly to error messages.

## 12. Payload validation does not mean content sanitization

Schema validation verifies the shape of data. It does not make strings safe to insert into HTML, SQL, shells, or logs.

For example, the following text is still a valid string:

```text
<img src=x onerror=alert(1)>
```

If the application puts this string into `innerHTML`, it can create DOM XSS. When displaying text messages, use `textContent` or default framework escaping. If the product needs to support rich text/HTML, use a maintained sanitizer with a strict allowlist and never write custom regexes to filter HTML.

Principles:

- Validate schema and business rules on the server.
- Encode/escape on output for the target context.
- Never rely on JSON parsing as an XSS defense.
- Never concatenate messages into SQL/commands/logs without parameterized/structured APIs.
- Never merge untrusted objects into permission objects or sensitive configurations.
- For objects with dynamic fields, guard dangerous keys and permit only defined properties.

## 13. Validating messages by content type

### Chat/text

- Limit length by both bytes and characters.
- Specify rules for empty strings, whitespace, and Unicode normalization if business logic requires.
- Limit sending frequency.
- Store sender identity from the principal.
- Escape when rendering.

### Presence/typing

- Accept only supported status enums.
- Never accept arbitrary user IDs to change someone else's presence.
- Coalesce rapid updates and rate-limit.
- Expire presence states using a server-side TTL.

### Command/event

- Use a type allowlist.
- Check authorization and state transitions.
- Require `requestId`/idempotency for write actions.
- Never execute arbitrary function names or commands extracted from payloads.

### Binary/file

- Accept binary only when required by the protocol.
- Cap total bytes and decompressed sizes.
- Validate magic bytes, structure, and actual contents.
- Never trust client-provided filenames/MIME types.
- Store files with isolated access permissions and never serve directly from the web root without controls.

## 14. Practice: validating WebSocket payloads

Practice on localhost or an authorized lab/staging environment. Use fake accounts, rooms, and content; never send test payloads to production WebSockets.

### 14.1. Send a valid message

In the lab page's Console:

```js
const socket = new WebSocket('ws://localhost:8080');

socket.addEventListener('open', () => {
  const message = {
    type: 'chat.send',
    version: 1,
    requestId: 'req_demo_0001',
    payload: {
      text: 'Xin chào từ lab'
    }
  };

  socket.send(JSON.stringify(message));
});
```

Observe the server receiving the text message, parsing JSON, passing schema validation, and processing under the authenticated principal.

### 14.2. Test schema error

Send a message missing a required field:

```js
socket.send(JSON.stringify({
  type: 'chat.send',
  version: 1,
  requestId: 'req_demo_0002',
  payload: {}
}));
```

Expected: the schema validator rejects because `payload` is missing `text`. The server does not invoke the business handler.

### 14.3. Test disallowed field

```js
socket.send(JSON.stringify({
  type: 'chat.send',
  version: 1,
  requestId: 'req_demo_0003',
  userId: 'another-user',
  payload: {
    text: 'Payload with extra schema field'
  }
}));
```

Expected: the validator rejects `userId` because the envelope disallows this field. Sender identity is always determined from the server-side principal.

### 14.4. Test unsupported message type

```js
socket.send(JSON.stringify({
  type: 'admin.deleteAll',
  version: 1,
  requestId: 'req_demo_0004',
  payload: {}
}));
```

Expected: the server rejects the type because it is not in the allowlist. No dynamic handler is invoked based on an arbitrary type string.

### 14.5. Test malformed JSON

```js
socket.send('{"type":"chat.send",');
```

Expected: parsing fails, and the server does not proceed to schema or business handlers. The server may close the connection with an appropriate close code per policy.

### 14.6. Test oversized payload

```js
const oversized = {
  type: 'chat.send',
  version: 1,
  requestId: 'req_demo_0005',
  payload: {
    text: 'x'.repeat(100000)
  }
};

socket.send(JSON.stringify(oversized));
```

Expected: the server-side message size limit blocks the payload before deep application parsing/validation. Do not test sizes meant to exhaust memory; use a small lab limit and verify close/error behavior.

### 14.7. Test unauthorized access

Log in as lab account A and send a message to a room A does not belong to. Change `roomId` in the payload to an unauthorized room. Expected: the server checks membership and rejects, even though the payload passes schema validation.

### 14.8. Test binary

If the server accepts only text, send an `ArrayBuffer`:

```js
const bytes = new Uint8Array([1, 2, 3, 4]);
socket.send(bytes);
```

Expected: the server rejects binary with an explicit policy, such as close code 1003. If the protocol supports binary, run dedicated tests for version/header/length and payload parsers.

### 14.9. Test UI XSS defense

Send mock text containing an HTML string:

```js
socket.send(JSON.stringify({
  type: 'chat.send',
  version: 1,
  requestId: 'req_demo_0006',
  payload: {
    text: '<img src=x onerror=alert(1)>'
  }
}));
```

Expected: the message renders as plain text without creating an image element or executing event handlers. Use `textContent` in the lab's renderer.

### 14.10. Test rate limit and replay

Send a small burst of messages in succession in the lab environment to observe frequency limits. Resend the same request ID for a write operation and confirm the server deduplicates or returns the cached result. Never run flood tests or stress tests against shared environments without an approved test scope.

### 14.11. Evidence to retain

| Evidence | Verification goal |
| --- | --- |
| Valid message | Valid message passes schema and handler. |
| Invalid schema | Missing/extra fields are rejected. |
| Unknown type | Unlisted types are never executed. |
| Invalid JSON | Parser halts before business logic. |
| Oversized payload | Server caps bytes and handles oversized messages. |
| Authorization | User cannot send to unauthorized rooms/resources. |
| Binary handling | Binary is rejected or parsed per defined protocol. |
| XSS rendering | Message content renders as text. |
| Rate/replay | Rate limiting and deduplication work for required actions. |

## 15. Common mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Validating only in the browser | Clients can be modified or bypassed | Validate independently on the server. |
| JSON parse succeeds but handler errors | Missing schema/semantic validation | Check type, fields, value ranges, and business state. |
| Messages contain arbitrary userId/role | Trusting identity/permissions from payloads | Derive principal from session and authorize each action. |
| Large payloads spike CPU/memory | Missing max payload or structural bounds | Cap at the library layer before parsing, then cap fields/depth/rate. |
| Valid strings cause XSS | Confusing schema validation with output sanitization | Use `textContent`/context-aware escaping. |
| Caches/queues hold stale messages | Missing lifecycle and replay management | Use expiry, request IDs, sequencing, and cleanup. |
| Binary parsed as UTF-8 | Missing message type checks | Separate text/binary protocols and validate headers/lengths. |
| Slow validator | Recompiling schemas per message or expensive regexes | Compile once, bound inputs, and avoid dangerous regexes. |
| Clients re-trigger operations | Non-idempotent retries | Use idempotency keys and server-side deduplication. |
| Close reason leaks internals | Returning stack traces/schema details to clients | Use generic reasons; log details in controlled server logs. |

## 16. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Protocol | Does the message envelope clearly define type/version/requestId? | Contract is versioned and documented. |
| Message size | Is there a byte limit on the WebSocket server? | Oversized payloads are blocked before parsing. |
| Type | Does the server maintain a message type allowlist? | No dispatching via arbitrary function/command names. |
| Schema | Are required, type, enum, length, range, and `additionalProperties` policies enforced? | Validators are compiled once and reused. |
| Semantic | Are state and cross-field relationships verified? | Schema-valid but business-invalid messages are rejected. |
| Authentication | Is the principal bound from an authenticated handshake/session? | Never take user/role from payloads. |
| Authorization | Does every message check permissions on the resource? | Membership/ownership verified server-side. |
| Binary | Does the protocol define version, length, type, and a safe parser? | Malformed binary is rejected early. |
| Rate limit | Are quotas enforced per user/connection/type? | Message floods and concurrent work are bounded. |
| Replay | Do write actions have request ID/idempotency and sequencing when needed? | Retries do not cause duplicate execution. |
| Output | Are messages encoded when rendered? | Never pass untrusted strings to HTML sinks. |
| Errors | Are close codes and error envelopes consistent? | Never leak tokens, PII, or stack traces. |
| Observability | Are correlation ID, type, and validation results logged without sensitive payloads? | Investigations are possible without creating data leaks. |
| Testing | Have valid, malformed, oversized, unauthorized, binary, and replay cases been tested? | Evidence exists from lab/staging. |

## 17. Self-check questions

1. Why does a successful handshake not mean subsequent WebSocket messages are trustworthy?
2. How does a frame differ from a message at the protocol layer?
3. Why is a message envelope with type, version, and request ID needed?
4. How does schema validation differ from semantic validation and authorization?
5. Why must the server cap message size before parsing JSON?
6. How does the browser WebSocket API represent text and binary messages?
7. Why is `additionalProperties: false` useful for sensitive messages?
8. Why does a valid JSON schema not prevent XSS when rendering content?
9. In what situations are close codes 1003, 1007, 1008, and 1009 typically used?
10. How do authentication, authorization, rate limiting, and idempotency combine to process messages safely?

**Completion criteria:** learners can define a message contract, validate text/JSON/binary payloads, limit payload size and processing cost, verify schema/semantics/permissions on the server, handle errors properly, prevent XSS during rendering, and verify valid, malformed, oversized, unauthorized, and replay cases in a lab environment.
