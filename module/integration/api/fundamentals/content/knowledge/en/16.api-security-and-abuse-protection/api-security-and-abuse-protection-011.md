# Anti-Replay Protection for Sensitive Operations Requiring Origin Verification

An API request can carry a **valid signature, valid identity, and valid data**, yet still must not execute **a second time**. For example, a payment system receives a 500,000 VND refund command validly signed by an authorized partner. If another party captures a copy of that request and replays it, signature verification will still succeed: **a signature proves the message is unaltered and signed by the key holder—it does not prove this is the first time it was sent**.

This is the **replay attack** problem. In the chapter **Protecting APIs Against Untrusted Input and Traffic** of the `INTEGRATION_API_FUNDAMENTALS` module, an API is treated as a communication contract between systems. Therefore, when sensitive operations require **sender verification**, the contract must also specify **validity windows, proof of freshness, how processed requests are recorded, and when retries are permitted**.

## 1. What Is Replay, and Why Is a Valid Signature Not Enough?

Suppose an API receives a partner request:

~~~http
POST /v1/refunds HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Key-Id: partner_a_key_2
X-Request-Timestamp: 1795766400
X-Request-Nonce: request-b7e2
X-Request-Signature: <signature-placeholder>

{
  "payment_id": "pay_901",
  "amount": 500000,
  "currency": "VND"
}
~~~

The IDs, timestamp, and signature above are illustrative examples; **`signature-placeholder` is not a real signature**. The API may use HMAC or asymmetric digital signatures to prove the request came from the holder of the issued key. However, if the server **only checks the signature**, an exact copy of the request still has a valid signature. For refunds, re-delivering it can trigger **duplicate side effects** unless business logic maintains dedicated deduplication.

~~~mermaid
sequenceDiagram
    participant C as Authorized Client
    participant A as Party Holding Request Copy
    participant S as Sensitive API
    C->>S: Validly signed request, nonce N
    S->>S: Verify origin, confirm N unused
    S-->>C: Accept first request per contract
    A->>S: Replay exact request, nonce N
    S->>S: Signature still valid, yet N already seen
    S-->>A: Reject replay or return duplicate result per policy
~~~

The distinction is that **sender authentication** and **anti-replay** answer different questions:

| Question | Required Evidence | What Must Never Be Assumed |
| --- | --- | --- |
| **Who is permitted to send?** | Credentials, signing keys, certificates, or verified identity | Valid identity means all operations are allowed |
| **Was the message altered?** | MAC/signature covering exact content and request context | Valid signature means the request is fresh |
| **Is the message within its acceptance window?** | Timestamp, expiry, and clock policy | Unexpired timestamp means it has never been used |
| **Has this message already been used?** | Nonce, event/request ID, or replay store with atomic check | Unseen on one node means unseen across the whole cluster |
| **May the business action run again?** | Idempotency keys, business constraints, and transaction state | Replay checking alone guarantees system-wide exactly-once |

### 1.1. Distinguishing Replay, Retries, and Legitimate Repeated Requests

**Replay** is resubmitting an already-used message or authentication proof, whether by an attacker or a malfunctioning component. A **retry** may be issued by a legitimate client after a timeout. A **new business request** may share identical payload contents while representing a distinct action.

For example, in a payment API:

- A client resends the **exact intent** after a timeout unsure if it succeeded: this is a **legitimately intended retry**, though the server must still prevent double side effects.
- Another party copies a client's signed request and resends it: this is an **unauthorized replay**.
- A legitimate user submits a second transfer of the exact same amount to the same recipient: this can be a **valid new command**, never rejected merely because its body matches an earlier one.

Therefore, **comparing request bodies for duplicates** cannot identify replays. You need a **specific request or operation identifier**, a freshness policy, and a way to distinguish new intent from re-delivery.

### 1.2. Which Operations Need Anti-Replay Review?

| Operation Type | Possible Consequence of Replay |
| --- | --- |
| **Refunds, transfers, debits** | Duplicate financial transactions or broken reconciliation |
| **Approvals, sign-offs, privilege grants** | Re-executing sensitive decisions outside intended timing |
| **Order creation, voucher issuance, access grants** | Creating unintended extra resources or permissions |
| **Status-update webhooks** | Re-processing events, sending duplicate emails or downstream events |
| **Configuration admin APIs** | Re-applying stale changes or corrupting state |
| **Device-control commands** | Repeating physical actions with real-world impact |

Read-only operations carry fewer mutation side effects, yet replays can still cause **traffic abuse, unwanted data access, or system load**. Evaluate each API by its domain nature, not HTTP method alone.

