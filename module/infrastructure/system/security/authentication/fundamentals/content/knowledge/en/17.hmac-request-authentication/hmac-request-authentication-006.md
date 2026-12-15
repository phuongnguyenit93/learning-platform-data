# Replay prevention — Preventing replay of HMAC-signed requests

> **Chapter:** HMAC request authentication  
> **Topic:** Replay prevention  
> **Scope:** This lesson belongs to the SECURITY_AUTHENTICATION_FUNDAMENTALS module, covering identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. It focuses on replay prevention in HMAC-based HTTP request authentication, trust boundaries between client and verifier, timestamps, nonces, canonical requests, state caching, and safe retry handling.

## 1. What is a replay attack?

A **replay attack** occurs when an attacker intercepts a valid message or request and resends it to repeat an action, reuse access rights, or trick the system into treating it as a new request. The attacker does not necessarily need to know the secret used to create the message; simply copying an already-accepted message and resending it while the verifier still accepts it is enough.

For example, an internal service uses HMAC to authenticate requests. A client sends a transfer request for 500,000 VND with a valid HMAC signature. An attacker captures the request on a compromised host or exposed log and resends the exact request. If the server checks only the signature without verifying time, nonce, or prior-use state, the second request can execute the transaction again.

**HMAC proves integrity and control of the shared secret key**, yet an HMAC signature by itself does not state that a message may only be used once. The exact same message, key, and content always yield the exact same MAC. Thus, the verifier needs anti-replay metadata and state to distinguish fresh requests from already-accepted ones.

### Learning objectives

After this lesson, learners can:

1. Explain why a valid HMAC signature can still be replayed.
2. Distinguish timestamps, nonces, request IDs, and idempotency keys.
3. Design canonical requests so signatures bind method, authority, path, query, body, and context properly.
4. Verify HMACs, check timestamps, and consume nonces in a secure order.
5. Build replay caches with atomic operations and consistency across multiple instances/regions.
6. Separate replay prevention from valid retry handling and duplicate transaction prevention.
7. Evaluate key rotation, clock skew, proxies, tenant scope, and operational failure modes.

## 2. What does HMAC authenticate and what does it not?

**HMAC (Keyed-Hash Message Authentication Code)** is a mechanism for creating a message authentication code based on a cryptographic hash function and a shared secret key. With HMAC-SHA-256, the client and server use the same secret to compute and verify the MAC.

~~~text
Client:
  canonicalRequest = canonicalize(request, timestamp, nonce)
  mac = HMAC-SHA-256(sharedSecret, canonicalRequest)

Server:
  expectedMac = HMAC-SHA-256(sharedSecret, canonicalRequest)
  accept only if expectedMac matches supplied MAC
~~~

HMAC allows a verifier to check:

- The request was created by a party controlling the corresponding secret key, assuming the key has not been exposed.
- Signed request components were not altered after signing.
- A request can be bound to a specific client/key ID and receiving service.

HMAC **does not automatically provide**:

- **Replay protection:** the exact same signed request can be resent.
- **Encryption:** request content remains readable without TLS or another confidentiality layer.
- **Non-repudiation:** both client and server know the secret, so either can produce the MAC; a third party cannot prove who created it from the MAC alone.
- **End-user authentication:** a service key usually authenticates a workload/client, not the human sitting at a browser.
- **Authorization:** a valid key does not mean the client is permitted to perform every action.
- **Protection after secret compromise:** an attacker possessing the secret can sign brand-new requests with fresh timestamps and nonces.

Consequently, HMAC request authentication is generally suited for server-to-server, device, or workload integrations capable of safeguarding secrets. Never embed a shared secret in JavaScript downloaded to browsers or widely distributed mobile apps and treat it as confidential; users or malware can extract it. For end-user authentication, consider OIDC/OAuth, passkeys/WebAuthn, or appropriate protocols.

## 3. Replay can happen even when both TLS and HMAC are valid

TLS protects the transport connection and HMAC authenticates requests by key; the two mechanisms solve different problems.

- TLS protects data in transit, authenticates the server, and optionally authenticates the client depending on configuration.
- HMAC enables the application to verify request content under its own keys and policies.
- Replay prevention stops an already-accepted valid request from being reused as a new transaction.

Replay can occur when:

- An endpoint receives the same request twice due to retries or attacker retransmission.
- Logs, tracing, proxies, endpoints, or monitoring tools expose a signed request.
- A request is forwarded through an intermediary service with authority to resend it.
- An API accepts identical signatures for a long duration.
- Independent servers do not share nonce state, causing each server to treat the same request as new.
- A request signed for one service/tenant is submitted to another service/tenant because the canonical request failed to bind the target.

