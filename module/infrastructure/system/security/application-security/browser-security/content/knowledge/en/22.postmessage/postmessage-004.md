# Structured Clone: Copying Data Between Browser Contexts

When a window sends data to an iframe, a worker, or another window using `postMessage()`, the browser does not pass the raw JavaScript object residing in the sender's memory. It uses the **structured clone algorithm** to serialize the data structure into a transferable representation and then creates a corresponding copy on the receiving side. This mechanism is also used by APIs such as `structuredClone()`, `Worker.postMessage()`, `BroadcastChannel`, and `IndexedDB`.

Structured clone supports more JavaScript data types and platform objects than JSON, can preserve reference relationships, and handles cyclic structures. However, not every JavaScript value can be cloned; custom prototypes, descriptors, and object behaviors are not preserved. When passing data across origins, a clone does not become trustworthy data merely because the browser created it.

This lesson belongs to the **postMessage** chapter within **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origins, cookies, and web applications; understanding the Same-Origin Policy, CORS, and isolation mechanisms; and practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and empirical behavior verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the two serialize/deserialize phases of structured clone.
2. Explain why objects are cloned into a new graph, even with circular references.
3. Identify cloneable data types and values that cause `DataCloneError`.
4. Distinguish cloning from transferring, especially with `ArrayBuffer` and `MessagePort`.
5. Explain the behavior of prototypes, property descriptors, getters, and `RegExp.lastIndex`.
6. Use `structuredClone()` and `postMessage()` appropriately.
7. Verify message schema, origin, source, and permissions before processing.
8. Identify risks when using `SharedArrayBuffer`, transferables, and untrusted data.

## 2. What Problem Does Structured Clone Solve?

A JavaScript object is an in-memory structure within a realm. An object can hold references to other objects, multiple properties pointing to the same object, or circular references back to itself. Another window or worker cannot directly receive the same object reference as if two contexts shared a single JavaScript heap.

Structured clone creates a copy of data that can be reconstructed on the receiving side:

1. The browser traverses the object graph and serializes supported types.
2. When a transfer is requested, the browser transfers ownership of the specified transferables.
3. The message is queued for asynchronous processing on the receiving side.
4. The browser deserializes the data into new objects in the receiving realm.

```mermaid
flowchart LR
    A["Sending context<br/>JavaScript object graph"] --> B["Structured serialize"]
    B --> C["Message queue / transfer"]
    C --> D["Structured deserialize"]
    D --> E["Receiving context<br/>New object graph"]
    A -. "Clone: independent data" .-> E
```

With ordinary cloning, the object on the receiving side has its own identity. Mutating the cloned object does not mutate the original object. An important exception is `SharedArrayBuffer`: contexts can view the same shared memory region if the environment meets security requirements.

### Where Is Structured Clone Used?

| API | How structured clone is used |
| --- | --- |
| window.postMessage() | Sends data between windows, iframes, or popups. |
| Worker.postMessage() / MessagePort.postMessage() | Sends data to a worker or over a message port. |
| BroadcastChannel.postMessage() | Broadcasts data to contexts participating in the same channel. |
| structuredClone(value) | Creates a deep copy of a value within the same context. |
| IndexedDB | Stores and retrieves values belonging to the structured-cloneable group. |

Details on supported data types and transferables can depend on the browser engine and API type. When building features requiring cross-browser support, check the target browser matrix.

## 3. Cloning Object Graphs, Not Just Copying Independent Properties

Structured clone tracks objects already visited during serialization. As a result, it preserves reference relationships and handles cyclic structures.

### Circular References

Example self-referencing object:

```js
const original = {
  name: 'document'
};
original.self = original;

const copy = structuredClone(original);

console.log(copy !== original); // true
console.log(copy.self === copy); // true
```

The new object has a different identity from the original object, but the circular relationship inside the copy is preserved.

### Two Properties Pointing to the Same Object

```js
const shared = { id: 7 };
const original = {
  first: shared,
  second: shared
};

const copy = structuredClone(original);

console.log(copy.first === copy.second); // true
console.log(copy.first === shared); // false
```

The copy still has one shared object for both `first` and `second`; it does not create two independent copies for the same source object.

### Relationship Between Typed Arrays and ArrayBuffer

If multiple views reference the same `ArrayBuffer`, cloning preserves the buffer-sharing relationship within the cloned graph:

```js
const buffer = new ArrayBuffer(16);
const bytes = new Uint8Array(buffer, 0, 8);
const words = new Uint16Array(buffer, 4, 4);

const copy = structuredClone({ buffer, bytes, words });

console.log(copy.bytes.buffer === copy.buffer); // true
console.log(copy.words.buffer === copy.buffer); // true
console.log(copy.buffer !== buffer); // true
```

This is one reason structured clone is useful for complex binary data: it preserves relationships among views within the object graph.

## 4. Commonly Cloneable Data Types

Structured clone supports primitives and many built-in/platform objects. Common categories:

| Category | Examples |
| --- | --- |
| Primitive | null, undefined, boolean, number, string, bigint. |
| Objects and collections | Plain objects, arrays, Map, Set. |
| Dates and expressions | Date, RegExp. |
| Binary memory | ArrayBuffer, DataView, typed arrays such as Uint8Array, Float32Array. |
| Shared memory | SharedArrayBuffer in environments meeting security requirements and support. |
| Files and media | Blob, File, ImageData, ImageBitmap, and certain other media objects. |
| Platform objects | Certain DOMException, Error types, and platform objects with defined serialization steps. |

This list is not a guarantee that every browser or every API has identical support. A platform object is cloneable only if the web standard defines serialization steps for that type and the browser implements them.

### Map and Set

`Map` and `Set` preserve their types and elements:

```js
const original = {
  roles: new Set(['reader', 'editor']),
  labels: new Map([
    ['vi', 'Xin chào'],
    ['en', 'Hello']
  ])
};

const copy = structuredClone(original);

console.log(copy.roles instanceof Set); // true
console.log(copy.labels instanceof Map); // true
console.log(copy.labels.get('vi')); // Xin chào
```

This is a notable difference from JSON serialization, which does not directly represent `Map` and `Set` in a type-preserving way.

### Date and RegExp

```js
const original = {
  createdAt: new Date('2026-01-15T10:30:00Z'),
  pattern: /browser-security/gi
};

const copy = structuredClone(original);

console.log(copy.createdAt instanceof Date); // true
console.log(copy.createdAt.toISOString());
console.log(copy.pattern instanceof RegExp); // true
```

Note: `RegExp.lastIndex` is not preserved as the execution state of the regular expression. If the application depends on the current match index, pass that value separately and restore it intentionally.

## 5. Non-Cloneable Values

Not every JavaScript value has a suitable representation for structured clone. Common examples:

| Value | Cloneable? | Reason/Note |
| --- | --- | --- |
| Function | No | Executable code and lexical closures are not serialized. |
| Symbol | No | Symbol values are not structured-cloneable. |
| DOM Node | No | Nodes are bound to a specific document and DOM state. |
| WeakMap, WeakSet | No | Weak reference semantics cannot be reconstructed like regular collections. |
| Proxy | No | Proxies have traps and custom behaviors that are not serialized. |
| Certain platform objects | Depends on type | Supported only if the standard defines how to serialize them. |

Example:

```js
const value = {
  id: 1,
  callback() {
    console.log('hello');
  }
};

try {
  structuredClone(value);
} catch (error) {
  console.log(error.name); // DataCloneError
}
```

When an unsupported value appears in the graph to be serialized, the operation can fail with `DataCloneError`. Do not rely on the browser silently skipping non-cloneable fields.

### Do Not Send Functions to Ask Another Context to Execute Them

Instead of sending a callback:

```js
worker.postMessage({
  callback: () => calculateResult()
});
```

the system should send a data-only message:

```js
worker.postMessage({
  type: 'calculate',
  payload: {
    input: [4, 8, 12]
  }
});
```

The worker receives the message, checks type and schema, and then calls a function already defined in the worker's own code. The message selects an allowlisted operation; it does not carry arbitrary code to execute.

## 6. Prototypes and Property Descriptors Are Not Preserved

Structured clone focuses on data; it does not fully recreate JavaScript object behavior.

### Custom Classes Do Not Keep Their Prototype

```js
class Account {
  constructor(id, label) {
    this.id = id;
    this.label = label;
  }

  display() {
    return this.id + ': ' + this.label;
  }
}

const original = new Account(42, 'demo');
const copy = structuredClone(original);

console.log(copy.id); // 42
console.log(copy instanceof Account); // false
console.log(typeof copy.display); // undefined
```

Data properties can be cloned, but custom prototype chains and class methods are not recreated. The received object is not an `Account` instance in the original sense.