## 2. Layered Defense Architecture

No single `nonce` field or signature solves the entire problem alone. A sound design layers controls:

~~~mermaid
flowchart TD
    A[External request] --> B[TLS plus format and size checks]
    B --> C[Verify credential, signature, or proof]
    C --> D[Verify identity, permissions, and resource]
    D --> E[Check timestamp and validity window]
    E --> F[Atomically check and record nonce or ID]
    F --> G[Check idempotency and business state]
    G --> H[Persist atomic changes and emit events safely]
    H --> I[Return response per contract]
~~~

Each layer holds distinct responsibilities:

1. **TLS** protects transport against eavesdropping and tampering when configured properly. TLS does not stop someone who obtained a valid request from logs or a compromised host from replaying it.
2. **Signatures or proofs** bind the request to an issued key/credential and verify integrity across covered fields.
3. **Timestamps** bound the time window during which a request may be accepted.
4. **Nonces or message IDs** distinguish a first submission from a repeated use within the defined scope.
5. **The anti-replay store** decides atomically across multi-node deployments which single request gains admission.
6. **Idempotency and business state** prevent duplicate side effects during legitimate client retries, timeouts, or async processing.

**A valid signature, unused nonce, and unexpired timestamp still do not authorize execution** if the caller lacks permissions, the resource belongs to another tenant, limits are exceeded, or state forbids the action.

## 3. Signing Requests to Verify Origin and Content

For service-to-service or webhook integrations using a **shared secret**, **HMAC-SHA-256** is one option: both partner and API hold the key; the partner computes a MAC over a canonicalized message and the API recomputes it to verify. Another option is **asymmetric digital signatures**: the partner signs with a private key and the API verifies with a trusted public key. Both carry different key distribution and rotation models.

### 3.1. What Fields Should Be Signed?

Example of an illustrative **custom signature contract**:

| Field | Purpose |
| --- | --- |
| **HTTP method** | Stops a signature created for `GET` from being reused as `POST` |
| **Canonical path and query** | Binds target operation/resource and query parameters |
| **Hash of raw request body** | Prevents tampering with the body after signing |
| **Timestamp** | Bounds the permitted acceptance window |
| **Nonce** | Detects resubmission of the same request |
| **Key / partner identifier** | Selects the right verification key and binds sender identity |
| **Algorithm / contract version** | Prevents ambiguity when evolving signing rules |

One way to build the signing string:

~~~text
API-HMAC-V1
POST
/v1/refunds
1795766400
request-b7e2
partner_a_key_2
<lowercase-hex-sha256-of-raw-body>
~~~

These lines are joined by `LF` in a fixed order. **No universal standard mandates every API sign this exact string**; both parties must agree on byte encoding, line breaks, URI/query canonicalization, and covered fields before implementation. Prefer standardized profiles/protocols provided by your ecosystem when available instead of inventing custom signing schemes unnecessarily.

The HMAC key **must never appear in the request**. `X-Client-Key-Id` merely looks up a key stored securely on the server; it never proves the sender is authorized to use that key. The server must verify the key is active, belongs to the right client/tenant, and is permitted for that endpoint and signature version.

### 3.2. Verify the Exact Raw Body Bytes

Two JSON payloads can represent identical data while having **different bytes**:

~~~json
{"amount":500000,"currency":"VND"}
~~~

~~~json
{
  "currency": "VND",
  "amount": 500000
}
~~~

If the client signs the **raw body** of the first version, the server must not parse JSON and re-serialize it into the second version to verify the signature. Re-serialization alters field order, whitespace, Unicode escaping, or number formatting. For raw-body signing contracts, hash the **exact received bytes covered by the signature scope** after contracted transport decodings.

Specify explicitly how proxies rewriting URIs, transcoding payloads, compressing bodies, or frameworks pre-parsing bodies interact with the verifier. **Never verify one representation while executing another** without strict equivalence and integrity guarantees.

### 3.3. Avoiding Canonicalization Vulnerabilities

When signing query strings, both sides must agree on:

- Percent-encoding rules and uppercase/lowercase hex digits.
- Parameter sorting and handling of duplicate parameter names.
- Differences between `/orders/1`, `/orders/1/`, and paths with dot segments.
- Which headers are signed, duplicate header folding, and whitespace trimming.
- Whether paths are signed before or after reverse-proxy route rewrites.
- Encoding and length bounds for timestamps, nonces, and key IDs.

If the API verifies one path while the router or ORM acts on another, a signature can pass for content interpreted differently downstream. **Exact canonical request specs and cross-language test vectors** are essential across Java, JavaScript, Go, and other clients.

