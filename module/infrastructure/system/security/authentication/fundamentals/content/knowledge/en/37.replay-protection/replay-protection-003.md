# Timestamp

## 1. What is a Timestamp in Replay Protection?

A **timestamp** is a value representing the point in time when a request, assertion, or message was created. In replay protection mechanisms, the sender includes the timestamp in signed or MAC-authenticated data; the receiver checks whether the timestamp falls within an acceptable time window. A request that is too old or carries an unreasonable timestamp is rejected.

A replay attack occurs when an attacker captures a valid message and resends it to repeat an action or reuse authentication proof. For example, an attacker captures a signed money transfer request, an HMAC-authenticated HTTP request, a login assertion, or a reusable verification code. A timestamp helps limit how long a message remains valid, but **a timestamp alone does not prevent replay within the allowed time window**. To prevent repeated submissions within that window, systems typically require a nonce, request ID, replay cache, or one-time consumption mechanism.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, timestamps are part of the trust boundary between client, authenticator, authorization server, and resource server. They help establish proof freshness, but they do not replace signatures/MACs, TLS, authorization, or transaction state controls. Learners need to understand where timestamps are trusted from, what content they are bound to, how servers validate them, and how systems handle duplicate requests.

After this lesson, learners will be able to:

- Explain how timestamps limit the replay window.
- Distinguish timestamps, nonces, request IDs, and idempotency keys.
- Design freshness windows and clock-skew tolerances.
- Bind timestamps to requests using HMAC or digital signatures.
- Choose consistent time formats, units, and normalization rules.
- Synchronize clocks across clients, servers, and distributed nodes.
- Design replay caches and atomic consume-once operations.
- Handle retries, concurrency, clock drift, and time-service outages.
- Test stale replay, in-window replay, future timestamps, and tampered requests.

## 2. How Do Timestamps Limit Replay?

A message valid at creation time should not be accepted indefinitely. The receiver checks the message's age against the server's current time. If the message is older than the limit, the server rejects it.

Simple model:

~~~text
message_age = server_now - signed_timestamp

accept_freshness =
    -allowed_future_skew <= message_age <= max_message_age
~~~

Where:
- **server_now** is the time obtained by the server from a managed time source.
- **signed_timestamp** is the timestamp protected by a signature or MAC.
- **max_message_age** is the maximum allowed age.
- **allowed_future_skew** is a small tolerance for clock drift on the client side.

Equivalently:

~~~text
server_now - max_age <= signed_timestamp
signed_timestamp <= server_now + future_skew
~~~

This condition checks freshness only. The server must still verify the signature/MAC, key identity, audience, permissions, nonce, and business state.

### 2.1. Timestamps Prevent Stale Replay

Suppose a request is signed at 10:00 and the policy allows a maximum age of 5 minutes. If an attacker replays the request at 11:00, the server sees that the timestamp is stale and rejects it. This limits how long a stolen message can be reused.

### 2.2. Replay Within the Window Can Still Occur

If an attacker captures a request at 10:01 and replays it at 10:02, both the original request and the replay fall within the 5-minute window. The signature/MAC remains valid because the content has not changed. A timestamp does not by itself know whether the request was processed earlier.

Therefore, for operations requiring replay protection, a timestamp must be combined with:
- A random nonce unique to each request.
- A one-time request ID or `jti`.
- A replay cache storing markers of accepted requests.
- Server-stateful challenge-response.
- An idempotency record for business operations with side effects.

### 2.3. Timestamps Do Not Replace TLS

TLS protects data in transit and authenticates endpoints as configured. Timestamps/MACs/signatures protect freshness and integrity at the message layer. A request with a fresh timestamp sent over an insecure channel can still be observed, altered, or have keys/tokens stolen in other ways.

Use both TLS and application-layer message controls when the threat model requires them. Do not treat timestamps as a substitute for channel encryption.

## 3. Timestamps Must Be Protected by a Signature or MAC

If a timestamp sits in an unprotected header or body, an attacker can replace the old timestamp with the current time to bypass the freshness check. The server must verify that the timestamp belongs to the signed message itself.

With HMAC, the client and server share a secret. The client computes a MAC over a canonical dataset including the timestamp; the server recomputes it and compares using an appropriate constant-time comparison.

