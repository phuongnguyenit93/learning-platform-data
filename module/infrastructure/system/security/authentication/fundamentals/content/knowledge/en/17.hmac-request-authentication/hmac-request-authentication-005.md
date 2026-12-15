# Timestamp and nonce

## 1. Why does HMAC request authentication need timestamp and nonce?

**HMAC request authentication** allows a client to prove that a request was created by a party controlling the secret shared with the server. The client computes a message authentication code (MAC) over the request data; the server recomputes the MAC using the corresponding secret and compares them. If the MAC is valid, the server has grounds to trust that the signed content was created by a party able to use the key.

However, a request with a valid MAC can still be captured and resent by an attacker. HMAC verifies **the integrity and authenticity of the signed content**; HMAC itself does not know whether this request is new or was already accepted earlier.

Two components are commonly used to address this issue:

- **Timestamp:** indicates when the client created the request, helping the server enforce a bounded acceptance time window.
- **Nonce (number used once):** a single-use value for each request or attempt, helping the server recognize whether a message has been used previously.

Both values must be included in the signed data. If an attacker modifies the timestamp or nonce without signature coverage over those fields, they can replace values to bypass freshness checks.

| Component | Question answered | Limitation |
| --- | --- | --- |
| HMAC | Was the request created by a party controlling the secret, and is content unaltered? | Does not automatically detect re-sent requests. |
| Timestamp | Is the request within the allowed time window? | A request can still be replayed within that window. |
| Nonce | Has this request been accepted previously? | Requires storing state and checking single-use atomically. |
| Idempotency key | Will retrying the same business operation avoid duplicate side effects? | Does not replace authentication or replay protection. |

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, timestamps and nonces are two essential elements for preventing replay in machine-to-machine request authentication. They must be designed alongside canonicalization, key management, authorization, system clocks, and single-use state.

## 2. Model of a signed request

An API might define illustrative headers:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.test
X-API-Key-Id: key_7f21
X-Request-Timestamp: 1795341600
X-Request-Nonce: 4x2k...base64url-random...
X-Request-Signature: <base64url-hmac>
Content-Type: application/json

{"amount":250000,"currency":"VND","recipient":"merchant-42"}
~~~

These are **illustrative application-defined conventions**, not universal header names or protocol standards. The actual contract must specify exact formats for timestamp, nonce, signature, canonicalization rules, and signed request scope.

A transcript may include:

~~~text
request_signature = HMAC-SHA256(
  secret,
  canonical(
    protocol_version,
    key_id,
    audience,
    HTTP_method,
    raw_path_and_query,
    content_type,
    body_hash,
    timestamp,
    nonce
  )
)
~~~

Where:

- `protocol_version` prevents misinterpretation across signing rule versions.
- `key_id` helps the server look up the right key; it is not a secret but must be bound to the signature.
- `audience` identifies the receiving service, helping restrict forwarding signatures to another API.
- Method, path, and query bind the signature to the specific operation and endpoint.
- `body_hash` binds the signature to exact body content.
- Timestamp and nonce provide freshness and reuse detection.

**Never sign only the timestamp and nonce while omitting the rest of the request.** If the body or path is unsigned, an attacker can keep the signature while changing the amount, recipient, or endpoint.

## 3. Timestamp: limiting request age

The timestamp typically represents when the client created the request in Unix time (seconds or milliseconds since the UTC epoch). The server uses its own clock to check whether the request is sufficiently fresh.

For example, the server accepts a maximum skew of 300 seconds:

~~~text
server_now = server's current time (seconds)
request_time = signed timestamp in request

accept_time = abs(server_now - request_time) <= 300
~~~

300 seconds is only an example. The actual window must balance clock skew, network latency, processing time, and risk tolerance. The wider the window, the longer an old request can be replayed.

### 3.1. Timestamps must be authenticated

The server may rely on the timestamp only after verifying it falls within valid HMAC-signed data. If the timestamp is not signed, an attacker can replace an old timestamp with the current time and resend the request.

The typical processing order is:

1. Parse the timestamp in a fixed format, enforce length limits, and reject ambiguous representations.
2. Look up the key ID and retrieve an active secret.
3. Reconstruct the canonical request from the actually received data.
4. Verify the HMAC covering the timestamp.
5. Compare the authenticated timestamp against the server clock.
6. Proceed only if the timestamp lies within the acceptance window.

Some systems pre-check format and coarse bounds before HMAC verification to shed load, but never treat a client-supplied timestamp as trustworthy time until the signature validates.