### 3.4. Verify MACs Without Leaking Keys

For HMAC, use established cryptographic libraries, check signature format and length, select the trusted key, and compare MACs using **constant-time comparison** to avoid timing side channels. Never log secrets, raw signatures, or complete `Authorization` headers.

An API may also use asymmetric signatures, keeping only the **private key** secret on the sender while distributing public keys with strict identity, version, and expiration bindings. Asymmetric signatures **do not automatically solve replay**: old messages remain cryptographically verifiable.

## 4. Timestamps Bound the Window, Yet Are Insufficient Alone

A signed request may carry a Unix timestamp in seconds:

~~~http
X-Request-Timestamp: 1795766400
~~~

Suppose the server tolerates clock skew up to **300 seconds** from server time. Under this illustrative bound, the preliminary check is:

\[
|t_{\text{server}} - t_{\text{request}}| \le 300\ \text{seconds}
\]

Requests outside that window are rejected **before any side effect**. The timestamp must be included inside the signed payload; otherwise anyone holding a copy could rewrite the timestamp to extend validity without breaking the signature.

Still, **within those 300 accepted seconds, the exact same request can be replayed repeatedly**. Time windows bound *duration* of exposure, not *count* of uses.

### 4.1. Handling Clock Skew

Clients and servers never stay perfectly synchronized. APIs should:

- Synchronize clocks on both sides per operational policy.
- Publish timestamp format, unit (**seconds vs. milliseconds**), timezone if formatted as strings, and allowed skew.
- Bound **future timestamps**, not only stale ones.
- Enforce identical policies across all processing nodes, gateways, and regions.
- Avoid widening the acceptance window massively just to hide clock-sync bugs.

A 5-minute tolerance is an **example**, not a mandatory standard or universal safety guarantee. Wider windows give captured requests more time to be replayed.

## 5. Nonces and the Anti-Replay Store

A **nonce** (*number used once*) is an identifier freshly generated by the client for each signed request transmission. Nonces should normally come from a **cryptographic random generator** with sufficient entropy or an ID scheme guaranteeing high uniqueness within the required scope.

~~~http
X-Request-Nonce: 3d90906a-2b44-40ca-8a24-f2a59f8c4bd1
~~~

Nonces must be **covered by the signature** and scoped by **verified key/client identity**. Checking raw nonce strings globally without an identity boundary lets two unrelated partners collide and block each other. Storing nonces in single-process memory lets replays bypass checks by hitting another node.

### 5.1. Atomic Verification Across Multi-Node Systems

Suppose the API runs across three instances and two copies with the same nonce arrive simultaneously:

~~~mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Replayed Request
    participant A as API Node A
    participant B as API Node B
    participant S as Shared Replay Store
    R1->>A: Nonce N, valid signature
    R2->>B: Nonce N, valid signature
    A->>S: Record N if absent
    B->>S: Record N if absent
    S-->>A: Success for exactly one request
    S-->>B: N already exists
    A->>A: Proceed to business checks
    B-->>R2: Reject or handle duplicate per contract
~~~

**Check-then-set must never be split** like:

~~~text
if nonce not in cache:
    cache[nonce] = true
    execute_sensitive_action()
~~~

Two nodes can both see the nonce absent before either writes. Use an **atomic primitive** such as a database unique constraint inside a transaction, a shared store's atomic set-if-absent with TTL, or an equivalent guarantee ensuring only one request wins within the protected scope.

Conceptual example on a store supporting atomic conditional writes:

~~~text
replay_key = (verified_client_id, signature_version, nonce)
accepted = atomic_set_if_absent(replay_key, "seen", ttl)
if not accepted:
    reject_as_replay()
~~~

**This is pseudocode**, not a specific library API. Evaluate store availability, consistency, failover, and data-loss characteristics. An in-memory cache that drops keys on restart/failover cannot provide hard anti-replay guarantees; financial transactions typically require a durable idempotency table or business identifier persisted inside transactions.

### 5.2. Nonce Retention Must Span the Full Acceptance Window

A subtle flaw is allowing **±5 minutes** of timestamp skew while keeping nonces for only **5 minutes from first seen**.

Suppose a request carries timestamp **12:05**, arrives early, and is accepted at **12:00**. If its nonce expires at **12:05** while the request remains acceptable until **12:10**, that same request looks fresh again during the second half of the window.

Therefore, when permitting both past and future skew, retain nonces **at least past the latest moment the request could still be accepted**, plus a safety margin for clock drift and processing jitter. An illustrative policy formula:

~~~text
nonce_expires_at >= request_timestamp + allowed_past_age + safety_margin
~~~