~~~text
canonical_request =
    method
    + "\n" + authority
    + "\n" + path_and_query
    + "\n" + content_digest
    + "\n" + timestamp
    + "\n" + nonce

signature = HMAC(secret_key, canonical_request)
~~~

This is an illustrative model, not a canonicalization standard applicable to all HTTP APIs. In real implementations, prefer reviewed protocols and libraries, such as HTTP Message Signatures (RFC 9421), instead of inventing arbitrary signing rules.

### 3.1. What Needs to Be Bound to the Timestamp?

Depending on the protocol, the signature/MAC should bind the necessary components so the request cannot be transplanted to another context:

- HTTP method or operation type.
- Authority/host or audience.
- Path and query per canonicalization rules.
- Timestamp.
- Nonce or request identifier.
- `Content-Type` when it affects interpretation.
- Body digest/hash if the body has security significance.
- Key identifier or credential context per profile.

If only the timestamp is signed without signing the method, resource, and body, an attacker may alter the content or move the proof to another endpoint if the protocol permits. The signature scope must accurately reflect the request being protected.

### 3.2. Canonicalization Must Be Consistent

The client and server must produce the exact same representation before computing the MAC/signature. Differences in percent-encoding, duplicate headers, query parameter ordering, Unicode, whitespace, or URI normalization can cause verification failures or create ambiguity.

Do not arbitrarily lowercase every header/value, URL-decode multiple times, or sort query parameters under an unagreed rule. Choose a specific canonicalization profile, use vetted implementations, and provide test vectors.

### 3.3. Selecting the Key for the Right Principal

A valid timestamp and valid MAC are still insufficient if the key belongs to another client. The server must map the key ID to the registered client/principal, tenant, audience, and permissions. Do not blindly accept an arbitrary key ID or JWKS URL from the request and trust it immediately.

Key rotation, revocation, and secret storage must be managed independently of timestamps. When a key is compromised, a short freshness window does not replace key revocation and incident response.

## 4. Choosing a Freshness Window

The freshness window is the time range during which the server accepts a timestamp. A wider window tolerates network latency and clock drift better, but gives stolen messages a longer replay window. A window that is too narrow can reject legitimate users when networks are slow or clocks are unsynchronized.

| Context | Considerations |
| --- | --- |
| Service-to-service within the same infrastructure | Can use a narrow window if clocks are well managed |
| Mobile clients over cellular networks | Must account for sleep, reconnects, and clock drift; do not blindly trust device clocks |
| Sensitive transaction APIs | Narrow window, nonce, and transaction state; may require additional confirmation |
| Webhooks between two systems | Signed timestamp, event ID, and retention-aligned deduplication |
| Login assertions | Use protocol-specific freshness, expiry, and one-time semantics |
| Multi-region distributed systems | Must measure clock skew, propagation, and replay cache latency |

There is no single right window value for every system. Choose based on real latency, measured clock offset, the impact of replay, and the ability to maintain a nonce/replay cache.

### 4.1. Two-Sided Freshness Window

Some protocols allow tolerance for timestamps in the future. Two separate bounds can be defined:

- **max_age:** the message must not be older than this interval.
- **future_skew:** the timestamp must not lie too far in the future.

Do not use an overly large tolerance to mask clock-sync failures. If a client sends a future timestamp exceeding the threshold, reject it and log a reason code; do not accept it automatically because the clock may be wrong.

### 4.2. The Window Is Not a Session TTL

Request timestamp freshness typically applies only to a single request or assertion. It is not the lifetime of a login session, access token, or refresh token. A session may live longer while each sensitive request requires fresh proof; conversely, an old request's timestamp must not be reused simply because the session is still active.

## 5. Time Synchronization and Clock Skew

Timestamp-based protection depends on the client and server sharing a sufficiently close notion of time. **Clock skew** is the offset between clocks. If the server is ahead of the client or the client is ahead of the server, legitimate requests may be treated as too old or in the future.

### 5.1. Trusted Time Sources