### 3.2. Choose a single consistent unit and format

Common mistakes:

- Client sends milliseconds while server interprets seconds, making requests appear far in the future.
- One node rounds timestamps while another keeps milliseconds.
- Using time strings with varying timezones without consistent canonicalization.
- Accepting multiple numeric formats or scientific notation, creating multiple interpretations of the same value.

Specify a single unambiguous format, such as unsigned integer Unix time in seconds with no fractional part. Both sides must sign and verify the exact byte string defined. If using RFC 3339, normalize timezone and precision identically before signing.

### 3.3. Clock synchronization

Timestamps are useful only if system clocks stay reasonably close. Clients may run on VMs, containers, mobile devices, or sleeping environments; servers may span multiple nodes and regions.

Operational measures:

- Synchronize server clocks using reliable time sources, monitor drift, and alert above thresholds.
- Monitor client clock skew via auth failures, without infinitely widening windows per client.
- Keep the window tight enough for real latency; avoid oversized windows merely to mask synchronization issues.
- Use synchronized wall-clock time for absolute timestamp comparisons; monotonic clocks measure elapsed intervals within one process, not Unix timestamps across machines.
- Handle backward/forward server clock jumps and ensure consistent policy across nodes.

If a request arrives too early or too late, the server should reject with a generic response and log sufficient internal error codes for investigation. Never expose secrets, expected MACs, or sensitive auth material.

## 4. Nonce: detecting previously used requests

A nonce is a single-use value within the protocol scope. With HMAC request authentication, the client typically generates a random nonce per request, includes it in the signed transcript, and sends it with the request.

Node.js example:

~~~ts
import { randomBytes } from "node:crypto";

const nonce = randomBytes(32).toString("base64url");
// 32 random bytes = 256 bits of entropy before encoding.
~~~

Nonces should be generated with a CSPRNG. Never use timestamps, predictable sequential numbers, hostnames, plain request body hashes, or `Math.random()` as security nonces.

### 4.1. In what scope must a nonce be unique?

A common choice is requiring nonce uniqueness per key ID:

~~~text
UNIQUE(key_id, nonce)
~~~

When a key signs multiple requests, nonces must not repeat while the server still accepts requests carrying the corresponding timestamp. A broader scope can be chosen if multiple keys of the same principal share a nonce namespace; what matters is that the scope is clearly defined and consistently enforced across every node.

If nonces are checked only per endpoint, a request signed for endpoint A could be replayed at endpoint B if audience/path are improperly bound. Scoping nonces by key ID across the entire API is usually easier to reason about and safer, provided shared state is appropriately maintained.

### 4.2. Nonces must be signed

The nonce must be part of the canonical request. Otherwise, an attacker can take a signed request, replace the nonce with an unused value, and resend it while the HMAC remains valid.

Similarly, key ID, audience, timestamp, method, path, query, and body hash must be bound per the protocol. Any field affecting authentication or request handling must either be signed or come from trusted server-side context.

### 4.3. Random nonces alone do not stop replay

Generating a fresh nonce on the client is not enough. The server must record accepted nonces and reject subsequent appearances. If the server stores no state, it cannot tell whether a nonce was already used.

With HMAC-signed requests, nonces are typically client-generated. Some challenge–response protocols instead have the server generate challenges/nonces. Both models prevent replay, though the generator and flow binding differ; follow the specific protocol design.

## 5. Combining timestamp and nonce

Timestamp and nonce solve complementary halves of the problem:

- Timestamp bounds **the time interval** during which a request can be accepted.
- Nonce detects whether **the same request/proof** was previously accepted.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as API server
    participant R as Replay store
    C->>C: Generate fresh timestamp and nonce
    C->>C: Sign method/path/body/timestamp/nonce
    C->>S: Request + key ID + timestamp + nonce + MAC
    S->>S: Lookup key, canonicalize, and verify MAC
    S->>S: Check timestamp against server clock
    S->>R: Insert (key ID, nonce) if absent
    alt Fresh nonce and unexpired request
        R-->>S: Insert succeeded
        S->>S: Check principal, scope, and permissions
        S-->>C: Process request
    else Expired timestamp or used nonce
        R-->>S: Reject
        S-->>C: Authentication failed
    end
~~~

Example:

~~~text
Request A:
  timestamp = 10:00:00
  nonce = N1
  MAC = HMAC(secret, request + 10:00:00 + N1)

Server verifies MAC, timestamp, and writes N1 into replay store.