For requests stamped in the allowed future window, TTL measured from receipt time must exceed the simple past window. Letting a replay record expire while the request remains valid defeats anti-replay.

### 5.3. Handling "Nonce Recorded, Yet Business Action Incomplete"

Merely writing **`nonce = seen`** and then calling payments creates a failure mode:

1. Node records the nonce.
2. Node crashes before issuing the refund.
3. Legitimate client retries and gets rejected as a replay.
4. The refund never happened, yet the client cannot safely proceed per contract.

For reliability, separate **"request admitted"** from **"business action completed"** via states like `processing` / `succeeded` / `failed` with lookup or recovery flows. For operations crossing outside the database, durable idempotency records, transaction/outbox patterns, and reconciliation may be required; **never promise end-to-end exactly-once solely by recording nonces**.

Define behavior when the replay store itself fails: for sensitive financial operations, **never bypass replay checks** just to preserve availability. Return a temporary error with zero side effects under an appropriate fail-closed policy.

## 6. Anti-Replay vs. Idempotency: Related, Yet Not Identical

**Anti-replay** rejects **unauthorized reuse of old request proofs**. **Idempotency** lets legitimate clients retry an operation with the **same business intent** without duplicating side effects.

| Aspect | Anti-Replay | Idempotency |
| --- | --- | --- |
| Focuses on | Freshness of message, proof, or credential | Preventing duplicate execution of one business intent |
| Typical identifiers | Nonce, `jti`, signed event ID | `Idempotency-Key`, operation ID, transaction ID |
| Scope | Sender identity and validity window | Subject/tenant, endpoint, payload, and contract TTL |
| On duplicate | Rejects or marks already used | Replays saved result or returns in-progress status |
| Limitation | Does not guarantee external services run only once | Does not authenticate senders or stop unauthorized callers from reusing keys |

Example client sending **`POST /v1/refunds`**:

~~~http
POST /v1/refunds HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: refund-pay_901-attempt_1
X-Request-Timestamp: 1795766400
X-Request-Nonce: first-request-uuid
X-Request-Signature: <signature-placeholder>
Content-Type: application/json

{"payment_id":"pay_901","amount":500000,"currency":"VND"}
~~~

After a network timeout, the legitimate client constructs a **fresh request with a new nonce and new signature**, while **preserving the exact `Idempotency-Key`** and matching business parameters per contract. Anti-replay accepts the fresh signed transport message, while the idempotency layer recognizes the **same refund intent** and **does not refund twice**.

If an attacker holds a copy of the original request and replays it with the **old nonce**, anti-replay rejects it. If the attacker steals the **signing key or takes full control of the client**, they can mint fresh nonces and signatures; anti-replay alone cannot defend against that—requiring authorization, limits, transaction bounds, monitoring, and breach response.

### 6.1. `Idempotency-Key` Policies

If an API supports idempotency, publish:

- Clients generate a fresh key **per distinct business intent**, never reusing keys across separate transactions.
- Key scope binds to **client/tenant and operation**, preventing accidental collisions across callers.
- Which business fields determine **matching payloads**; reusing a key with different content returns a contracted error.
- Result retention lifetime and behavior after key expiry.
- Responses when the initial attempt is **in progress**, **completed**, or **failed**.
- Timeout, retry, and async handling plus status lookup via operation ID.

**`Idempotency-Key` is neither a password, a signing nonce, nor proof of identity.** The server must still authenticate, authorize, and verify signatures where required.

### 6.2. State Idempotency vs. Zero Side Effects

An endpoint setting state to `confirmed` might not alter database state on a second run, yet could still **send two emails, generate two invoices, or emit two events** unless side effects are controlled. True safe repetition requires binding **events, outbox rows, payments, and stored responses** to the same operation identity or deduplication mechanism.

## 7. Verifying Signed Webhooks and Preventing Duplicate Event Processing

Webhooks are a special case: providers sign HTTP requests and push them to your receiver. **Providers routinely retry when they fail to receive a success response.** Thus repeated delivery is not automatically an attack.

Illustrative message:

~~~http
POST /v1/webhooks/payments HTTP/1.1
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: <signature-placeholder>

{
  "id": "evt_440",
  "type": "payment.succeeded",
  "data": {
    "payment_id": "pay_901",
    "order_id": "ord_901"
  }
}
~~~

**This is not a universal webhook format.** Header names, signing strings, algorithms, and event payloads follow the issuing provider's docs. Never apply one provider's signature formula to another.

### 7.1. Webhook Ingestion Pipeline