- Synchronize servers with a managed time source, typically via NTP; high-precision environments may use PTP.
- Monitor offset, drift, synchronization state, and alert when thresholds are exceeded.
- Configure multiple reliable time sources and procedures for primary source failures.
- Synchronize clocks across containers, VMs, hosts, and regions.
- Do not take time from the request, browser, or caller-supplied headers as server time.
- Use UTC for exchanging and storing timestamps.
- Record accuracy and time source if required by audit.

NTP/PTP helps synchronize clocks but does not guarantee every machine is always accurate. A misconfigured or attacked time source can affect many services; protect configuration, monitoring, and incident procedures.

### 5.2. Wall Clock vs. Monotonic Clock

A wall clock represents calendar time (e.g., UTC epoch) and can be adjusted during synchronization. It is suitable for comparing timestamps across machines.

A monotonic clock only advances within a single machine/boot context and is suitable for measuring elapsed durations or internal timeouts. Do not compare monotonic timestamps between two different machines or persist them as global timestamps.

An implementation can use the wall clock to validate client-supplied timestamps and the monotonic clock to measure internal processing durations. Do not use a monotonic clock in place of a Unix timestamp in protocols.

### 5.3. Clock Steps and Clock Rollbacks

If a clock steps backward abruptly, a server might re-accept timestamps or compute incorrect TTLs. If a clock jumps forward, many requests may be treated as expired. The system needs to:
- Monitor time jumps and offsets.
- Avoid relying solely on unsynchronized local time.
- Detect abnormally far-future timestamps.
- Retain the replay cache long enough even if clocks shift within policy bounds.
- Have safe behavior when time synchronization is unreliable.

Do not adjust request timestamps by adding or subtracting an unmanaged offset. If tolerance is needed, configure it explicitly and measure it.

## 6. Timestamp Formats, Units, and Parsing

A common bug is a client sending milliseconds while the server expects seconds, or one service using a local timezone while another assumes UTC.

### 6.1. Unix Epoch and NumericDate

Numeric timestamps typically use seconds or milliseconds since the Unix epoch. The unit must be defined in the protocol.

Examples:
- **1795323000** may be Unix time in seconds.
- **1795323000000** may be Unix time in milliseconds.

Do not infer units solely from digit length if the protocol leaves it unspecified. An overly permissive parser can introduce ambiguity or validation bypasses.

OIDC/JWT NumericDate is represented in seconds since the epoch per the specification. Do not confuse this with JavaScript `Date`, where `Date.now()` returns milliseconds.

### 6.2. ISO 8601 / RFC 3339

Text timestamps should include an explicit timezone, typically UTC with a `Z` suffix, for example:

~~~text
2026-11-22T06:15:00Z
~~~

Avoid timezone-less time strings such as `2026-11-22 13:15:00`, as different services may interpret them in different local timezones. If using fractional seconds, define the number of digits and rounding/truncation rules.

### 6.3. Strict Parsing

The server should:
- Accept only the defined format.
- Reject missing, empty, overflowing, or unparseable values.
- Validate units and reasonable ranges.
- Reject timestamps too far in the future or too old.
- Never silently replace malformed values with the current time.
- Avoid integer overflow and precision loss during type conversion.
- Apply identical rules across all nodes and service versions.

Do not let one service parse timestamps in seconds while another parses them in milliseconds. Contracts must be versioned and tested for compatibility.

## 7. Combining Timestamps with Nonces and a Replay Cache

To prevent replay within the freshness window, the server needs to know whether a request has already been processed. A common pattern is for each request to carry a unique nonce protected by a signature/MAC. The server checks that the nonce has not been seen, then records it atomically before executing side effects.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant R as Replay Store
    C->>C: Generate timestamp and random nonce
    C->>C: Sign request + timestamp + nonce
    C->>S: Request, timestamp, nonce, signature
    S->>S: Check format and freshness
    S->>S: Verify key and signature
    S->>R: Consume nonce if not exists
    R-->>S: Success or already used
    alt Fresh nonce
        S->>S: Check authorization and process request
        S-->>C: Response
    else Used nonce
        S-->>C: Reject replay
    end
~~~

### 7.1. Generating the Nonce