**Example:** the HMAC signature of an invoice-creation request is untouched. An attacker resends the exact request 3 seconds later. If the verifier checks only HMAC and whether the timestamp is inside a 5-minute window, the second request still has a valid signature and valid timestamp. Timestamps alone limit the replay window but do not stop replays inside that window.

## 4. Three common components: timestamp, nonce, and signature

A common design combines:

- **Timestamp:** time when the client created the request, typically Unix time in seconds or milliseconds. The server accepts requests only within a permitted time window.
- **Nonce (number used once):** a fresh random value for each signed request. The server records used nonces to reject repeated requests.
- **HMAC:** a signature covering timestamp, nonce, and request content/context so an attacker cannot modify anti-replay fields while keeping a valid signature.

Header example:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.internal.example
X-Key-Id: workload-42-key-3
X-Signature-Version: 1
X-Timestamp: 1795320000
X-Nonce: 7G4fJp9zW1rQm2xK8vN6aA
X-Content-SHA256: <base64url-body-digest>
Authorization: HMAC-SHA256 <base64url-mac>
Content-Type: application/json
~~~

These header names are **illustrative conventions**, not mandatory HTTP standards. What matters is that both client and server agree on format, canonicalization, time units, encoding, and signed data scope.

### Role of each component

| Component | Purpose | If missing |
| --- | --- | --- |
| HMAC | Verifies integrity and secret possession | Attacker can alter timestamp/nonce/body if metadata is unsigned. |
| Timestamp | Bounds how long a request can be accepted | Exposed nonces could be retried much later if caches are cleared or lack proper TTLs. |
| Nonce | Distinguishes individual request creations and prevents reuse in window | Identical requests can be replayed repeatedly while timestamp stays valid. |
| Body digest | Binds body content to signature | Body can be altered unless directly or indirectly signed. |
| Method/authority/path/query | Binds target and HTTP action | Signature can be transplanted to another endpoint or service. |
| Replay store | Records already-accepted nonces | Concurrent requests or multiple instances may accept the same nonce. |

Timestamps and nonces are not secrets. They are useful only when signed via HMAC and verified against proper state by the verifier.

## 5. Timestamp: bounding the acceptance window

The server generally accepts a request when the timestamp is sufficiently close to current time:

~~~text
abs(serverNow - requestTimestamp) <= allowedClockSkew
~~~

For example, policy allows up to 300 seconds (5 minutes) of skew. This is illustrative; systems must choose the window based on clock accuracy, network latency, retry behavior, and risk level. Wider windows give attackers longer to attempt replays if nonce caches fail.

### Why are timestamps insufficient?

Suppose a request is created at 10:00:00 and the server accepts timestamps within ±5 minutes. The first valid request arrives at 10:00:02. An attacker resends the exact request at 10:00:20. The timestamp is still inside the window and the HMAC is still valid. If the server does not remember used nonces, the replay succeeds.

### Clock synchronization

Timestamp-based protocols rely on client and server clocks:

- The server must synchronize its clock via trusted time sources and monitor clock drift.
- The client must handle clock skew; do not blindly rewrite timestamps from server responses without clear rules.
- Choose explicit units (seconds or milliseconds), integer formatting, and reject ambiguous strings.
- Bound past/future values, avoiding overflows or loose parsing.
- Record time deltas to detect misconfigurations or anomalous clients.

If a timestamp is too old or too far in the future, reject before executing business logic. Never automatically widen the window merely to make stale requests succeed.

## 6. Nonce: a single-use value

A **nonce** is newly generated for each signed request. A good nonce should:

- Be generated by a CSPRNG (cryptographically secure pseudorandom number generator).
- Have high entropy; 128 random bits is a commonly used baseline in example implementations.
- Never be reused within the key/client scope used by the server for duplicate detection.
- Have an explicit encoding, such as unpadded Base64URL or hex.
- Be included in the canonical request so HMAC protects it.
- Be recorded atomically by the server after signature verification.

Client example:

~~~java
byte[] nonceBytes = new byte[16]; // 128 bits
secureRandom.nextBytes(nonceBytes);

String nonce = Base64.getUrlEncoder()
    .withoutPadding()
    .encodeToString(nonceBytes);
~~~