If a domain object needs to be reconstructed, send a DTO (Data Transfer Object) with a clear schema and call a constructor/factory on the receiving side after validation:

```js
function accountFromMessage(data) {
  if (
    !data ||
    !Number.isInteger(data.id) ||
    typeof data.label !== 'string'
  ) {
    throw new TypeError('Invalid Account payload');
  }

  return new Account(data.id, data.label);
}
```

### Descriptors and Accessors Are Not Preserved

Structured clone does not preserve `writable`/`configurable`/`enumerable` flags, getters/setters, or custom property descriptors. For enumerable properties of ordinary objects, the values are read for serialization and reconstructed as ordinary data properties.

Example:

```js
const original = {};
Object.defineProperty(original, 'secretLabel', {
  value: 'internal',
  enumerable: true,
  writable: false,
  configurable: false
});

const copy = structuredClone(original);
const descriptor = Object.getOwnPropertyDescriptor(copy, 'secretLabel');

console.log(descriptor.value); // internal
console.log(descriptor.writable); // true
console.log(descriptor.configurable); // true
```

Getters can be invoked when property values are read during serialization. Therefore, avoid passing arbitrary objects with side-effecting getters or untrusted Proxies; create a new plain data object containing only the required fields.

### Special States Are Not Necessarily Preserved

Beyond prototypes and descriptors:

- `RegExp.lastIndex` is not preserved.
- Class methods and private fields are not recreated.
- Non-enumerable or symbol-keyed properties should not be used as communication data.
- Certain built-ins have internal states serialized according to type-specific rules.

Design messages as a stable data schema rather than relying on cloning to preserve object behavior.

## 7. DataCloneError and Error Handling

`DataCloneError` typically occurs when the graph contains an unserializable value, the transfer list is invalid, or a transferable is not permitted to be transferred in the current context.

Example error caused by a function:

```js
try {
  window.postMessage(
    { type: 'update', handler: () => {} },
    location.origin
  );
} catch (error) {
  if (error.name === 'DataCloneError') {
    console.error('Message contains non-cloneable data');
  } else {
    throw error;
  }
}
```

In `postMessage`, serialization happens during the API call; serialization errors can be thrown synchronously right at the call site. Receiving and processing the message happens asynchronously via the `message` event.

Do not catch all errors and ignore them. Distinguish among:

- Payload containing an unsupported field.
- Transfer list containing a non-transferable object.
- Transferable already transferred or detached.
- Programming bug due to incorrect schema/message.

Do not log the entire message if it might contain tokens, personal data, or secrets.

## 8. Clone and Transfer Are Two Different Delivery Mechanisms

Structured clone normally creates an independent copy. For certain large data types or owned resources, the browser allows **transfer** instead of copying. Transfer moves ownership of the resource to the receiving context; the sender can no longer use the resource in the same way.

| Characteristic | Clone | Transfer |
| --- | --- | --- |
| Result | Copy of data on the receiving side | Ownership of the transferable moves to the receiving side |
| Original data | Usually remains usable | May become detached/neutered on the sending side |
| Cost | May require copying data | Usually avoids copying large memory regions |
| Examples | Objects, Date, Map, cloned ArrayBuffer | ArrayBuffer, MessagePort, ImageBitmap, and supported transferables |
| Use when | Both sides need separate copies of data | Transferring a resource or memory to another context |

The transfer list is passed separately from the message. Being cloneable does not mean an object is automatically transferred; only types defined as transferable can be included in the transfer list.

## 9. Transferring ArrayBuffer

For large buffers, transferring can be more efficient than cloning because all bytes do not have to be copied.

```js
const buffer = new ArrayBuffer(1024 * 1024);
const bytes = new Uint8Array(buffer);
bytes[0] = 99;

worker.postMessage(
  { type: 'process-buffer', buffer },
  [buffer]
);

console.log(buffer.byteLength); // 0: sender-side buffer is detached
```

Worker receiving the buffer:

```js
self.addEventListener('message', (event) => {
  const message = event.data;
  if (
    !message ||
    message.type !== 'process-buffer' ||
    !(message.buffer instanceof ArrayBuffer)
  ) {
    return;
  }

  const bytes = new Uint8Array(message.buffer);
  console.log(bytes[0]); // 99
});
```

After transfer, the sender's `ArrayBuffer` is detached; that memory region can no longer be read/written as before. Clearly track which context owns the buffer at each stage.