The nonce needs to:
- Be generated from a CSPRNG.
- Have sufficiently high length/entropy per the threat model.
- Be unique within the principal/key scope and usage window.
- Be included in the signed/MAC-authenticated data.
- Not be derived from timestamps or counters lacking uniqueness guarantees.
- Not be reused on retry if the protocol requires each new request to have a fresh nonce.

A nonce does not need to remain secret after transmission, but it must be unpredictable beforehand and impossible for an attacker to modify without invalidating the signature/MAC.

### 7.2. Replay Cache

A replay cache stores markers of accepted nonces or request identifiers. The cache key can combine issuer/client/key ID and nonce to avoid collisions across principals. Checking and inserting must be atomic: only one request is allowed to consume the nonce.

If the cache is distributed, any node can receive the same request. Use a shared store or atomic primitive with appropriate consistency. A local in-memory cache per node is insufficient if an attacker can send the replay to another node.

### 7.3. Nonce Retention Duration

The nonce must be retained at least until the request can no longer be accepted under the freshness window. If a timestamp `T` is accepted until `T + max_age`, the cache entry must not expire before that point plus a margin for clock skew/propagation.

Remaining TTL can be estimated as:

~~~text
replay_entry_expiry = signed_timestamp + max_age + safety_margin
cache_ttl = max(0, replay_entry_expiry - server_now)
~~~

Cache size and request rates must be bounded to prevent an attacker from flooding huge numbers of nonces to exhaust memory. If the cache cannot record a nonce for a high-risk operation, reject the request or fall back to a defined safe mechanism; do not silently skip the replay check.

## 8. Timestamps and Idempotency Keys

Nonces/replay IDs and idempotency keys serve related yet distinct purposes.

| Mechanism | Purpose | Lifecycle |
| --- | --- | --- |
| **Timestamp** | Bounds message freshness | Short freshness window |
| **Nonce** | Distinguishes a specific submission and prevents replay | Single-use, retained for the replay window |
| **Request ID / jti** | Uniquely identifies a message or token | Per lifetime and replay policy |
| **Idempotency key** | Ensures business retries do not create duplicate side effects | May be stored longer than request freshness |
| **Transaction ID** | Tracks a business operation across multiple steps | Until the transaction finishes and required retention ends |

For example, a client sends a payment creation request, times out, and does not know whether the server processed it. The client retries with the same idempotency key to receive the old result without creating a second payment. Each HTTP attempt can still use a fresh timestamp and nonce to prevent request-layer replay.

Do not use an idempotency key in place of a nonce if an attacker could replay requests outside a valid retry context. Conversely, a fresh nonce per retry does not by itself guarantee the business operation executes only once; an idempotency record at the business layer is required.

### 8.1. Atomic Consumption and Side Effects

If the server marks a nonce as used after transferring funds, two concurrent requests can both pass the check and both execute the side effect. Nonce consumption must occur before the side effect within a transaction or workflow guaranteeing consistency.

For operations backed by a database transaction, the replay record and business operation can be persisted in the same transaction when architecture permits. For external side effects, use idempotency keys, outbox patterns, or sagas/compensation by design; do not assume a database commit can be atomic with an external API call.

## 9. Timestamps in Authentication Protocols

Timestamps appear in many protocols, but their semantics differ. Do not apply a generic rule while ignoring the protocol specification.

| Protocol / Component | Relevant Timestamp | Additional Controls |
| --- | --- | --- |
| **JWT / OIDC** | `iat`, `exp`, `nbf`, sometimes `auth_time` | Verify signature, issuer, audience, token purpose, and `jti`/session policy |
| **SAML** | `IssueInstant`, `NotBefore`, `NotOnOrAfter` | Signature, issuer, recipient, audience, `InResponseTo`, and assertion replay cache |
| **HTTP signed request** | Timestamp or `created`/`expires` in signature parameters | Sign timestamp, method/target/body digest, and nonce per profile |
| **TOTP** | Time step used to generate code | Secret protection, small time-step window, and one-time/replay tracking |
| **HMAC API request** | Timestamp in canonical request | HMAC verification, key/client binding, and nonce/replay cache |
| **Challenge-response** | Challenge expiry or creation time | Random challenge, session binding, and consume-once |

### 9.1. JWT: iat, exp, and nbf