Nonces do not need to remain secret after the request is sent; their goal is uniqueness and binding a signature to a single transmission. Never use timestamps as nonces because multiple requests can be created within the same second. Never use simple request counters if multiple processes/clients can generate requests concurrently or counter state can roll back.

### Nonce scope

Nonces must be checked within the appropriate key/client scope. If a key ID uniquely identifies a client credential, the replay cache key can be:

~~~text
replay:v1:<key-id>:<nonce>
~~~

If key ID is unique only within a tenant or issuer, include that scope to prevent collisions. Avoid global nonces without namespacing if independent clients could accidentally collide. Random collisions are exceedingly rare with sufficient entropy, yet explicit namespacing remains essential.

## 7. Canonical request: signature must cover the right request

Replay prevention is meaningful only when HMAC authenticates **the exact request that will be processed**. If the client signs one string while the server processes a different request due to inconsistent canonicalization, an attacker can exploit parser differentials or transplant signatures into another context.

A canonical request may include:

~~~text
HMAC-REQUEST-V1
POST
api.internal.example
/v1/transfers
currency=VND
content-type:application/json
x-key-id:workload-42-key-3
x-timestamp:1795320000
x-nonce:7G4fJp9zW1rQm2xK8vN6aA
x-content-sha256:<body-digest>

<optional-idempotency-key>
~~~

This is an illustrative format. A production protocol must specify every line, delimiter, encoding, trailing newline, query handling, and duplicate header rules. Client and server must produce **the exact same byte sequence**, not merely two strings that look alike.

### Components to consider signing

| Component | Why it must be signed |
| --- | --- |
| Protocol/version | Prevents interpreting the request under a different format or policy. |
| HTTP method | Prevents a GET signature from being used as a POST. |
| Authority/host | Prevents redirecting requests to another service/host. |
| Path and query | Binds endpoint, resource, and parameters. |
| Timestamp | Protects request creation time. |
| Nonce | Protects unique identifier of the submission. |
| Body digest | Binds body byte-for-byte to the signature. |
| Content-Type or related security headers | Prevents interpreting the same body as a different data type. |
| Key ID/client ID or audience | Binds credential and receiving service. |
| Tenant/action context if present | Prevents changing tenant or intent while keeping signature valid. |
| Idempotency key if used | Binds retry handling key to the signed request. |

It is not always necessary to sign every header. Sign only well-defined headers that influence how the server processes the request. If headers can repeat, define strict rejection or normalization rules so proxies and applications never disagree.

### Canonicalization must avoid ambiguity

- Normalize method per an explicit rule, usually uppercase.
- Authority must normalize hostname, port, and IDN under a consistent policy.
- Path must handle percent-encoding consistently; never sign one form while the router decodes into another.
- Query parameters need rules for ordering, duplicate keys, `+` signs, percent-encoding, and empty values. Never sort implicitly unless mandated by protocol.
- Header names are case-insensitive per HTTP, but value whitespace, duplicate headers, and folding require rules.
- Body digest must be computed over the exact byte sequence the server verifies; never parse JSON and re-serialize in a way that alters whitespace, key order, or number formatting.
- Reverse proxies must not silently change method, path, host, or body after signature verification, unless the signing boundary is explicitly defined.

If a client signs the request target before a proxy while the server verifies after the proxy rewrites the URL, both sides can compute different canonical requests. Choose a trusted verification point (such as the API gateway) and specify the request representation at that boundary.

## 8. HMAC signature: sign timestamp and nonce, not just the body

Example MAC calculation:

~~~java
byte[] mac(byte[] secret, byte[] canonicalRequest) throws Exception {
    Mac hmac = Mac.getInstance("HmacSHA256");
    SecretKeySpec key = new SecretKeySpec(secret, "HmacSHA256");
    hmac.init(key);
    return hmac.doFinal(canonicalRequest);
}
~~~

The client encodes the MAC via Base64URL or the specified encoding and sends it in a header. The server must use the exact same algorithm, key, canonicalization, and encoding. Never allow the client to pick arbitrary algorithms; the server should pin an algorithm set per protocol version, such as HMAC-SHA-256, and reject downgrades or disallowed algorithms.

### Constant-time signature verification

MAC comparison should use a constant-time comparison function from an appropriate platform/library, avoiding byte-array loops that stop at the first differing byte. This mitigates timing channels that could leak signature bytes. Input length checks and encoding validation are still required before comparing.

### Key ID is not a secret