Attacker resends exact Request A:
  MAC is still valid
  timestamp may still be inside window
  nonce N1 already exists -> rejected

Attacker alters timestamp or nonce:
  transcript changes -> MAC no longer matches -> rejected
~~~

If the timestamp is outside the window, the server can reject before querying the replay store. If the request is within the window but the nonce was already consumed, the server must reject even though the HMAC matches.

## 6. Storing anti-replay state and atomicity

The server needs a replay store to record accepted nonces. A database with a unique constraint, Redis with set-if-absent, or a suitable distributed state store can be used.

Conceptual record:

| Field | Meaning |
| --- | --- |
| `keyId` | Key ID that signed the request. |
| `nonce` | Request nonce. |
| `acceptedAt` | Time when the server accepted it. |
| `expiresAt` | Time when the record can be deleted without reopening the replay window. |
| `requestId` | Correlation ID for logging/investigation, not a secret. |

A mandatory requirement is that **checking absence and recording must be atomic**. Broken pattern:

~~~text
if not exists(keyId, nonce):
    insert(keyId, nonce)
    accept()
~~~

Two concurrent requests can both observe the nonce as absent and both be accepted. The correct pattern must rely on an atomic operation such as:

~~~text
insert-if-absent(keyId, nonce, expiresAt)
  -> success: first request claims the nonce
  -> duplicate: nonce already used, reject
~~~

In SQL, use a unique index on key_id and nonce and handle duplicate key errors. With Redis, use conditional SET with NX and TTL. Verify the consistency and durability guarantees of the chosen store; never assume an eventually consistent cache always suffices for multi-region replay prevention.

### 6.1. TTL must cover the acceptance window

Suppose the server accepts timestamps within ±W seconds. A request carrying a timestamp in the near future can remain acceptable for longer than W from its first arrival. Therefore, do not set a fixed replay record TTL that is too short relative to request arrival time.

A conceptual safe formula:

~~~text
replay_record_expires_at >= request_timestamp + allowed_window + safety_margin
~~~

Where the safety margin covers clock drift and policy-permitted operational variance. If a nonce record expires while the request's timestamp still sits inside the acceptance window, the exact same request can be replayed and accepted a second time.

### 6.2. Do not let replay store outages bypass checks

If the replay store is unavailable, the server cannot tell whether a nonce was used. For sensitive endpoints, **fail closed**: reject temporarily rather than skipping replay protection. Multiple nodes or fallback regions can be used, but every node verifying the same credential must share anti-replay state under consistent policy.

## 7. Server-side processing sequence

A reference pipeline:

1. Validate header sizes and formats; reject requests with missing, oversized, or malformed fields.
2. Look up key ID and verify the key is active, matches the environment, and matches the audience.
3. Parse timestamp in fixed format; check value bounds.
4. Build canonical request from method, authority/audience, raw path/query, body bytes or body hash, and required headers.
5. Recompute HMAC and compare without leaking timing differences.
6. Verify the authenticated timestamp lies within the allowed window against the server clock.
7. Atomically claim the nonce in the replay store with a sufficiently long TTL.
8. Map key to principal; verify tenant, scope, account status, and authorization on the resource/action.
9. Execute business logic, apply idempotency if needed, and write secret-free audit events.

Some systems look up key ID before parsing timestamps to load the verifier; others check formatting first to shed load. The exact ordering can vary, provided business logic never runs before MAC verification, freshness, nonce check, and permissions.

## 8. TypeScript example: creating a request with timestamp and nonce

The code below illustrates a backend client constructing a request. The canonicalization convention is an application-specific example; both sides must implement it identically and test with shared test vectors.

~~~ts
import {
  createHash,
  createHmac,
  randomBytes
} from "node:crypto";

function encodeFields(parts: (string | Buffer)[]): Buffer {
  const chunks: Buffer[] = [];

  for (const part of parts) {
    const value = Buffer.isBuffer(part)
      ? part
      : Buffer.from(part, "utf8");
    const length = Buffer.alloc(4);
    length.writeUInt32BE(value.length, 0);
    chunks.push(length, value);
  }

  return Buffer.concat(chunks);
}