- **iat** indicates when the token was issued.
- **exp** indicates when the token expires.
- **nbf** indicates when the token begins to be valid.
- **auth_time** in an OIDC ID Token indicates when the user was authenticated according to the OP.

A token with a recent `iat` does not prove the user recently authenticated; it may have been issued via a refresh token. When protecting against token replay, consider token ID/`jti`, audience, token type, expiry, sender constraints, or session state per the profile.

### 9.2. SAML Assertion

A SAML assertion can use `IssueInstant` and `NotBefore`/`NotOnOrAfter` conditions to bound the acceptance window. The SP must still verify signature, issuer, audience, recipient, destination, and `InResponseTo` per the flow.

An assertion with a valid signature can be replayed while still valid if the SP does not store the assertion ID or lack a replay cache. Timestamps/expiry bound the window, while the assertion ID and consume-once state prevent reuse.

### 9.3. TOTP

TOTP generates codes based on a secret and a time step. Servers typically allow a small window to tolerate clock drift, but a valid code within a time step can be replayed if the server does not track usage per policy.

For sensitive operations, record the accepted time step/counter or apply transaction binding so the same code cannot be reused across multiple transactions. Protect the secret and avoid widening the time window excessively.

## 10. Request Timestamps in HMAC APIs

An HMAC-based API may require each request to carry a timestamp and a nonce. The server follows a conceptual order:

1. Parse the timestamp according to a fixed format.
2. Check that the timestamp falls within the freshness window.
3. Resolve the key ID and client identity from a trusted registry.
4. Construct the canonical request per the profile.
5. Compute and verify the HMAC using constant-time comparison.
6. Verify the nonce has not been consumed.
7. Check audience, scope, and permissions.
8. Process business logic with idempotency if needed.
9. Write a safe audit record.

The actual order may be adjusted to avoid information leakage or wasted CPU, but no side effect may execute before all required checks pass.

Illustrative request example:

~~~http
POST /v1/transfers HTTP/1.1
Host: api.example.test
X-Client-Key-Id: client-42
X-Request-Timestamp: 1795323000
X-Request-Nonce: 7Qz4...random...
X-Request-Signature: base64url-hmac-value
Content-Type: application/json

{"destination":"account-73","amount":250000}
~~~

Timestamp, nonce, and signature must be bound to the body digest, method, authority, and target URI under agreed canonicalization. The example above is not a complete standard protocol; do not copy it directly into production without defining key management, encoding, canonicalization, replay store, and error handling.

### 10.1. Why Must the Timestamp Be Inside the MAC?

If the timestamp lies outside the signed data, an attacker can keep the body and MAC unchanged while replacing the old timestamp with a fresh value. When the timestamp is included in the canonical request, modifying the timestamp causes the MAC to mismatch.

Similarly, the nonce must also be signed. If an attacker can swap the nonce while keeping the MAC valid, the replay cache will not recognize the duplicate request.

### 10.2. Checking Body and URI

If the body is not signed or its digest is not bound, an attacker can preserve the timestamp/MAC while changing the amount, destination, or operation. If the path/authority is not signed, a signature can be transplanted to a different endpoint.

Canonicalization must define the exact byte representation. Avoid parsing JSON and re-serializing it differently between client and server if signatures are computed over raw bytes; or if signing a semantic representation, use an agreed canonical JSON standard.

## 11. Distributed Systems and Multi-Region

In multi-node systems, a request can arrive at any instance; the replay cache and clocks must be shared or synchronized well enough.

Common issues:
- Nodes A and B have different clock offsets.
- Replay requests are sent to two regions.
- Delayed cache replication causes both regions to see the nonce as nonexistent.
- Early cache eviction allows nonces to be accepted again.
- Time service failures cause nodes to generate future timestamps.
- Retry queues redeliver events after the initial request has already succeeded.

### 11.1. Shared Replay Store

Use a shared store with an atomic insert-if-absent primitive or unique constraint on the replay key. In multi-region setups, define the consistency model: eventual consistency can allow the same nonce to be consumed in two regions during replication lag.

For high-consequence operations, require global uniqueness or partitioning/routing ensuring the same replay key always goes through one authority. If that cannot be guaranteed, add business-layer transaction/idempotency guards.

### 11.2. Cache Eviction and Outage