The key ID header lets the server locate the matching secret, while the key ID itself can be public. The server must map key ID to client principal, key status, audience, scope, and policy. Never trust client-declared tenant or account values merely because a key ID is valid.

## 9. Server-side verification sequence

A verifier must execute checks in an explicit order to prevent replay while avoiding denial-of-service surfaces.

1. **Strictly parse request:** enforce header/body size limits, reject duplicate headers or ambiguous formatting, and parse timestamp/nonce strictly.
2. **Look up key:** use key ID to locate credential; verify key is active, matches client, matches audience/service, and matches configured algorithm.
3. **Preliminary timestamp check:** reject timestamps too old or too far in the future before costly processing.
4. **Compute body digest and canonical request:** use exact byte sequences and components per protocol.
5. **Verify HMAC:** compute expected MAC and compare in constant time. If invalid, reject and do not write nonce to replay cache.
6. **Atomically register nonce:** only after MAC validation, attempt to create the replay record if absent. If the nonce exists, reject replay.
7. **Check principal status and policy:** confirm client/service is active, tenant context is valid, and scope permits.
8. **Authorization:** enforce permissions on the specific action and resource.
9. **Execute business logic:** apply idempotency for operations with side effects and write appropriate audit logs.

~~~mermaid
flowchart TD
    A["Receive HTTP request"] --> B["Parse headers and enforce input limits"]
    B --> C["Look up key ID, check status/audience"]
    C --> D["Check timestamp window"]
    D --> E["Build canonical request + body digest"]
    E --> F{"HMAC valid?"}
    F -- "No" --> X["Reject; do not record nonce"]
    F -- "Yes" --> G["Atomic reserve nonce"]
    G --> H{"Nonce already exists?"}
    H -- "Yes" --> Y["Reject replay"]
    H -- "No" --> I["Check principal, tenant, scope"]
    I --> J["Authorization by resource/action"]
    J --> K["Idempotency and business execution"]
    K --> L["Write audit / return response"]
~~~

Why not store the nonce before verifying HMAC? If an attacker floods forged requests with arbitrary nonces, they can fill up the replay cache or pre-claim nonces belonging to valid requests. Verifying signatures first ensures only MAC-valid requests can consume replay store capacity. Rate limits on invalid requests remain necessary to protect CPU and key lookups.

## 10. Atomic replay cache: stopping two concurrent requests from both succeeding

Checking a nonce via separate read and write operations is insufficient:

~~~text
Request A: GET nonce -> does not exist
Request B: GET nonce -> does not exist
Request A: INSERT nonce
Request B: INSERT nonce
Request A: execute fund transfer
Request B: execute fund transfer again
~~~

An **atomic check-and-set** operation is required. Two common choices:

### 10.1. Redis SET NX with TTL

~~~text
SET replay:v1:workload-42-key-3:7G4fJp9zW1rQm2xK8vN6aA 1 NX EX 600
~~~

- NX creates the key only if it does not already exist.
- EX sets TTL to automatically purge state after the replay protection window.
- Only the request receiving a successful result from the reserve operation may proceed.
- Redis keys must be namespaced by environment, protocol version, and key/client scope.

This is an illustrative command; inspect how the Redis client handles timeouts and indeterminate outcomes. If the server times out after Redis recorded the nonce, the request may be treated as used even though the client never learned the outcome. That behavior is safer than silently bypassing the nonce check, though retry/idempotency handling is needed for reliability.

### 10.2. Unique constraint in a database

~~~sql
CREATE TABLE used_request_nonces (
    key_id       TEXT NOT NULL,
    nonce        TEXT NOT NULL,
    expires_at   TIMESTAMPTZ NOT NULL,
    accepted_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (key_id, nonce)
);
~~~

The server INSERTs the nonce; a primary key violation indicates the nonce was already used. Expired records can be cleaned up via scheduled jobs. Insertion must occur within a transaction aligned with the system's consistency boundaries.

### How should TTL be calculated?

Suppose the server accepts timestamps within ±W seconds. A request carrying a timestamp toward the future edge of the window can remain acceptable longer than W after its initial arrival. Hence, nonce TTL must be long enough that the request cannot reappear at any point while its timestamp remains valid.

A conceptual rule is to retain the nonce at least until:

~~~text
nonceExpiresAt = requestTimestamp + allowedClockSkew + safetyMargin
~~~

If the server uses asymmetric rules for past/future timestamps, derive TTL from that exact acceptance window. Never set an arbitrary TTL shorter than the timestamp window. If a nonce record expires while the old request is still allowed by timestamp policy, an attacker can replay it.