### The Transfer List Is Not a List of Fields to Clone

In the example:

```js
worker.postMessage({ buffer }, [buffer]);
```

The message object is still serialized via structured clone. The `[buffer]` list specifies the transferables whose ownership should be moved. If the transfer list is omitted, the `ArrayBuffer` is cloned and both sides have separate copies.

Do not include the same transferable multiple times or transfer a resource that is already detached. Invalid transfers can throw `DataCloneError`.

## 10. Transferring MessagePort to Create a Communication Channel

`MessageChannel` creates two communication ports that can be sent to another context via transfer:

```js
const channel = new MessageChannel();

channel.port1.addEventListener('message', (event) => {
  console.log('Reply from worker:', event.data);
});
channel.port1.start();

worker.postMessage(
  { type: 'attach-port' },
  [channel.port2]
);
```

Worker side:

```js
self.addEventListener('message', (event) => {
  if (event.data?.type !== 'attach-port') return;

  const port = event.ports[0];
  if (!port) return;

  port.postMessage({
    type: 'ready',
    version: 1
  });
});
```

`MessagePort` is a capability: the recipient gets a channel that can send messages to the other side. Only transfer a port to an authenticated context authorized to use it; once established, still validate the schema of every message on the port. Close the port when no longer needed.

## 11. SharedArrayBuffer: Sharing Memory Instead of Independent Cloning

`SharedArrayBuffer` differs from an ordinary `ArrayBuffer`. When supported and permitted, structured clone creates a reference in the receiving context to the same shared memory region; both sides can read/write the same data. It is not moved via ownership transfer like `ArrayBuffer`.

Sharing memory introduces synchronization issues:

- One context may read while another context is writing.
- Operation ordering may not match what the application assumes.
- `Atomics` must be used for appropriate synchronized operations on shared memory.
- Avoid using shared state for sensitive data without clear permission and synchronization models.

### Cross-Origin Isolation

In modern browsers, the ability to use `SharedArrayBuffer` on the web typically requires the document to be in a cross-origin isolated state. Configuration usually involves these response headers:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

`Cross-Origin-Embedder-Policy: credentialless` can be another option in suitable cases where supported by the browser. The application must handle cross-origin resources according to COEP requirements; enabling isolation can affect popups, embeds, and third-party dependencies.

State can be checked via:

```js
console.log(window.crossOriginIsolated);
```

This is an environmental condition, not an authorization check. Do not assume every browser, webview, or embedded environment permits `SharedArrayBuffer`.

## 12. structuredClone() Within the Same Context

`structuredClone(value)` uses the same structured clone algorithm to create a deep clone:

```js
const original = {
  profile: {
    name: 'Lan'
  },
  tags: new Set(['security', 'browser']),
  createdAt: new Date()
};

const copy = structuredClone(original);

copy.profile.name = 'Minh';
copy.tags.add('web');

console.log(original.profile.name); // Lan
console.log(original.tags.has('web')); // false
```

Transferables can be transferred during the clone:

```js
const buffer = new ArrayBuffer(32);
const copy = structuredClone(
  { buffer },
  { transfer: [buffer] }
);

console.log(buffer.byteLength); // 0
console.log(copy.buffer.byteLength); // 32
```

`structuredClone()` is not a solution for every deep clone. It does not clone functions, does not preserve custom prototypes/descriptors, and can throw `DataCloneError`. If domain objects need cloning, define an explicit DTO or factory.

### Comparing Structured Clone and JSON stringify/parse

| Capability | Structured clone | JSON stringify/parse |
| --- | --- | --- |
| Circular references | Supported | `JSON.stringify()` throws an error |
| Map/Set | Preserves type | Does not directly preserve type |
| Date | Preserves Date | Usually becomes an ISO string via `toJSON()` |
| BigInt | Supported | `JSON.stringify()` throws by default |
| `undefined` in objects | Can be preserved | Omitted |
| Function/Symbol | Not cloned | Functions/symbols are usually omitted or converted to null in arrays depending on position |
| Custom prototype/method | Not preserved | Not preserved |
| Transferable | Can be transferred | No transfer mechanism |

JSON remains suitable for API data exchange and storage formats needing broad compatibility. Structured clone is suitable for browser APIs that pass object graphs between contexts or clone data with complex types.

## 13. Structured Clone Is Neither Validation Nor a Sanitizer