Replay caches require capacity planning, TTLs, and monitoring. Evicting an entry before the freshness window ends reopens replay exposure. When the cache is full or unavailable, do not bypass replay checks for sensitive requests.

Options include:
- Temporarily rejecting requests requiring replay protection.
- Falling back to a durable store with uniqueness guarantees.
- Partitioning by client/tenant.
- Rate-limiting nonce-generating requests.
- Alerting early when memory/latency rises.

Do not retain the replay cache indefinitely; an attacker could send many validly signed requests with distinct nonces to cause resource exhaustion.

### 11.3. Cross-Region Clock Skew

Measure offsets across nodes and set skew tolerances based on observed data. If a region drifts past the threshold, temporarily stop accepting time-signed requests from that region or route to a verification authority with controlled clocks.

Do not widen the global freshness window every time one node misbehaves. Fix time synchronization and isolate the clock-drifted node.

## 12. Timestamps and Webhook/Event Delivery

Webhooks are often resent when the receiver times out or the sender receives no acknowledgement. Timestamps help receivers reject overly old events, while legitimate retries may reuse the same event ID or signature.

A receiver should:
- Verify the sender's signature.
- Check that the timestamp falls within the agreed delivery window.
- Check whether the event ID has already been processed.
- Record the event ID in a durable deduplication store before side effects.
- Handle retries idempotently.
- Retain deduplication records for a duration matching how long the sender may retry.
- Verify event type, tenant, and resource scope.

If the sender retries the same event after a receiver timeout, the receiver can return the stored acknowledgement/result without repeating side effects. Do not reject every retry simply because the event ID has appeared; distinguish unauthorized replay from legitimate delivery retries via idempotent processing.

## 13. Common Risks and Implementation Pitfalls

| Pitfall / Threat | Consequence | Control |
| --- | --- | --- |
| Unsigned timestamp | Attacker replaces old timestamp with fresh one | Sign/MAC timestamp along with the request |
| Timestamp only, no nonce | Replay within the window still succeeds | Nonce/request ID and replay cache |
| Overly wide freshness window | Stolen messages have a long replay window | Window based on latency/skew and risk |
| Overly narrow window | Legitimate requests get rejected | Measure actual clock offset and latency |
| Seconds vs. milliseconds mismatch | Tokens/requests mis-accepted or always expired | Unit contract, strict parser |
| Timezone-less timestamp | Services interpret times differently | UTC and standard format |
| Clock rollback | Old timestamps may be treated as fresh | Time monitoring, replay state, and safe handling |
| Unbound client-supplied timestamp | Client spoofs freshness | Verify signature/MAC and key binding |
| Timestamp signed without body/path | Request tampered or moved across endpoints | Complete canonical request |
| Per-node local replay cache | Replay sent to another node still passes | Shared atomic store or authoritative routing |
| Cache TTL too short | Nonce expires before request window | Retain until `timestamp + max_age + margin` |
| Fail-open on cache outage | Replay goes undetected | Fail closed or durable fallback |
| Nonce consumed after side effect | Concurrent replay can duplicate transaction | Atomic consume before side effect |
| Misused idempotency key | Retry/replay causes duplicate side effects | Separate replay defense from business idempotency |
| JWT checking `exp` only | Token reused within lifetime | `jti`/session/revocation/sender constraint per profile |
| TOTP window too wide | Old codes accepted for too long | Small window, clock sync, and replay tracking |
| Logging full timestamps/request secrets | Data or credential leakage | Redaction and minimal auditing |

## 14. Observability and Operations

Timestamp-based replay protection requires telemetry to know why requests are rejected and whether the system is experiencing clock drift.

Suggested metrics:
- Rate of stale timestamps.
- Rate of future timestamps.
- Clock offset per node/region.
- Rate of invalid signatures/MACs.
- Count of duplicate nonces/request IDs.
- Replay cache hit rate and insert conflicts.
- Replay cache latency, size, eviction, and availability.
- Count of requests rejected due to cache outage.
- Rate of legitimate client/webhook retries.
- Rate of false rejections due to overly narrow windows.