function signRequest(input: {
  keyId: string;
  secret: Buffer;
  audience: string;
  method: string;
  rawTarget: string;
  contentType: string;
  body: Buffer;
}) {
  const timestamp = Math.floor(Date.now() / 1000).toString();
  const nonce = randomBytes(32).toString("base64url");
  const bodyHash = createHash("sha256").update(input.body).digest();

  const canonical = encodeFields([
    "hmac-request-v1",
    input.keyId,
    input.audience,
    input.method.toUpperCase(),
    input.rawTarget,
    input.contentType,
    bodyHash,
    timestamp,
    nonce
  ]);

  const signature = createHmac("sha256", input.secret)
    .update(canonical)
    .digest("base64url");

  return {
    timestamp,
    nonce,
    signature
  };
}
~~~

Points to keep consistent:

- `rawTarget` must be the exact path/query sent; do not allow proxies or clients to normalize differently after signing.
- `bodyHash` must be computed over the exact transmitted bytes. Re-serializing JSON after signing can make the body diverge from the signed bytes.
- `audience` must be the configured API server identifier, not an arbitrary client-chosen value.
- Key ID, method, content type, body hash, timestamp, and nonce are all inside the transcript.
- Secrets must be obtained from a secure secret manager/runtime, never hardcoded or logged.

This illustrates a custom HMAC protocol and does not replace evaluated request-signing standards or libraries.

## 9. Server-side verification example

The pseudocode below shows key decisions. Storage, canonicalization, and authorization helpers depend on infrastructure:

~~~ts
async function authenticateSignedRequest(req) {
  validateHeaderLengthsAndFormats(req);

  const key = await loadActiveKey(req.keyId);
  if (!key) return unauthorized();

  const timestamp = parseCanonicalUnixSeconds(req.timestamp);
  if (timestamp === null) return unauthorized();

  const canonical = canonicalizeActualRequest({
    keyId: req.keyId,
    audience: EXPECTED_AUDIENCE,
    method: req.method,
    rawTarget: req.rawTarget,
    contentType: req.contentType,
    body: req.rawBody,
    timestamp: req.timestamp,
    nonce: req.nonce
  });

  if (!verifyHmacConstantTime(key.secret, canonical, req.signature)) {
    return unauthorized();
  }

  const now = Math.floor(Date.now() / 1000);
  const windowSeconds = 300;
  if (Math.abs(now - timestamp) > windowSeconds) {
    return unauthorized();
  }

  const expiresAt = timestamp + windowSeconds + CLOCK_SAFETY_MARGIN;
  const firstUse = await replayStore.insertIfAbsent({
    keyId: req.keyId,
    nonce: req.nonce,
    expiresAt
  });
  if (!firstUse) return unauthorized();

  const principal = await resolveCurrentPrincipal(key);
  return authorizeAndExecute(req, principal);
}
~~~

Using 300 seconds is illustrative only. A real server must enforce nonce length/charset, check signature and key state, validate body bytes, clock, and TTL. `insertIfAbsent` must be atomic and share state across nodes capable of receiving requests. Never write your own HMAC comparison using ordinary string equality.

If the replay store fails, sensitive endpoints must fail closed. If recording the nonce succeeds but business processing fails, the client should not resend the exact request with the old nonce; it generates a new timestamp/nonce and uses an idempotency key so the server recognizes a retry of the same operation.

## 10. How do timestamp, nonce, and idempotency key differ?

These three values often appear together in APIs, each serving a distinct purpose:

| Value | Who creates it? | Reusable? | Goal |
| --- | --- | --- | --- |
| Timestamp | Client or request signer | May repeat across multiple requests in the same second. | Limit request age. |
| Nonce | Typically client-generated via CSPRNG per request | Never reused within replay policy scope. | Detect that a request was already accepted. |
| Idempotency key | Client-generated for a business intent | Kept identical across retries of the same intent. | Avoid executing business side effects multiple times. |

Example: a client submits a payment creation request but times out before receiving a response. The first request already consumed nonce N1. On retry, the client creates a new timestamp and nonce N2, while keeping idempotency key I1. The server authenticates the new request, sees I1 was already processed for the same principal and payload, and returns the stored result instead of creating a second transaction.

Idempotency keys should be bound to principal, endpoint, and payload; the server must persist processing state and results consistently. They do not replace HMAC, timestamps, or nonces.