1. **Limit request size**, check `Content-Type`, and require HTTPS.
2. **Read raw body** exactly per the signature profile; never alter or re-serialize before verifying.
3. **Select the trusted verification key** by provider, endpoint, or key ID if supported.
4. **Verify MAC/signature and timestamp**; reject unverified requests before touching events.
5. **Extract event ID and type** only after verification, then check in an appropriate state store whether the event was already received/processed.
6. **Persist/enqueue the event atomically** and trigger side effects only after winning the claim to process it.
7. **Respond per webhook contract**. For valid already-processed events, many systems return **`2xx`** so the provider stops retrying, per provider rules.

The body's event ID **must only be used for deduplication after verifying event authenticity and integrity**. If an unauthenticated party could declare an arbitrary event ID and make your server mark it processed, they could suppress genuine future events.

A deduplication record can use a composite key:

~~~text
(verified_provider_id, event_id)
~~~

Providers may redeliver the same event ID with fresh timestamps and signatures on each retry. Here, **transport request nonce/timestamp** and **business event ID** differ. Transport anti-replay stops reusing stale proofs, while event-ID deduplication stops applying one event twice.

### 7.2. Duplicate Events and Out-of-Order Events Are Two Separate Problems

`payment.succeeded` and `payment.failed` webhooks can arrive out of order due to queues or retries. Event-ID deduplication only handles duplicates of the same event, not **ordering** across different events.

Consumers must inspect business state, reliable sequence/version numbers if provided, or query source state per contract before transitioning resources. Never let an older event overwrite newer state merely because it is the first time that event ID was seen.

### 7.3. Does Returning `2xx` for Duplicate Events Contradict Anti-Replay?

Not necessarily. Distinguish **requests accepted to execute new effects** from **requests acknowledged as already-processed events**:

- A request with an **invalid signature** is rejected regardless of event ID.
- A request reusing an **expired/replayed transport proof** may be rejected per auth policy.
- A **valid provider retry carrying a fresh proof** for a previously handled event ID can return `2xx` **without re-running business effects**.

Publish these distinctions clearly so rejecting duplicates never traps providers in infinite retry loops.

## 8. Sender-Constrained Tokens: Reducing Risk from Leaked Bearer Tokens

With **plain Bearer access tokens**, anyone holding the token string can wield its permissions until expiry. TLS protects transit yet cannot stop a token leaked in logs or stolen from a compromised host from being replayed.

Some integrations need **sender-constrained tokens**, binding the token to cryptographic proof from the sender:

| Mechanism | Origin Proof and Replay Mitigation | Considerations |
| --- | --- | --- |
| **mTLS-bound access token** | Token bound to client TLS cert/key; resource server verifies binding | Requires mTLS and binding verification; a compromised client holding the key can still use it |
| **DPoP** | Client sends signed JWT proof covering method, URI, time, `jti`, etc. | Resource server must check token binding, proof, time, `jti`/nonce, and context |
| **Custom request HMAC / signature** | MAC/signature over request fields plus nonce/timestamp per contract | Requires key management, canonicalization, replay store, and consistent errors |

**DPoP** (Demonstrating Proof of Possession, RFC 9449) is more than sticking an arbitrary signature in a header. Proofs must be validated per profile: `htm` (HTTP method), `htu` (target URI per DPoP rules), `iat` (issued at), `jti` (proof ID), access-token binding via `ath` on protected resources, plus **server-issued nonces when enforced**. Resource servers must stop proof replay within the valid scope and window.

DPoP does not defeat a **fully compromised client**: if malware can invoke the private key or signing environment, it can mint valid fresh proofs. Neither does mTLS stop abuse from a compromised legitimate client. Both stop **simple bearer-token string theft/replay**, while still needing business authorization and idempotency.

### 8.1. Why Signed JWT Access Tokens Do Not Equal Replay-Proof Requests

A JWT access token's signature proves the issuer minted it and claims were not altered—**not that each HTTP request is bound to a single use**. When an API accepts tokens purely as bearer credentials, any valid copy of an unexpired JWT works on other requests. Use sender constraints or properly designed request proofs when risk warrants it.

## 9. Verification Order at the Resource Server

A sensitive API may define this logical processing sequence:

~~~text
1. Receive request over protected transport; enforce size and format limits.
2. Identify supported signing/proof profile and client identity.
3. Verify signature or proof over exact specified bytes/fields.
4. Validate token/credential, permissions, audience, tenant, and resource.
5. Validate timestamp, expiry, and nonce/message ID.
6. Atomically record replay marker; handle duplicates per contract.
7. Check idempotency key and business state.
8. Persist transaction and events consistently; store outcome/operation ID.
9. Return outcome or lookup details reflecting real state.
~~~