This is the most critical security point: structured clone only ensures data is transferred according to the browser's serialization rules. It does not confirm that data is valid, trustworthy, or permitted for any action.

Example:

```js
window.addEventListener('message', (event) => {
  // Insecure: successful cloning does not mean the payload is trustworthy.
  document.querySelector('#output').innerHTML = event.data.html;
});
```

If the sender controls `html`, the content can still contain dangerous markup or attributes. Creating a new object via structured clone does not remove XSS.

### Checking Origin and Source

For messages from a window/iframe, verify the sending origin and expected browsing context:

```js
const expectedOrigin = 'https://widget.example.net';
const expectedFrame = document.querySelector('#widget-frame');

window.addEventListener('message', (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== expectedFrame.contentWindow) return;

  // Only process event.data after these checks.
});
```

Origin checks do not replace schema validation. An allowed origin can still send malformed messages due to bugs, compromise, or version mismatch.

### Validate Schema and Allowlist Fields

```js
function parseWidgetMessage(data) {
  if (!data || typeof data !== 'object' || Array.isArray(data)) {
    throw new TypeError('Message must be an object');
  }

  if (data.type !== 'widget:resize') {
    throw new TypeError('Invalid message type');
  }

  if (
    !Number.isInteger(data.payload?.width) ||
    data.payload.width < 200 ||
    data.payload.width > 1600
  ) {
    throw new TypeError('Invalid width');
  }

  return {
    type: 'widget:resize',
    width: data.payload.width
  };
}

window.addEventListener('message', (event) => {
  if (event.origin !== 'https://widget.example.net') return;
  if (event.source !== expectedFrame.contentWindow) return;

  let message;
  try {
    message = parseWidgetMessage(event.data);
  } catch {
    return;
  }

  resizeWidget(message.width);
});
```

Create a new object containing only the validated fields rather than passing the raw deep payload into application logic. This reduces extraneous data and avoids accidentally using unexpected fields.

### Avoid Merging Untrusted Objects into Privileged Configuration

Do not feed messages directly into custom recursive merge operations or sensitive configuration objects. Special keys like `__proto__`, `constructor`, or `prototype` can cause issues if the merge library handles them unsafely. Use schema allowlists, explicit field mapping, and reviewed merge libraries.

### Limit Size and Rate

Structured clone can consume significant CPU and memory with large, deep, or high-element-count object graphs. Applications should:

- Limit element count, depth, and payload size according to the use case.
- Avoid repeatedly sending large images/arrays if transferring a buffer or using a dedicated channel is possible.
- Rate-limit messages from untrusted frames/workers.
- Handle clone errors and schema errors cleanly.
- Never log tokens, cookies, PII, or full sensitive payloads.

## 14. Hands-On Practice: Verifying Structured Clone and postMessage

Practice in a local page or staging environment you control. Use mock data; do not send real tokens or personal information.

### 14.1. Clone an Object Graph

Open DevTools Console and run:

```js
const shared = { label: 'shared-node' };
const source = {
  left: shared,
  right: shared,
  createdAt: new Date()
};
source.self = source;

const cloned = structuredClone(source);

console.log(cloned !== source);
console.log(cloned.left === cloned.right);
console.log(cloned.left !== shared);
console.log(cloned.self === cloned);
console.log(cloned.createdAt instanceof Date);
```

Expected results: original and clone objects differ; both cloned branches point to the same node; circular reference is preserved; `Date` remains a `Date`.

### 14.2. Test Non-Cloneable Values

```js
try {
  structuredClone({
    id: 1,
    callback: () => 'not cloneable'
  });
} catch (error) {
  console.log(error.name);
}
```

Expected result: `DataCloneError`. Try sending a function in a `postMessage()` payload and confirm the error occurs at the caller.

### 14.3. Compare Clone with Transfer

```js
const originalBuffer = new ArrayBuffer(64);
const cloneBuffer = structuredClone(originalBuffer);
console.log(originalBuffer.byteLength); // 64
console.log(cloneBuffer.byteLength); // 64

const transferredBuffer = new ArrayBuffer(64);
const received = structuredClone(
  { buffer: transferredBuffer },
  { transfer: [transferredBuffer] }
);
console.log(transferredBuffer.byteLength); // 0
console.log(received.buffer.byteLength); // 64
```

Expected results: clone keeps the original buffer usable; transfer causes the sender's buffer to become detached.

### 14.4. Send Messages to an Iframe

Create parent and child on two different local origins. Parent sends a message:

```js
const frame = document.querySelector('#child-frame');
const childOrigin = 'http://localhost:5174';

frame.contentWindow.postMessage(
  {
    type: 'demo:hello',
    payload: {
      requestId: 12,
      label: 'structured-clone'
    }
  },
  childOrigin
);
```

Child receives:

```js
window.addEventListener('message', (event) => {
  if (event.origin !== 'http://localhost:5173') return;
  if (event.source !== window.parent) return;

  const data = event.data;
  if (
    data?.type !== 'demo:hello' ||
    !Number.isInteger(data.payload?.requestId) ||
    typeof data.payload?.label !== 'string'
  ) {
    return;
  }

  event.source.postMessage(
    {
      type: 'demo:reply',
      payload: {
        requestId: data.payload.requestId,
        accepted: true
      }
    },
    event.origin
  );
});
```

Adjust ports and origins according to your actual local servers. Open Network/Console and observe the events in both contexts. `event.data` is a structured-cloned object; it is not the same object reference as on the sending side.

### 14.5. Observe Prototypes and Descriptors

Clone a class instance and a non-writable property as in the previous examples. Compare `instanceof`, methods, and `Object.getOwnPropertyDescriptor()`. Confirm that cloning preserves the needed data but does not recreate full object behavior.

### 14.6. Evidence to Save

| Evidence | What to Confirm |
| --- | --- |
| Object graph clone | Circular references and shared references are preserved in the clone. |
| DataCloneError | Functions or unsupported values cause the operation to fail. |
| Prototype/descriptor | Custom prototypes and descriptors are not preserved. |
| ArrayBuffer clone | Both original and cloned buffers are usable with independent data. |
| ArrayBuffer transfer | Sender's buffer is detached after transfer. |
| postMessage | Both contexts receive cloned data, verifying origin/source and schema before processing. |

## 15. Message Design Checklist

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Data contract | Does the message have an explicit schema and version? | Send only DTO/data-only objects. |
| Cloneability | Does the payload contain functions, symbols, DOM nodes, or Proxies? | Remove non-cloneable values. |
| Object behavior | Does it rely on custom prototypes, getters/setters, or descriptors? | Create plain objects and reconstruct domain objects after validation. |
| Graph size | Could the payload be overly large or deep? | Limit size, depth, and element count. |
| Target origin | Is a specific `targetOrigin` used? | Never use wildcard for sensitive data. |
| Sender validation | Are `event.origin` and `event.source` checked? | Accept only from expected origins and browsing contexts. |
| Schema validation | Are type, fields, data types, and value ranges checked? | Reject malformed messages; use only allowlisted fields. |
| DOM sinks | Is the message placed into `innerHTML`, `eval`, or unvalidated URLs? | Use safe DOM APIs and context-aware validation. |
| Transfer | Does `ArrayBuffer`/`MessagePort` ownership need to be transferred? | Transfer the right types; handle detached state/port ownership. |
| Shared memory | Is `SharedArrayBuffer` used? | Verify cross-origin isolation and synchronize with `Atomics` when needed. |
| Capability | Is `MessagePort` sent to the right context? | Authenticate the recipient and close the port when finished. |
| Observability | Are full sensitive payloads logged? | Log minimal metadata; do not record credentials/PII. |

## 16. Self-Check Questions

1. How does structured clone differ from passing the same object reference between two contexts?
2. Why can structured clone preserve circular references and the relationship of two fields pointing to the same object?
3. Which data types are commonly cloneable and which cause `DataCloneError`?
4. Why can't a function be cloned even though it is callable in the sending context?
5. Is a cloned custom class instance still an instance of the original class? Are methods and private fields preserved?
6. How are getters and property descriptors handled during cloning?
7. How does cloning an `ArrayBuffer` differ from transferring an `ArrayBuffer` in terms of sender-side state?
8. Why is `MessagePort` considered a capability and why must its transfer be controlled?
9. How does `SharedArrayBuffer` differ from `ArrayBuffer`, and what role does cross-origin isolation play?
10. Why does structured clone not replace checking `event.origin`, `event.source`, schema, and validation before using a message?

**Completion Criteria:** learners can explain structured clone in terms of object graphs, distinguish cloneable and uncloneable values, choose clone or transfer appropriately, handle `DataCloneError`, and build `postMessage` flows using schema-validated DTOs, origin/source checks, and without passing untrusted data into DOM or execution sinks.