## 11. Multiple instances and regions: replay cache must be consistent

A system with multiple API instances must ensure every verifier sees the same nonce state within key scope. If the initial request hits instance A and the replay hits instance B, two independent local caches could both accept it.

Options:

- **Shared replay store:** shared Redis/database with atomic inserts. Requires HA, replication, failover, and consistency design.
- **Partition by key/client:** all requests for a given key route to a single partition/region holding authoritative state. Ensure routing cannot shift arbitrarily and failover does not drop nonce state.
- **Strongly consistent datastore:** enforce unique constraints/transactions wherever global uniqueness is required.
- **Region-local cache:** suitable only if protocol/routing guarantees requests for the same key cannot be replayed across regions within the window; otherwise insufficient for system-wide replay prevention.

Eventual consistency can let two regions observe a nonce as unused simultaneously for a brief interval. For sensitive operations, never rely on an eventually consistent store as if it provided atomic global uniqueness.

### What if the replay store is unavailable?

For requests with side effects or elevated privilege, **fail closed** is generally safer: if nonces cannot be checked, do not execute the request. Soft-failing can turn a replay store outage into an open replay window. If an organization defines a fallback plan, scope, duration, authorization, and auditing must be explicitly approved—never silently skip checks system-wide.

Monitor the replay store: latency, errors/timeouts, memory, evictions, replication lag, failovers, and failed reserve operations. If Redis evicts nonces before TTL expiry, the system loses replay detection; configure memory, persistence, and eviction policies to match the cache's security role.

## 12. How does idempotency differ from replay prevention?

The two mechanisms are related but solve distinct problems:

- **Replay prevention:** the exact same signed request (same nonce) is never accepted a second time.
- **Idempotency:** multiple valid attempts of the same logical operation do not produce duplicate side effects.

For example, a client sends a payment creation command. The server executes the payment, but the response is lost on the return path. The client does not know the outcome and wants to retry.

If the client resends the exact same nonce, the replay guard will reject it. If the client generates a fresh nonce while keeping the same idempotency key, the server accepts the newly signed request, recognizes the logical operation was already processed, and returns the prior result rather than creating a second payment.

~~~text
Request attempt 1:
  nonce = N1
  idempotency-key = payment-2026-00042
  HMAC = signature-1
  -> payment committed, response lost

Request attempt 2:
  nonce = N2 (fresh)
  idempotency-key = payment-2026-00042 (preserved)
  HMAC = signature-2
  -> verifies new request, returns stored result, does not create new payment
~~~

Idempotency keys should be signed with the request and bound to client/tenant/action/body fingerprint. If the same idempotency key appears with a different body or resource, the server must reject a conflict rather than returning results from a different operation.

Never substitute an idempotency key for a nonce. Idempotency may have long retention for business logic; nonces are replay state for the protocol's acceptance window.

## 13. Timestamp, nonce, and request ID: do not use interchangeably

| Value | Who creates it? | Properties | Purpose |
| --- | --- | --- | --- |
| Timestamp | Request-signing client | Time value; may repeat across requests | Limit request age. |
| Nonce | Request-signing client | Random, fresh per transmission | Prevent re-accepting the same request. |
| Request ID | Client or server per protocol | Identifier for tracing | Correlate logs/traces; prevents replay only if bound and stored like a nonce. |
| Idempotency key | Client or app per logical operation | Preserved across retries of same operation | Prevent duplicate business side effects. |
| Key ID | Credential provider | Credential identifier, non-secret | Look up HMAC key and policy. |
| Signature/MAC | Client with secret | Recomputable authentication value | Verify integrity and key possession. |

An incrementing request ID is not necessarily a safe nonce; multiple clients can collide, counters can roll back, and values can be guessed. Nor does an idempotency key prevent replay unless the server verifies prior execution state.

## 14. Replay across different boundaries

### 14.1. Cross-endpoint replay

If the canonical request does not sign method and path, an attacker can attempt to reuse a signature created for a low-sensitivity endpoint at another endpoint. Always bind method, authority, path, query, and audience/service.

### 14.2. Cross-tenant replay

In a multi-tenant API, a request signed for tenant Alpha must not be usable for Beta. Tenant context must be resolved server-side or included in the canonical request if the client is allowed to specify tenant. Even when tenant ID is signed, the server must verify the key is authorized for that tenant.

### 14.3. Cross-environment replay

Never share the same secret across development, staging, and production. Authority/audience and key namespaces must be separated so staging requests cannot be accepted in production.