This is a **conceptual order**, not a rigid mandate for every stack. For instance, an API may authenticate credentials before checking signatures, and resource permissions may require DB reads. The invariant is **zero side effects prior to authentication, authorization, and anti-replay checks**.

### 9.1. Signed Request Handler Pseudocode

~~~text
function handle_sensitive_request(req):
    validate_transport_and_size(req)
    fields = parse_strict_signature_headers(req)
    client = lookup_active_client_and_key(fields.key_id)
    if client is absent:
        reject_authentication()

    canonical = canonicalize_exact_request(req, fields)
    if not verify_signature(client.key, canonical, fields.signature):
        reject_authentication()

    if not timestamp_within_allowed_window(fields.timestamp):
        reject_as_expired_or_invalid()
    authorize(client.identity, req.operation, req.tenant, req.resource)

    # Crucial: shared check-and-record store across all nodes.
    result = claim_request_atomically(
        client.identity,
        fields.nonce,
        fields.timestamp
    )
    if result == DUPLICATE:
        return handle_replay_or_lookup_existing_result()
    if result == STORAGE_UNAVAILABLE:
        return reject_without_executing_sensitive_action()

    operation = validate_or_lookup_idempotent_operation(req)
    execute_once_with_transactional_guards(operation)
    return recorded_result_or_status(operation)
~~~

This pseudocode illustrates control flow only; it **does not express full transactional coupling** between the replay marker, idempotency record, and target store. If claiming succeeds yet downstream fails, provide recovery/status models rather than throwing exceptions that lock out valid retries permanently.

### 9.2. Rate Limiting and Verification Cost

Digital signatures, DB lookups, and replay-store writes cost compute. Floods of forged signatures can load servers even when signatures fail. Pair with:

- Body/header size and request-count limits.
- Rate limits by IP, client identity, or suitable boundary without trusting self-asserted identity headers.
- Bounds on key-ID lookups and strict nonce/timestamp formats.
- Efficient verification pipelines that never skip security checks.
- Monitoring replay-store latency to avoid bottlenecks.

Never let an arbitrary megabyte-long nonce enter cache keys or logs; bound syntax and length upfront.

## 10. HTTP Errors and Contracted Responses

There is no **single standard HTTP status** reserved exclusively for all replay cases. Publish exact status meanings and retry behavior per failure mode.

| Scenario | Typical HTTP Status to Consider | Client Action |
| --- | --- | --- |
| Missing or invalid credentials/signature | **`401 Unauthorized`** when using compatible auth challenge | Check credentials or re-sign per contract |
| Authenticated yet unauthorized for action | **`403 Forbidden`** | Do not retry verbatim with same permissions |
| Malformed timestamp or nonce | **`400 Bad Request`** | Fix request, clock, or serialization |
| Reused proof rejected as replay | **`409 Conflict`** or other defined app error | Query previous result; do not replay blindly |
| Operation in progress with same idempotency key | **`409`**, **`202`**, or contracted response | Poll operation ID or retry per policy |
| Same idempotency key with different payload | **`409 Conflict`** or published equivalent | Never reuse keys across distinct intents |
| Replay-verification store unavailable | **`503 Service Unavailable`** | Never assume success; reconcile / retry safely |
| Rate limit exceeded | **`429 Too Many Requests`** | Slow down; honor `Retry-After` if present |

With HTTP authentication, `401` requires appropriate `WWW-Authenticate` challenges; never assume a custom signing header automatically shares `Bearer` challenge syntax. For custom app error codes, follow published HTTP statuses and recovery guidance.

Illustrative replay error using Problem Details:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/request-replayed",
  "title": "Request has already been received",
  "status": 409,
  "code": "REQUEST_REPLAY_DETECTED",
  "detail": "The request has already been recorded and will not execute again.",
  "request_id": "req_901"
}
~~~

`application/problem+json` follows Problem Details (RFC 9457), with `code` and `request_id` as contract extensions. Never echo signatures, secret keys, token payloads, or **another client's** processing data to explain duplicates.

**Do not return `409` automatically for every duplicate.** For valid verified webhooks already processed, `2xx` without duplicate effects often prevents endless provider retries. For idempotent payment APIs, returning the prior outcome on matching key + payload may be contracted. State rules clearly.

## 11. Edge Cases That Break Anti-Replay Mechanisms