Logs should include reason code, client/key reference, request correlation ID, and normalized timestamp where appropriate. Do not log HMAC secrets, private keys, raw bearer tokens, or full sensitive bodies. Restrict telemetry access since it can reveal activity patterns and client identities.

### 14.1. Alerting and Incident Response

If replay is detected:
1. Identify the affected client/key, request ID, and resource.
2. Check whether the same request was accepted on multiple nodes/regions.
3. Check clock offsets and replay cache health.
4. Determine whether duplicate side effects occurred.
5. Revoke keys/tokens if there are signs of compromise.
6. Cancel or reverse transactions per business recovery policy if possible.
7. Preserve necessary audit evidence and notify owners.
8. Adjust windows, cache, or canonicalization after verifying root cause.

Do not simply increase the freshness window to reduce timestamp errors; doing so can widen the replay window. Investigate time services, latency, parsing, and contracts first.

## 15. Design Example for a Transfer API

A transfer API needs to prevent attackers from replaying signed requests. Each request contains a timestamp, nonce, HMAC signature, and idempotency key.

Flow:
1. The client generates a request ID, random nonce, and UTC timestamp in the agreed unit.
2. The client creates the body and computes its digest.
3. The client builds a canonical representation including method, authority, path, body digest, timestamp, nonce, and key context.
4. The client signs using the HMAC secret.
5. The server resolves the client/key from the registry and verifies the MAC.
6. The server checks that the timestamp falls within the window.
7. The server atomically consumes the nonce in the replay store.
8. The server checks the idempotency key and transaction state.
9. The server checks principal, account, limits, authorization, and fraud policy.
10. The server executes the transfer within a business transaction.
11. The server stores the result under the idempotency key and returns the response.
12. If the client times out and retries, the new request has a fresh timestamp/nonce but uses the same idempotency key; the server returns the stored business result instead of transferring funds a second time.

~~~mermaid
flowchart TD
    A[Client generates timestamp + nonce + idempotency key] --> B[Sign canonical request]
    B --> C[Server verifies client key and MAC]
    C --> D{Timestamp within freshness window?}
    D -- No --> X[Reject stale/future request]
    D -- Yes --> E[Atomically consume nonce]
    E --> F{Nonce already used?}
    F -- Yes --> Y[Reject replay]
    F -- No --> G[Check idempotency and transaction]
    G --> H[Authorization + fraud policy]
    H --> I{Allowed?}
    I -- No --> Z[Reject]
    I -- Yes --> J[Execute side effect once]
    J --> K[Store result and return response]
~~~

In this example, the timestamp limits how long a request can be accepted; the nonce blocks resending the same request; the idempotency key ensures business retries do not transfer money twice. The three mechanisms have distinct responsibilities.

## 16. Testing Timestamp-Based Replay Protection

| Test Case | Expected Result |
| --- | --- |
| Valid timestamp and valid signature | Proceeds to check nonce, authorization, and policy |
| Timestamp too old | Rejected before side effects |
| Future timestamp exceeding skew | Rejected with reason code recorded |
| Modified timestamp with old MAC | MAC verification fails |
| Modified body/path | Signature/MAC fails |
| Resent with same timestamp and nonce | Replay detected |
| Same request sent to two nodes | Only one node consumes the nonce |
| Different nonce but same idempotency key | No repeated business side effect |
| Swapped unsigned nonce | Test must prove the request is rejected |
| Seconds timestamp sent as milliseconds | Parser rejects per contract |
| Timestamp missing timezone | Rejected if format requires timezone |
| Overflowing or malformed timestamp | Safely rejected |
| Clock drift within tolerance | Handled per policy |
| Clock drift exceeding tolerance | Rejected or node isolated |
| Replay cache disconnected | Does not fail open for sensitive operations |
| Replay cache entry evicted early | Test detects replay risk; TTL must be fixed |
| Two concurrent requests with same nonce | Atomic consumption allows only one request |
| Webhook retry with same event ID | Deduplication prevents repeated side effects |
| JWT recent `iat` but old `auth_time` | Does not infer user recently authenticated |
| Replayed SAML assertion ID | Assertion replay cache rejects |
| TOTP code reused within same policy window | Reuse disallowed if policy requires one-time |
| Time service rollback | Does not reopen consumed nonces or freshness |
| Audit/log inspection | Contains no secrets, private keys, or raw tokens |