### 14.4. Replay across key rotation

Replay caches should namespace by key ID/credential version. When old and new keys are both active during overlap, requests signed with the old key still require nonce protection within the old key's scope. Once the old key is revoked, reject requests using it even if timestamp/nonce are valid.

### 14.5. Application-layer replay behind TLS

If TLS terminates at a load balancer, the backend API may receive requests forwarded by a proxy. The HMAC verifier must run at a trusted boundary, and internal hops must preserve or forward verified identity through mechanisms clients cannot spoof. Never let a downstream service skip verification assuming a gateway did it unless a proper trust contract and internal channel exist.

## 15. Key provisioning, rotation, and compromise

Replay prevention depends on HMAC secrecy:

- Generate random secrets via CSPRNG with high entropy; never use user passwords or predictable strings.
- Each client/workload should have its own key; avoid sharing one secret across multiple services or tenants.
- Store secrets in a secret manager/HSM or protected vault; apply least privilege, audit access, and avoid logging or public configs.
- Use key IDs to select credentials; never transmit secrets inside requests.
- Track states such as active, retiring, revoked, and expiration; rotate with controlled overlap windows.
- When a secret is suspected compromised, revoke the old key, issue a new key, audit requests signed during the exposure window, and revoke sessions/tokens if needed.

If an attacker possesses the secret, they can mint new timestamps, new nonces, and valid HMACs. Replay caches only block nonce reuse; **they do not stop someone holding the secret from forging new requests**. That is why key protection, rotation, least privilege, and monitoring remain indispensable.

### Illustrative rotation

~~~text
T0: key-7 active
T1: provision key-8 to client
T2: client begins signing with key-8
T3: server accepts key-7 and key-8 during brief overlap
T4: confirm client fully migrated to key-8
T5: revoke key-7, delete/disable old secret per policy
~~~

Do not extend overlap indefinitely. If the old key is compromised, do not wait for normal overlap to expire; revoke urgently and remediate impact.

## 16. Common implementation mistakes

| Mistake | Consequence | Control |
| --- | --- | --- |
| Verify HMAC only, no timestamp/nonce | Valid requests can be replayed | Combine timestamp, nonce, and replay store. |
| Timestamp only | Replayable inside acceptance window | Use nonces and atomic reservation. |
| Nonce only without expiry | Replay cache bloats; old requests testable forever if records purged prematurely | Attach timestamp and derive TTL from acceptance window. |
| Not signing nonce/timestamp | Attacker swaps anti-replay metadata | Include both in canonical request. |
| Not signing method/path/authority | Signature transplanted to another endpoint/host | Bind full required request target. |
| Client/server canonicalization mismatch | Bypass, signature mismatch, or request smuggling | Byte-level canonicalization spec and proxy/parser testing. |
| Storing nonce before verifying MAC | Forged requests can fill cache/claim nonces | Verify HMAC first, then atomically reserve. |
| Non-atomic SELECT then INSERT | Two concurrent requests both accepted | SET NX/unique constraint/transaction. |
| Per-instance local replay cache | Replays routed to another server succeed | Shared consistent store or guaranteed routing. |
| TTL shorter than acceptance window | Nonces purged while timestamp remains valid | Derive TTL from timestamp policy and clock skew. |
| Soft-fail on replay store error | Outage becomes a bypass | Fail closed for sensitive actions; approved fallback only. |
| System-wide shared key | One compromised client compromises all integrations | Dedicated keys, narrow scope, rotation. |
| No constant-time comparison | Potential timing side channel | Use constant-time comparison primitives. |
| Confusing nonce with idempotency key | Valid retries blocked or side effects duplicated | Fresh nonce per attempt and idempotency key per logical operation. |
| Trusting tenant/account in body | Valid key abused beyond scope | Map key to principal, enforce membership/authorization. |

## 17. Request and verifier design example

Signed request example:

~~~http
POST /v1/orders?region=ap-southeast HTTP/1.1
Host: api.internal.example
X-Key-Id: workload-orders-12
X-Signature-Version: 1
X-Timestamp: 1795320000
X-Nonce: Yx9c4pQm0A8v3Tn7Lk2sRg
X-Content-SHA256: <digest>
Idempotency-Key: order-2026-00091
Authorization: HMAC-SHA256 <mac>
Content-Type: application/json

{"productId":"P-100","quantity":2}
~~~

Illustrative canonical request:

~~~text
HMAC-REQUEST-V1
POST
api.internal.example
/v1/orders
region=ap-southeast
content-type:application/json
idempotency-key:order-2026-00091
x-key-id:workload-orders-12
x-timestamp:1795320000
x-nonce:Yx9c4pQm0A8v3Tn7Lk2sRg
x-content-sha256:<digest>
~~~

Verifier pseudocode:

~~~java
Response handleSignedRequest(HttpRequest request) {
    ParsedSignature parsed = parser.parseStrictly(request);

    ClientKey key = keyStore.requireActive(parsed.keyId());
    policy.requireAudience(key, request.authority());

    Instant timestamp = parseTimestampStrictly(parsed.timestamp());
    clockPolicy.requireWithinWindow(timestamp, clock.instant());

    byte[] bodyBytes = request.rawBodyBytes();
    String bodyDigest = sha256Base64Url(bodyBytes);

    CanonicalRequest canonical = canonicalizer.build(
        request.method(),
        request.authority(),
        request.rawPathAndQuery(),
        parsed.timestamp(),
        parsed.nonce(),
        bodyDigest,
        parsed.idempotencyKey(),
        parsed.keyId());

    byte[] expectedMac = hmacSha256(key.secret(), canonical.bytes());
    byte[] suppliedMac = decodeBase64UrlStrictly(parsed.signature());

    if (!constantTimeEquals(expectedMac, suppliedMac)) {
        throw genericAuthenticationFailure();
    }

    // Atomic operation: only one request with this key+nonce wins.
    boolean firstUse = replayStore.reserveOnce(
        parsed.keyId(),
        parsed.nonce(),
        expiryFor(timestamp, clockPolicy));

    if (!firstUse) {
        throw replayDetected();
    }

    Principal principal = principalResolver.fromKey(key);
    authorization.requireAllowed(principal, request);

    return idempotency.executeOnce(
        principal,
        parsed.idempotencyKey(),
        bodyDigest,
        () -> applicationService.execute(request, principal));
}
~~~

This is **illustrative pseudocode**, not a production HMAC/HTTP library. In real implementations, validate parsers, body byte representations, canonicalization, key lifecycles, replay store consistency, transaction boundaries, authorization, and error handling. Never log secrets, raw MACs if considered sensitive by policy, or full payloads containing personal data.

### Ordering and business errors

If a nonce was reserved but the business database failed, retrying with the old nonce will be rejected. The client must generate a fresh nonce while keeping the idempotency key of the same logical operation. The server uses the idempotency record to return the prior result or continue safely. Do not resolve errors by arbitrarily deleting nonces after side effects enter an uncertain state.

## 18. Testing replay prevention

| Test case | Expected outcome |
| --- | --- |
| Request with valid HMAC, fresh timestamp, fresh nonce | Accepted if key/policy/authorization pass. |
| Resend exact request after initial success | Rejected because nonce is already used. |
| Same nonce with altered body | Invalid HMAC; nonce is not consumed. |
| Altered timestamp keeping old MAC | Invalid HMAC. |
| Timestamp too old | Rejected before business execution. |
| Timestamp too far in the future | Rejected. |
| Missing or malformed nonce encoding | Rejected per parser policy. |
| Random nonce collision within same key scope | Only one request reserves; the other is rejected. |
| Two identical requests hitting two instances concurrently | Only one request accepted. |
| Replay against another endpoint | Rejected due to method/path/authority mismatch in canonical request. |
| Replay against another tenant | Rejected due to invalid tenant/action scope and authorization. |
| Replay across staging/production | Rejected due to differing key/audience/authority. |
| Wrong HMAC with fresh nonce | Nonce not written to replay cache. |
| Replay store timeout | Sensitive actions never automatically fail open. |
| Replay cache record expires before acceptance window | Test must catch misconfiguration; replay must not succeed. |
| Client retries with fresh nonce and same idempotency key | Returns stored result or executes once; no second side effect. |
| Same idempotency key with different body | Rejected as conflict. |
| Revoked key with matching old HMAC | Rejected due to key status. |
| Key rotation overlap | Only keys in permitted status accepted; nonce scope separated by key ID. |
| Secret changed on client before server updated | Signature rejected; no algorithm downgrade. |
| Proxy alters path/body after signing point | Signature mismatch or explicit protocol handling, never silently accepted. |
| Duplicate security header | Rejected or handled per unified canonicalization rule. |
| Client clock drift increases | Out-of-window requests rejected and logged for investigation. |

### Concurrency testing