| Scenario | Risk | Safeguard to Verify |
| --- | --- | --- |
| Timestamp valid yet request already used | Replay inside acceptance window | Nonce/`jti`/event ID and atomic replay store |
| Nonce cached in single-instance RAM | Replay succeeds on another instance | Shared state store or appropriate session design |
| Nonce TTL shorter than acceptance window | Replay succeeds after key eviction | Derive expiry from timestamp plus full window |
| Two identical-nonce calls arrive concurrently | Both pass non-atomic check-then-set | Unique constraint or atomic claim |
| Replay store loses data on failover | Old requests appear fresh again | Assess durability, fail-closed policy, domain guards |
| Nonce recorded before crash prior to transaction | Valid retries locked out with no outcome | Persist processing/result states, recovery, idempotency |
| Signed body only without method/path | Endpoint or params swapped while MAC holds | Sign full request context in canonical format |
| Body parsed/re-serialized before verification | Signature mismatch or differential parsing | Verify exact raw bytes per profile; align parsers |
| Signing key compromised | Attacker mints new requests with fresh nonces | Key revocation/rotation, scopes, limits, abuse alerts |
| Leaked bearer JWT still unexpired | Token replayed freely despite valid signature | Token protection, short lifetimes, sender constraints |
| Webhook retried after timeout | Consumer duplicates effects or errors endlessly | Event-ID deduplication; respond per provider contract |
| Out-of-order events | Passes dedup yet corrupts state machine | Sequence/version checks and business invariants |
| Regional clock skew | False rejections or overly wide windows | Clock synchronization and published tolerance |
| Key rotated mid-flight | Valid requests rejected or misattributed | Overlapping rotation windows and explicit key IDs |
| Identical nonces across two tenants | One tenant blocks another's request | Scope replay keys by verified identity/tenant/profile |

### 11.1. Never Let Unauthenticated Nonces Block Real Requests

Recording a nonce into the replay store **before verifying the signature** lets an attacker submit a predicted nonce from another request to **pre-claim** the key and block the legitimate request.

Verify cryptographic proofs and bind to a **trusted identity** before marking any nonce seen, unless another mechanism prevents pre-claiming and DoS. Likewise, avoid making nonces predictable public keys across contexts.

### 11.2. Cross-Endpoint or Cross-Version Replays

If one signing key spans multiple APIs or signature versions, a request signed for Action A might be submitted to Action B when canonical inputs omit method, path, audience, or profile. Dedicated per-system keys and **domain separation** (such as version prefix `API-HMAC-V1`) reduce ambiguity, though full operation context must still be signed.

Similarly, token `audience` limits target resource servers; **token audience** and **per-request signature binding** solve related problems without replacing one another.

### 11.3. Logs and Diagnostics Can Also Become Replay Sources

Never log full raw webhooks, MAC/signature headers, authorization credentials, or secret tokens in multi-user log systems. For tracing:

~~~json
{
  "request_id": "req_901",
  "client_id": "partner_a",
  "key_id": "partner_a_key_2",
  "operation": "refund.create",
  "verification": "signature_valid",
  "anti_replay": "duplicate",
  "http_status": 409,
  "logged_at": "2026-11-27T08:00:03Z"
}
~~~

This example log **omits secrets**. You may log internal nonce references or keyed hashes for policy-governed forensics, while avoiding storing enough raw data for log readers to reconstruct requests. Restrict log access, retention, and metric cardinality—never put random nonces into metric labels.

## 12. Testing Anti-Replay Across the Full Request Lifecycle

Testing one valid signature and one invalid signature is insufficient. Cover **concurrency, timeouts, crashes, multi-node setups, and business-state transitions**.

| Test Case | Expectation |
| --- | --- |
| Valid request, valid signature, fresh nonce | Passes anti-replay and runs only if authorized/valid |
| Old request replayed byte-for-byte, same nonce | Side effects never execute a second time |
| Identical request sent concurrently to two nodes | Exactly one claim succeeds within contracted scope |
| Modified body with original signature | Rejected at integrity verification |
| Swapped HTTP method or signed path | Signature/proof fails verification |
| Altered timestamp with original signature | Fails verification |
| Timestamp too old or too far in future | Rejected per published window |
| Two valid clients pick identical nonce | No false collision when replay keys are scoped properly |
| Oversized or malformed nonce | Rejected before loading the replay store |
| Unauthenticated call tries to pre-claim nonce | Does not block subsequent validly signed request |
| Multiple replicas with local caches | No cross-replica anti-replay bypass |
| Node crashes after claiming nonce | Lookup/recovery flow prevents duplicate refunds or silent drops |
| Replay store unavailable | Sensitive action blocked under fail-closed policy |
| Valid retry with new nonce and same `Idempotency-Key` | No duplicate business effect; contracted result/status returned |
| Retry with same `Idempotency-Key` and different payload | Rejected per key-reuse policy |
| Duplicate webhook event with fresh proof | No duplicate effect; responds per provider contract |
| Out-of-order webhook events | Business state invariants preserved |
| Valid token lacking permission or wrong tenant | Business action denied despite valid signature/nonce |
| Deactivated Key ID | Rejected per rotation/revocation policy |
| Proxy alters path or encoding | Canonicalization matches consistently; zero verification bypasses |