### 16.1. Performance and Fault-Tolerance Testing

Measure latency of signature verification, replay cache, and atomic inserts under both normal load and bursts. Test cache capacity, TTL cleanup, multi-region replication, and behavior when a node is partitioned.

Do not test only single requests. Replay protection must be tested with concurrent requests, retries, failovers, and clock drift to uncover race conditions.

## 17. Review Checklist

| Question | Indicator of Good Design |
| --- | --- |
| Is the timestamp in the signed data? | Modifying the timestamp causes signature/MAC failure |
| Is request scope signed? | Method, target, body digest, and audience are bound |
| Is the freshness window justified? | Based on latency, clock skew, and risk |
| Is future skew bounded? | Anomalous future timestamps are rejected |
| Are format/units fixed? | UTC, epoch unit, or RFC 3339 is specified |
| Is parsing strict? | No unit guessing or silent value fixing |
| Is server time reliable? | NTP/PTP, monitoring, and alerting |
| Are wall/monotonic clocks used properly? | Cross-node timestamps use wall clock; internal timeouts use monotonic |
| Is there a nonce or request ID? | Each request has a signed unique identifier |
| Is the replay cache atomic? | Concurrent requests cannot both consume |
| Is cache retention long enough? | Does not expire before the request loses freshness |
| Do distributed nodes share state? | Replay cannot be bypassed by switching nodes/regions |
| Is there a cache outage policy? | Sensitive requests do not fail open |
| Is idempotency separated? | Business retries do not create duplicate side effects |
| Do side effects occur after consumption? | Replay guard runs before business processing |
| Do JWT/SAML/TOTP follow specs? | Generic timestamps do not replace specifications |
| Is logging safe? | Does not log keys, tokens, or sensitive bodies |
| Are clock/replay/concurrency tested? | Negative tests and multi-node tests exist |

### Self-Check Scenarios

**Scenario 1:** A request with a valid HMAC and fresh timestamp is sent twice within 10 seconds. Does the timestamp block the second submission?

**Answer:** No. Both requests fall within the freshness window. A nonce/request ID and replay cache are required to detect duplicate submissions.

**Scenario 2:** A client sends a current timestamp, but the timestamp is not inside the HMAC data. What can an attacker do?

**Answer:** An attacker can replace an old timestamp with a fresh one without causing the MAC to fail. The timestamp must be signed together with the request content.

**Scenario 3:** Servers A and B have separate replay caches. An attacker sends the original request to A and the replay to B. What is the risk?

**Answer:** Both may accept it because neither node has seen the nonce. A shared atomic replay store or an authoritative routing strategy guaranteeing uniqueness is required.

**Scenario 4:** A webhook sender retries an event because it received no acknowledgement. Should the receiver execute the side effect again?

**Answer:** No. Timestamps check freshness, while event ID/deduplication and idempotent processing prevent repeated side effects.

**Scenario 5:** A transfer API uses a fresh nonce for every retry. Is that enough to prevent transferring funds twice?

**Answer:** No. A fresh nonce distinguishes request attempts; an idempotency key at the business layer must remain the same to return the old result instead of executing the transaction a second time.

**Scenario 6:** A client sends Unix milliseconds while the server expects NumericDate seconds. Should the server automatically divide by 1000 when the value is large?

**Answer:** Do not guess. The protocol must specify the unit; strict parsers reject invalid formats to avoid ambiguity.

## 18. Key Takeaways

**Timestamps limit how long a message can be accepted, but do not by themselves prevent replay within the freshness window.** Timestamps must be protected by a signature or MAC along with the method, resource, and protected content. Servers need reliable time, consistent formats/units, and a freshness window appropriate for clock skew and latency.

To prevent duplicate submissions, combine nonces or request IDs with a replay cache featuring atomic consume-once operations and sufficient retention. Separate nonces from idempotency keys: nonces prevent request replay, while idempotency keys prevent retries from creating duplicate business side effects. In distributed systems, shared state, clock monitoring, failover policies, and concurrency testing are essential. A timestamp is only one layer in replay protection; signatures/MACs, TLS, authorization, token semantics, and session management must still be implemented independently.