Send multiple concurrent requests carrying the same key ID, nonce, and MAC to different verifiers. At most **one reservation should succeed**. Do not assert only HTTP status codes; verify the database contains only a single side effect (one payment/order/job) and audits show the rest were detected as replays.

## 19. Operations and observability

Useful metrics:

- Requests rejected for stale/future timestamps.
- Duplicate nonces and replay rates per key/client/service.
- Rates of HMAC mismatch, unknown key, revoked key, and canonicalization error.
- Replay store latency, timeouts, failovers, evictions, and replication lag.
- Distribution of clock skew between client and server.
- Idempotency hit, conflict, and retry rates.
- Time from key compromise to revocation and from revocation to enforcement across all verifiers.
- Rate of fail-closed rejections caused by replay store outages.

Logs must be informative for investigation without becoming a store of replayable requests. Record key ID, request ID, nonce fingerprint/hash, timestamp, route, reason code, and correlation ID per policy. Never log shared secrets, Authorization headers, raw tokens, or unnecessary sensitive payloads. If storing nonces for audits, protect them and limit retention.

## 20. Case study exercise

An internal payment service receives HMAC-signed requests. The system currently checks only HMAC and timestamp within a ±5-minute window. Two API instances run in two regions, each using a local replay cache. Clients can retry on timeouts and currently retry by resending the exact original request. One day, a payment creation request is replayed in the second region.

**Analysis prompts:**

1. Why did timestamps fail to stop replay within the 5-minute window?
2. Why did per-region local caches fail to protect requests across the two regions?
3. Which components must the canonical request sign?
4. How do you ensure a nonce is accepted only once across the entire scope?
5. How should a client retry if the server processed the request but the response was lost?
6. What policy should apply to payment commands when the replay cache is unavailable?
7. If the shared secret leaks, what can timestamps and nonces still protect?

**Analysis guide:** Add a fresh random nonce per attempt and sign the nonce along with timestamp, method, authority, path/query, body digest, key ID/audience, and idempotency key. Use a replay store with consistent atomic uniqueness across both regions, or route all requests for a key to a guaranteed partition. Retries use a fresh nonce while preserving the idempotency key; the server returns the stored result instead of paying twice. For payments, fail closed if replay checking is unavailable. If the secret leaks, attackers can forge new requests with fresh nonces/timestamps; revoke the key, issue a new one, investigate, and revoke related sessions/tokens.

## 21. Review checklist

- [ ] HMAC is properly understood as shared-secret message authentication/integrity, not encryption or non-repudiation.
- [ ] Key ID maps server-side to principal, audience, scope, and key status.
- [ ] Timestamps have explicit units, parser, and acceptance window.
- [ ] Nonces are generated via CSPRNG, high entropy, and never reused within key scope.
- [ ] HMAC covers timestamp, nonce, method, authority, path/query, body digest, and critical headers/context.
- [ ] Canonicalization is byte-specified, consistently handling duplicate headers, encodings, proxies, and body representations.
- [ ] HMACs are compared in constant time; algorithm/version are controlled by server policy.
- [ ] Nonce is atomically reserved only after MAC validates.
- [ ] Replay cache TTL equals at least the effective acceptance window without premature eviction.
- [ ] Replay store is consistent across all instances/regions that could receive the same request.
- [ ] Replay store outages have a hard-fail policy aligned with risk level.
- [ ] Retries use fresh nonces and preserve idempotency keys for the same logical operation.
- [ ] Idempotency keys are signed, scoped to client/tenant/action, and checked for body conflicts.
- [ ] Per-client keys, protected secrets, and rotation/revocation processes are established.
- [ ] Authentication, tenant resolution, and authorization remain independently enforced.
- [ ] Tested for concurrent, cross-endpoint, cross-tenant, cross-region replay, and duplicate side effects.

## 22. Takeaway

**HMAC verifies that a request was created by a party holding the secret and that signed content was unaltered; it does not stop a valid request from being resent.** A replay-resistant design requires timestamps to bound request age, fresh nonces per transmission, canonical requests binding exact targets and content, and an atomic, consistent replay store. Valid retries require fresh nonces and can use idempotency keys to avoid duplicate side effects.

When reviewing a protocol, ask: **Which exact bytes and context does the request sign? How long can a timestamp be accepted? Where are nonces stored and are they atomic across all instances? What happens when the cache fails? How do clients retry after timeouts? If a secret leaks or a key is revoked, do all verifiers stop trusting it promptly?**