Beyond HTTP status codes, inspect **actual transaction counts, state versions, outbox events, emitted emails/webhooks, and idempotency records**. Seeing `409` on a replay does not prove the refund was not executed twice.

### 12.1. Cross-Language and Cross-Version Compatibility Testing

If a Java client signs requests verified by a Node.js server, build **fixed test vectors** specifying UTF-8 raw bodies, methods, URIs/queries, timestamps, nonces, expected canonical bytes, and expected signatures. Test Unicode, varied JSON key orders, whitespace, percent-encoding, duplicate query params, and path normalization.

When rotating signature versions, run old and new profiles concurrently over a bounded migration window with explicit key IDs and signature versions; never accept weak algorithms just because a header requested them.

## 13. Design Workflow for a Sensitive Endpoint

Suppose you are adding `POST /v1/refunds` for partners. Walk through these steps:

1. **Define side effects and permission scope:** who may refund, which amounts, which payments/tenants, and what caps apply?
2. **Choose sender authentication:** OAuth/mTLS/DPoP, HMAC, or asymmetric signatures matching your trust model.
3. **Publish signed bytes/fields**, algorithms, versions, key IDs, key storage, and rotation.
4. **Publish freshness rules:** timestamp format, skew tolerance, nonce/request IDs, uniqueness scope, and retention.
5. **Implement atomic replay claims** with durability suited to multi-node and multi-region deployments.
6. **Design business idempotency:** keys/operation IDs, `processing`/`succeeded`/`failed` states, retries, and timeout lookups.
7. **Bind transactions and events:** prevent duplicate refunds or notifications; add crash-recovery workflows.
8. **Publish HTTP statuses, Problem Details, and retry policies** for bad signatures, expired requests, replays, in-progress calls, and outages.
9. **Test attacks and operational failures:** byte-exact replays, concurrency, path changes, clock skew, failovers, duplicate jobs, and late webhooks.
10. **Monitor operations and incident response:** detect replay patterns without logging secrets; maintain key/token revocation procedures.

### Practice Scenario

Partner `partner_a` sends a valid refund request for `pay_901` of `500,000 VND`. It is HMAC-signed with timestamp `12:05`, nonce `N1`, and `Idempotency-Key` `K1`. The server permits `±5 minutes` of clock skew. Two API instances process concurrently; after one records `N1`, the process crashes before sending the response. The partner retries the transaction using nonce `N2`, a new signature, and the same `K1`. Meanwhile, a third party replays the byte-exact copy of request `N1` at `12:07`.

Explain:

1. Why do both initial request `N1` and its `12:07` copy carry **valid signatures**, yet only one may proceed?
2. Which components must the replay-store key include, and until when must `N1` be retained?
3. Why must checking and recording the nonce be atomic across both instances?
4. For the legitimate partner's `N2`/`K1`, what state must the server inspect before deciding whether to refund?
5. How must records and transaction boundaries be structured to avoid **locking the nonce without refunding** and avoid **double refunding**?
6. If a refund-confirmation webhook arrives twice with fresh signatures and the same event ID, how should the consumer respond?
7. If the HMAC key leaks, why are nonces and timestamps **not enough** against someone able to sign fresh requests?

**Solution Outline:** `N1` is claimed once atomically scoped to the partner identity; the `12:07` copy is flagged duplicate despite a valid signature and unexpired timestamp. The replay record must live at least through the full timestamp acceptance window. `N2` is fresh at the signing layer while carrying the **same business intent `K1`**; the server looks up prior results/processing state to prevent double refunds. Against crashes, use durable records/transactions and recovery flows; deduplicate verified webhooks by event ID. If signing keys leak, revoke/rotate keys and enforce privilege/limit bounds rather than relying on fresh nonces alone.

**Key Takeaway:** **Origin verification does not equal anti-replay.** Signatures or proofs verify sender and integrity; **timestamps** bound exposure windows; **nonces/`jti`/event IDs backed by atomic replay stores** catch reuse; **idempotency and business invariants** prevent duplicate side effects during valid retries. For sensitive APIs, design these layers together as one **consistent, testable, and crash-recoverable contract**.