## 11. Common design mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Signing only body, omitting timestamp/nonce | Attacker alters freshness fields while MAC stays valid. | Sign all authentication fields and impactful content. |
| Using timestamp alone | Old requests can still be replayed within the window. | Combine with nonces and a replay store. |
| Generating nonces on client without storing on server | Server has no memory of used nonces. | Atomically record nonces after MAC verification. |
| Using timestamps or Math.random() as nonces | Values can collide or be predicted. | CSPRNG with sufficiently high entropy. |
| Replay record TTL too short | Nonce deleted while request is still acceptable. | Compute TTL from timestamp + window + safety margin. |
| Non-atomic check-then-insert | Two concurrent requests both accepted. | Unique constraint or atomic insert-if-absent. |
| Each API node keeps a local replay cache | Replayed request hitting another node succeeds. | Shared/consistent state or properly scoped partitioning. |
| Overly wide timestamp window | Lengthens replay window. | Synchronize clocks and size window to real latency. |
| Not binding audience/path/method/body | Signature can be transplanted to another endpoint or content. | Canonicalize and sign full request context. |
| Reusing old nonce on retries | Valid retries rejected or handled improperly by client. | Fresh nonce per request; idempotency key preserved for same operation. |
| Fail-open on replay store error | Reuse control disappears during outages. | Fail closed for endpoints requiring replay protection. |
| Logging timestamp/nonce alongside secrets/sensitive signatures | Increases attacker-useful data and credential leak risk. | Redact secrets, restrict logs, store only necessary forensic metadata. |

## 12. Threat modeling and multi-node operations

When evaluating an HMAC request authentication system, determine:

| Question | Rationale |
| --- | --- |
| Where can an attacker observe requests? | Proxies, logs, tracing, CI, client hosts, or queues can expose signed requests. |
| How long are requests accepted? | Determines timestamp window and nonce retention period. |
| Are nonces unique per key, principal, or endpoint? | Determines replay cache scope and data partitioning. |
| Do all nodes share nonce state? | Prevents cross-node or cross-region replay. |
| What is maximum clock skew? | Sets time window and safety margin. |
| What happens when store/KMS/time service fails? | Prevents unintended fail-open behavior. |
| How are valid retries handled? | Distinguishes replay from idempotency. |
| What is the response if a key leaks? | Nonces do not stop an attacker with the secret from minting new requests. |

In distributed systems, watch for:

- **Race conditions:** two nodes receive the same nonce nearly simultaneously. Unique constraints or atomic inserts must guarantee only one wins.
- **Eventual consistency:** node A recorded the nonce but node B does not see it yet. Use a datastore with appropriate consistency, not merely local caches.
- **Clock skew:** nodes running different times make inconsistent acceptance decisions. Monitor clocks and standardize policy.
- **TTL and cleanup:** purge jobs must never delete nonces before their corresponding request windows expire.
- **Backup/restore:** restoring an old snapshot must never resurrect consumed nonces while requests remain within the acceptance window.
- **Storage abuse:** an attacker with a compromised key can send bursts of MAC-valid requests to bloat the replay store. Apply per-key/principal rate limits and quotas.

If an attacker only captured one signed request, nonces and timestamps block replay. If the attacker obtained the secret, they can mint new timestamps, nonces, and MACs. In that case, revoke the key, restrict scope, secure runtimes, and investigate the leak; a replay store is no substitute.

## 13. Implementation checklist

Before deploying HMAC request authentication to production, verify:

1. Does the timestamp have a single format and unit, included inside HMAC-signed data?
2. Does the server compare timestamps against its own trusted clock, with a tight window and clock skew monitoring?
3. Are nonces generated with a CSPRNG, high entropy, and unique per request?
4. Is the nonce inside the canonical request and bound to key ID, audience, method, path, query, and body?
5. Does the server verify HMAC before trusting timestamp/nonce and before running business logic?
6. Does the replay store provide atomic insert-if-absent, an explicit unique scope, and cross-node sharing?
7. Does TTL extend at least until the end of the timestamp window plus safety margin?
8. Do sensitive endpoints fail closed when the replay store cannot be checked?
9. Do retries use fresh nonces while keeping an appropriate idempotency key for the same operation?
10. Do logs exclude secrets, sensitive signatures, and unnecessary data?
11. Are rate limits, quotas, replay alerts, and key revocation/rotation procedures in place?
12. Are there shared test vectors and tests for valid requests, stale/future timestamps, duplicate nonces, tampered bodies/paths, race conditions, and multi-node failover?

**Conclusion:** Timestamps limit request age; nonces let the server recognize a request was already used; HMAC binds both to request content and context. Replay protection works only when the server checks time against a trusted clock, verifies MACs, consumes nonces atomically, and retains state long enough across all nodes. Business retries require separate idempotency. If a secret is compromised, attackers can still craft fresh requests, so systems must also protect keys, limit permissions, and maintain revocation workflows.
