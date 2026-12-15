# Client-Scoped Nonce in HMAC HTTP Request Authentication

> **Chapter:** Nonce  
> **Topic:** Client-scoped nonce  
> **Module scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — building HTTP request authentication with a shared secret and a canonical request signing method, URI, headers, and/or raw body per contract. This lesson focuses on **separate nonce namespaces per authenticated client**, anti-replay via timestamps and atomic nonce stores, behavior across key rotation, gateways/proxies, and distinctions among authentication, authorization, and idempotency.

## 1. What Does Client-Scoped Nonce Mean?

A **nonce** (*number used once*) is a value generated to be **used only once within a defined policy scope**. When signing HTTP requests with HMAC, the nonce enters the canonical request alongside the timestamp. The receiver checks the signature and **records that the nonce was used** to reject replays of requests carrying valid signatures.

Suppose two independent partners integrate with the same payment API:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-a
X-Key-Id: key-a-2026
X-Timestamp: 1795824000
X-Nonce: UHpXKkv1ZdK2MHbNSEUdvw
X-Signature: <base64url-tag-hmac-sha256>

{"orderId":"o-123","amount":150000}
~~~

A request from another client might coincidentally send the **same nonce**:

~~~http
POST /v1/orders?mode=preview HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-b
X-Key-Id: key-b-2026
X-Timestamp: 1795824000
X-Nonce: UHpXKkv1ZdK2MHbNSEUdvw
X-Signature: <tag-signed-with-merchant-b-secret>

{"orderId":"o-456","amount":150000}
~~~

**Under this lesson's illustrative contract, nonces are unique per client within a service audience**, rather than globally unique across all clients:

~~~text
(audience=orders-api-production, client=merchant-a, nonce=N) -> used
(audience=orders-api-production, client=merchant-b, nonce=N) -> available
~~~

This solves an important multi-tenant problem: **merchant A must not be able to block merchant B from sending requests simply by picking the same nonce**. At the same time, merchant A itself is barred from reusing a nonce to send a second request within the anti-replay window.

**Policy definition for this lesson:**

> Every valid nonce is **unique within namespace `(audience, authenticatedClientId)`** for as long as the nonce store guards the timestamp window. A new request for the same client/audience sharing that nonce is rejected, **even if key ID, path, method, or body differ**.

This is an **illustrative design choice**, not a mandate that every HMAC API uses this exact tuple. What matters is that clients, verifiers, nonce stores, and rotation policies all agree on the same scope definition.

### 1.1. Nonce vs. timestamp, signature, and idempotency key

| Field | Purpose | When Can It Repeat? |
|---|---|---|
| **Timestamp** | Bounds age of signed request | Multiple valid requests within the same second |
| **Nonce** | Marks single use within client/audience scope | Never inside the same client's replay window |
| **HMAC signature** | Proves integrity and possession of shared secret over canonical bytes | Same bytes and secret produce the identical tag |
| **Idempotency key** | Stops a business action from running multiple times | Intentionally repeated on retries to return the same result |
| **Request ID** | Tracing/observability | May be unique in logs, yet insufficient alone for anti-replay |

An exact re-transmission can still have a **valid HMAC**, because the signature stays mathematically valid. While the timestamp remains inside the window, only the nonce store detects prior use. **Never substitute a plain request ID or HMAC string for a nonce store**, unless a protocol is explicitly designed and proven equivalent.

### 1.2. Learning objectives

After this lesson, learners will be able to:

1. Explain why replay protection needs namespacing by **authenticated client**, rather than global nonces or IP-scoped nonces.
2. Evaluate scoping options: `nonce`, `(clientId, nonce)`, `(audience, clientId, nonce)`, `(clientId, keyId, nonce)`, and `(clientId, endpoint, nonce)`.
3. Specify canonical nonces: 16 CSPRNG bytes, unpadded Base64URL, strict 22-character validation, signed with the request.
4. Determine the right order: **key lookup → timestamp check → HMAC verify → atomic nonce reserve → authorization/business**.
5. Size nonce TTL for the timestamp window, distinguishing Redis `EX` (seconds) from `PX` (milliseconds).
6. Simulate atomic reservation, cross-key replay during rotation, and concurrent requests in Java 17.
7. Test proxies/gateways, multi-node clusters, datastore failures, DoS resilience, and retries/idempotency.
8. Distinguish client identity, credential/key identity, authenticated principal, and resource permissions.

## 2. Separating Client Identity from Credentials and HTTP Sources

### 2.1. One client can own multiple keys

Suppose partner `merchant-a` has two shared secrets during rotation:

~~~text
Authenticated client identity: merchant-a
Audience: orders-api-production

Key record #1:
  keyId = old-2026
  owner = merchant-a
  state = VERIFY_ONLY

Key record #2:
  keyId = new-2026
  owner = merchant-a
  state = ACTIVE
~~~

Both key IDs are **credentials belonging to the same client**, not two separate clients. A nonce used with the old key should count as used when the client switches to the new key inside the replay window if policy requires **one nonce per use per client**.

Thus, in this example, the nonce storage namespace is:

~~~text
NonceKey(
    audience = "orders-api-production",
    authenticatedClientId = "merchant-a",
    canonicalNonce = "UHpXKkv1ZdK2MHbNSEUdvw"
)
~~~

**It excludes `keyId`.** The key ID still enters the **canonical request and is HMAC-signed**; it simply stays out of the *deduplication* key.

### 2.2. Never treat unverified `X-Client-Id` as a safe identity

Initially, the `X-Client-Id` header is merely an **unverified client claim**:

~~~http
X-Client-Id: merchant-a
X-Key-Id: new-2026
X-Nonce: ...
~~~

An attacker can forge `X-Client-Id: merchant-b`. If the server uses that claim to construct namespaces, reserve nonces, or create principals **before verifying key ownership/HMAC**, risks emerge:

- **Nonce poisoning:** attacker occupies another client's nonces via bad-MAC requests.
- **Cross-tenant confusion:** tenant A's key ID gets interpreted inside tenant B.
- **Key enumeration:** timing or error messages reveal which key IDs exist.
- **Cross-client DoS:** invalidly signed requests fill or exhaust someone else's nonce namespace.

Right flow:

1. Parse **unique, syntactically valid headers** from the HTTP parser.
2. Look up the trusted key record by client ID / key ID and **audience**.
3. Confirm key record ownership and that its state permits verification.
4. Compute and verify HMAC over the exact signed metadata.
5. Only after MAC matches, take `authenticatedClientId` from the trusted key record/principal.
6. Build the nonce scope `(audience, authenticatedClientId, nonce)` and reserve atomically.

Checking timestamp *format* and size limits can happen early before HMAC; **never write nonces while the MAC is unverified**.

### 2.3. Why not scope by IP, session, or connection?

| Identifier Source | Problem When Used as Nonce Namespace |
|---|---|
| Remote IP | Multiple clients share NAT/proxies; a single client can change IPs |
| `X-Forwarded-For` | Spoofable unless managed by a trusted proxy; not an HMAC identity |
| TLS connection | Clients open new connections, use HTTP/2 multiplexing, and retry; replays span connections |
| HTTP session ID | Not necessarily bound to HMAC client; may rotate or be absent |
| Client hostname | Can collide or be spoofed |
| Key ID alone | Key IDs can collide across tenants or change during rotation |
| Raw unverified Client ID | Chosen by attacker prior to authentication |
| **Authenticated client ID + audience** | **Appropriate** once principal is verified by key/HMAC and namespace stays unified |

An organization holding multiple API credentials that intentionally wants nonces isolated **per credential** may scope by credential. However, you must evaluate **cross-rotation replay** and align with API policy rather than throwing `keyId` into every nonce key by habit.

## 3. Choosing a Client-Scoped Nonce Namespace

### 3.1. Comparing options

| Nonce Store Key | Behavior | Evaluation |
|---|---|---|
| `nonce` | Colliding nonce between two clients flagged as replay | Overly broad; causes cross-tenant blocking |
| `(clientId, nonce)` | Separates clients, yet fails to separate audiences/services | Can conflict if multiple APIs share one store |
| **`(audience, authenticatedClientId, nonce)`** | Same nonce usable by two distinct clients; one client cannot reuse | **Chosen in this lesson** |
| `(audience, clientId, keyId, nonce)` | Same client can reuse nonces under a new key ID | Violates uniqueness across key rotation |
| `(clientId, endpoint, nonce)` | Nonce reusable on a different endpoint | Use only if per-endpoint uniqueness is intentional |
| `(clientId, timestamp, nonce)` | Same nonce reusable with a new timestamp | Undermines "no repeat nonces in window" policy |
| `(sourceIp, nonce)` | Depends on network topology, not principal | Avoid |

**Audience** here is a service identifier with its own security policy, e.g., `orders-api-production`. Never take an arbitrary audience blindly from a client-sent `Host` or `X-Audience` header. Bind it to service configuration and/or trusted key records and enforce it in canonical requests/key policies.

### 3.2. Same nonce, two clients: valid under replay policy

~~~text
Request R1:
  principal = merchant-a
  nonce     = N
  valid MAC = yes
  reserve   = SUCCESS

Request R2:
  principal = merchant-b
  nonce     = N
  valid MAC = yes, using merchant-b's secret
  reserve   = SUCCESS
~~~

This outcome is intentional: R2 **does not replay R1 under the same principal**. Identical nonce strings alone do not constitute a replay. Each request still requires a valid HMAC and its own principal's authorization.

### 3.3. Same client, two key IDs: nonce must be rejected the second time

~~~text
Request R1:
  principal = merchant-a
  keyId = old-2026
  nonce = N
  MAC = valid
  reserve(audience, merchant-a, N) -> SUCCESS

Request R2:
  principal = merchant-a
  keyId = new-2026
  nonce = N
  MAC = valid with new secret
  reserve(audience, merchant-a, N) -> REPLAY
~~~

Even though R2 is validly signed with the new key, **it still reuses the client's nonce**. Never let key rotation silently shift the anti-replay namespace. Nor should you use the "HMAC tag" as a nonce key; two different keys produce different tags for the same nonce.

**Caveat:** if a system deliberately specifies nonce uniqueness **per key credential**, its scope may include key ID. State explicitly that this permits the same client to reuse nonces across two keys and evaluate the impact. This lesson's contract enforces uniqueness **across active/verifying key IDs**.

### 3.4. Same client, two endpoints: do not scope by endpoint

~~~text
POST /v1/orders?mode=preview  nonce=N -> SUCCESS
POST /v1/orders?mode=commit   nonce=N -> REPLAY
~~~

Requests with distinct methods/targets/bodies produce different MACs, yet this lesson's nonce policy spans **the entire client within an audience**. Omit path from the nonce key when blocking reuse across endpoints. Microservices with distinct audiences maintain independent nonces, provided each service enforces genuine key/audience binding.

## 4. How Should Nonces Be Generated?

### 4.1. Nonces need not be secret, yet must be unpredictable and collision-resistant

Nonces normally ride in HTTP headers and enter the HMAC; they **are not secrets**. Even so, predictable or collision-prone nonces cause operational failures, self-inflicted blocking, or contention (especially across multiple SDK instances).

Draw nonces from a **cryptographically secure pseudorandom number generator (CSPRNG)**. In Java 17:

~~~java
SecureRandom rng = new SecureRandom();
byte[] nonceBytes = new byte[16]; // 128 bits
rng.nextBytes(nonceBytes);

String nonce = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(nonceBytes);
// 16 bytes => 22 unpadded Base64URL characters.
~~~

**Never use** `java.util.Random`, current timestamp, `System.nanoTime()`, unsynchronized local counters, client names, or request sequence numbers as random nonces. `UUID.randomUUID()` produces a JDK-backed secure UUID v4, yet **differs in format and random bit count** from a 16-raw-byte / Base64URL contract; do not swap formats arbitrarily.

### 4.2. Random nonce collision probability

With `b` independent random bits and `q` generations within one namespace, the probability of at least one duplicate pair is approximated by the *birthday bound*:

\[
P_{\mathrm{collision}}\;\approx\;\frac{q(q-1)}{2^{b+1}}
\quad\text{when }q\ll 2^{b/2}.
\]

With 128-bit nonces and one client generating roughly one billion nonces (`q = 10^9`) in one scope, probability is around **1.47 × 10⁻²¹**. This reflects **probabilistic odds of a good random source**, not proof collisions never happen. If the server receives an already-used nonce, reject it; the client must generate a fresh nonce and re-sign on retry.

Because scope isolates clients, two clients accidentally emitting the same 128-bit nonce **do not conflict in the store**. Never shrink nonces down to 32 bits merely because you scoped by client; traffic growth will cause significant birthday collisions and block requests.

### 4.3. One unique canonical representation

Illustrative contract:

~~~text
Nonce raw bytes:   16 bytes (128 random bits)
Header:            X-Nonce
Encoding:          Base64URL without padding
Text length:       exactly 22 ASCII characters
Alphabet:          A-Z a-z 0-9 - _
Validation:        decode 16 bytes then re-encode and compare text
~~~

For 16 bytes, unpadded Base64URL has 22 chars: the last char holds **4 pad bits** carrying no data, which must be 0 in canonical encoding. Decoders can be lenient on pad bits; **decode then re-encode** to ensure a single accepted text representation per nonce.

Disallowed:

~~~text
X-Nonce: "abc..."          # Quotes violate format
X-Nonce: abc...=           # Padding outside contract
X-Nonce: abc...            # Too short
X-Nonce: one,two           # Comma-list / merged headers
X-Nonce: hello world       # Internal whitespace
X-Nonce: same-value        # Not 22 chars and possibly non-CSPRNG
~~~

The HTTP adapter must reject **duplicate `X-Nonce` headers** and control characters. The server can verify only **syntax and observed uniqueness**—it cannot prove a client-sent value actually came from `SecureRandom`. The contract requires client CSPRNG generation; the server rejects if previously seen in that client's namespace.

## 5. Timestamp Bounds Time; Nonce Blocks Replay Inside the Window

Assume Unix epoch **seconds** with skew window `W = 300` seconds:

\[
t_{\mathrm{server}}-300 \le t_{\mathrm{signed}}
  \le t_{\mathrm{server}}+300.
\]

The timestamp enters the canonical request so an attacker cannot extend validity by editing an unsigned field. Yet a verbatim copy of timestamp, nonce, and signature still carries a **valid HMAC** inside the window.

### 5.1. Why must nonce TTL be sufficiently long?

For a signed timestamp `t`:

- The **earliest** the server can accept the request is `t - 300`.
- The **latest** the server can still accept it is **`t + 300`**.
- From earliest to latest spans **600 seconds**.

Thus, if a nonce is reserved at `t - 300` and deleted after only **300 seconds**, an attacker can replay the request during the second half of the window. **HMAC and timestamp still pass, yet the store forgot the nonce.**

Illustrative policy:

~~~text
window: ±300 seconds inclusive
nonce TTL: 660 seconds from initial reservation
nonce scope: (audience, authenticatedClientId, canonicalNonce)
store operation: atomic insert-if-absent with expiration
failed duplicate: DO NOT extend TTL just because of a replay attempt
~~~

`660` covers the 600-second span plus an illustrative 60-second margin for operational drift. No single TTL fits every system; calculate from **max effective timestamp acceptance interval**, inter-verifier clock skew, datastore behavior, and retention needs.

### 5.2. Never confuse TTL units with timestamp units

Redis can use:

~~~redis
SET nonce:... 1 NX EX 660
~~~

`EX 660` means 660 **seconds**. If using `PX`:

~~~redis
SET nonce:... 1 NX PX 660000
~~~

`PX 660000` means 660,000 **milliseconds**, equal to 660 seconds. `PX 660` retains for only 0.66 seconds and lets replays slip right through.

If your cache SDK takes a `Duration`, verify how it converts to seconds or milliseconds. Rounding timeouts/TTLs down to 0 leaves the nonce unprotected for the remainder of the window.

### 5.3. Nonces are not idempotency keys

Suppose a client sends a payment request and hits a timeout:

~~~text
R1: timestamp=t1, nonce=N1, signature=S1
R2: timestamp=t2, nonce=N2, signature=S2
~~~

R2 carries a fresh nonce so it is **not a nonce replay**, yet it could trigger a **duplicate transaction** if the server processed R1 and only the response got lost. Handling usually requires adding:

~~~text
X-Idempotency-Key: payment-order-123
~~~

An idempotency key ensures **same result / no duplicate execution** for a logical operation, unlike single-use nonces per HTTP request. If an idempotency key affects business processing, **include it in the signing contract**. Retries need fresh nonces and fresh MACs while keeping the same idempotency key to retrieve the outcome safely.

## 6. Atomically Reserving Nonces by Client

### 6.1. Safe ordering

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant G as Gateway
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant B as Business
    C->>C: Generate random nonce, timestamp, canonical request, HMAC
    C->>G: Request with clientId/keyId/nonce/signature
    G->>V: Raw target, headers, body at trust boundary
    V->>V: Parse headers, check sizes, check timestamp
    V->>K: Lookup secret by clientId/keyId/audience
    K-->>V: Key record belonging to authenticated client
    V->>V: Validate key state and full HMAC tag
    V->>N: Atomic reserve (audience, authenticated client, nonce)
    N-->>V: SUCCESS or ALREADY_USED
    V->>B: Only on SUCCESS, pass principal and typed request
    B->>B: Authorization and idempotency
~~~

An ordering may shift timestamp validation/lookup to lower cost or limit oracles, yet **nonces must never be reserved before HMAC passes**. Otherwise, an attacker sending forged signatures with another client's nonce could "burn" that nonce and block the real request.

### 6.2. Why is `GET` then `SET` broken?

Broken across two verifier nodes:

~~~text
Verifier A: GET nonceKey -> absent
Verifier B: GET nonceKey -> absent
Verifier A: SET nonceKey
Verifier B: SET nonceKey
Both A and B: ACCEPT  <-- replay race
~~~

The right approach uses **one atomic insert-if-absent command**:

~~~text
reserve(nonceKey) -> created? true/false
  A: true
  B: false
~~~

In Redis:

~~~redis
SET nonce:... 1 NX EX 660
~~~

`NX` creates only when absent; `EX` sets TTL in the **same operation**. Never separate `SETNX` and `EXPIRE`, as a process crash in between can leave keys without TTLs or mismanaged state. Other datastores need equivalent transactional compare-and-insert primitives with expiration.

### 6.3. Designing the nonce store key

Safe logical structure:

~~~text
NonceKey {
  version: 1
  audience: "orders-api-production"
  authenticatedClientId: "merchant-a"
  nonce: "UHpXKkv1ZdK2MHbNSEUdvw"
}
~~~

In Java, use a typed `record` for components rather than ambiguous string concatenation. In Redis, build keys with unambiguous delimiters or **length-prefix encoding** and a fixed hash:

~~~text
storageKey = "nonce:v1:" + SHA-256(
    lengthPrefixed(audience)
    || lengthPrefixed(authenticatedClientId)
    || lengthPrefixed(canonicalNonce)
)
~~~

Here `||` denotes byte concatenation. Hashing serves strictly to **name the storage key**, not to replace HMAC. You can also use an internal keyed HMAC if you need to reduce exposure of principal names/nonces in logs or key scans. Even when client names are restricted (e.g., `[A-Za-z0-9_-]+`), enforce crisp namespace separation and never build keys from unverified attacker input.

**Omit `keyId` from the storage key in this example**: across key rotations, the same client's namespace must stay stable. **Omit timestamp from the key**: re-signing the same nonce with a newer timestamp must still count as reused inside the window.

### 6.4. Store failure modes

| Failure | Potential Consequence | Policy |
|---|---|---|
| Redis / DB timeout | Uncertain whether nonce was already used | **Fail closed** whenever replay protection is mandatory |
| Two verifiers use separate stores | Same nonce passes on each node | Shared atomic store or proven partition routing |
| Overly short TTL | Nonce forgotten while timestamp stays valid | Size TTL for full window + margin |
| Eviction under memory pressure | Nonce data disappears early | Store/config with proper no-eviction and capacity planning |
| Nonce key omits client | Two tenants accidentally block each other | Scope by `authenticatedClientId` |
| Nonce key includes `keyId` | Replay policy resets on rotation | Stable scope by client/audience |
| Store returns "exists" yet app accepts | Replays bypass policy | Enforce checking atomic insert result |
| HTTP gateway auto-retries | Rejected as replay unintentionally | Handle retries with new nonce, re-signing, idempotency |
| Key record is `REVOKED` | MAC may match yet credential is invalid | Reject before reserving |
| Attacker holding valid key spams fresh nonces | Exhausts store capacity/CPU | Quotas, per-client rate limiting, bounded TTLs |

When sending multiple requests concurrently, **each request from the same client must get its own nonce**. Never generate a nonce once at HTTP client singleton startup and reuse it across the request pool.

### 6.5. Distribution and geographic regions

If a client can hit the same API across availability zones/regions, the per-client nonce policy must hold **everywhere that client/audience can be authenticated**.

- A Redis on node A while node B uses a local cache is insufficient.
- Eventual replication lets two replicas accept before seeing each other's writes.
- Use globally strongly consistent reservation or route a client/nonce to one authoritative region with atomicity.
- If failover can drop active nonce history, assess replay risk and fail closed until anti-replay state recovers.
- Synchronize node clocks; timestamp windows do not replace nonce store consistency.

Never claim "cluster-wide anti-replay" simply because a single-JVM `ConcurrentHashMap` unit test turns green.

## 7. Canonical HMAC Request with Client ID, Nonce, and Key ID

A nonce cannot guarantee integrity unless **signed with the request**. The illustrative contract `hmac-client-nonce-v1` defines a **10-line** canonical request:

| Line | Signed Component | Example / Rule |
|---|---|---|
| 1 | Version | `hmac-client-nonce-v1` |
| 2 | Audience | `orders-api-production` |
| 3 | Method | `POST` matching actual method |
| 4 | Raw target | `/v1/orders?mode=commit` at verifier, per route grammar |
| 5 | Content-Type | Normalized `application/json` |
| 6 | Client ID | `merchant-a`, bound to key record |
| 7 | Key ID | `old-2026` or `new-2026`, signed |
| 8 | Timestamp | Canonical ASCII Unix epoch seconds |
| 9 | Nonce | Unpadded Base64URL of 16 bytes |
| 10 | Body digest | Lowercase hex SHA-256 of **raw request body bytes** |

Join the 10 lines with LF (`\n`), **no trailing LF**, UTF-8 encoded. The 32-byte HMAC-SHA256 tag is encoded as unpadded Base64URL in `X-Signature`. Signature is **excluded** from the canonical string to avoid circularity.

Example:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-a
X-Key-Id: old-2026
X-Timestamp: 1795824000
X-Nonce: UHpXKkv1ZdK2MHbNSEUdvw
X-Signature: <43-char-base64url-hmac-tag>

{"orderId":"o-123","amount":150000}
~~~

Canonical text:

~~~text
hmac-client-nonce-v1
orders-api-production
POST
/v1/orders?mode=commit
application/json
merchant-a
old-2026
1795824000
UHpXKkv1ZdK2MHbNSEUdvw
<sha256-hex-of-raw-body>
~~~

The last line and signature inside angle brackets are **placeholders**—never pass them literally into HMAC. `1795824000` illustrates syntax only; time validity depends on the real **server clock**. For an empty body, SHA-256 is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

**Note:** Signing raw JSON bytes does not guarantee business parsers agree on duplicate keys, numbers, or Unicode; if downstream parsers interpret JSON differently from the verifier, enforce strict content policies. Client/key IDs, audience, and nonce must be **signed**, while authorization to use a client/key ID comes from a trusted key store.

### 7.1. Why sign key ID yet omit key ID from the nonce key?

These answer two different questions:

- **Cryptographic binding:** `X-Key-Id` must be signed so neither key selection nor request identity can be altered while keeping the MAC valid.
- **Replay identity:** used nonces belong to the **principal/audience**, never resetting on credential changes.

Example:

~~~text
R1 uses old-2026 and nonce N:
  valid HMAC -> store (audience, merchant-a, N) = used

R2 uses new-2026 and same nonce N:
  HMAC under new secret may be valid
  yet store (audience, merchant-a, N) still = used
  => REPLAY
~~~

This enforces "one nonce per client request" even while two keys overlap. If a system requires "unique nonce per credential", define and publish a different contract.

### 7.2. Authenticated identity and authorization

Once HMAC, timestamp, and nonce all pass:

~~~text
authenticatedPrincipal:
    clientId = merchant-a
    audience = orders-api-production
    credentialKeyId = new-2026
    verifiedNonce = UHpXKkv1ZdK2MHbNSEUdvw
~~~

The server **still must** enforce authorization: can this client create orders, alter another tenant's order, call `mode=commit`, or read sensitive data? A valid signature does not grant blanket permissions; the nonce store enforces only reuse/replay within the chosen scope.

## 8. Java 17: HMAC Verifier and Authenticated-Client-Scoped Nonce Store

This Java 17 example demonstrates **one clear contract** with no Spring/Servlet or external dependencies:

- Generates 128-bit nonces via `SecureRandom`, encoded in unpadded Base64URL (22 chars).
- Signs canonical requests covering method, raw target, content type, client ID, key ID, timestamp, nonce, and body hash.
- Verifies full 32-byte HMAC-SHA256 tags after strict Base64URL decoding.
- Checks key records match client/audience and are `ACTIVE` or `VERIFY_ONLY` within deadline.
- Uses nonce key `(audience, authenticatedClientId, nonce)`, **excluding key ID**.
- Reserves nonces **only after valid MAC**, 660-second TTL; demo store uses `ConcurrentHashMap.compute` for single-JVM atomicity.
- Concurrency test: for the same client/audience/nonce, only **one** call is accepted.
- Same nonce across **two clients** accepted independently; same nonce across **two key IDs of one client** rejected as replay.

**Limitations:** this is a **core authentication and nonce** illustration, not a production HTTP server, key vault, distributed Redis, authorization, or idempotency service. It does not require Gradle or frameworks.

### 8.1. Source code `ClientScopedNonceHmacDemo.java`

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ClientScopedNonceHmacDemo {
    private static final String VERSION = "hmac-client-nonce-v1";
    private static final String AUDIENCE = "orders-api-production";
    private static final String HMAC = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    private ClientScopedNonceHmacDemo() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
            }
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public enum KeyState { ACTIVE, VERIFY_ONLY, REVOKED }

    // Server-owned record: looked up from trusted key store.
    public record KeyRecord(
            String clientId, String keyId, String audience,
            KeyState state, long verifyUntilEpochSeconds,
            byte[] secret) {
        public KeyRecord {
            if (secret == null || secret.length != 32) {
                throw new IllegalArgumentException(
                        "Expected 32-byte demo shared secret");
            }
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    // Namespace excludes keyId, path, method, or timestamp.
    public record NonceKey(
            String audience, String authenticatedClientId,
            String canonicalNonce) {}

    public interface NonceStore {
        boolean reserve(NonceKey key, long now, long ttlSeconds);
    }

    // DEMO: atomic within 1 JVM, NOT shared across server nodes.
    // No background eviction; production uses a store with real TTL.
    public static final class LocalNonceStore
            implements NonceStore {
        private final ConcurrentHashMap<NonceKey, Long> expiries =
                new ConcurrentHashMap<>();

        @Override
        public boolean reserve(
                NonceKey key, long now, long ttlSeconds) {
            if (key == null || ttlSeconds <= 0) {
                throw new IllegalArgumentException("Invalid nonce TTL");
            }
            AtomicBoolean inserted = new AtomicBoolean(false);
            expiries.compute(key, (id, oldExpiry) -> {
                if (oldExpiry != null && oldExpiry > now) {
                    return oldExpiry; // Replay: preserve existing TTL.
                }
                inserted.set(true);
                return Math.addExact(now, ttlSeconds);
            });
            return inserted.get();
        }
    }

    public static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    // Nonce input already passed HTTP parsing; must be exactly 1 field.
    private static String canonicalNonce(String text) {
        if (text == null
                || !text.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Invalid nonce alphabet/length");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Bad nonce", invalid);
        }
        if (raw.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException(
                    "Non-canonical nonce encoding");
        }
        return text;
    }

    private static long parseEpochSeconds(String text) {
        if (text == null
                || !text.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                    "Epoch timestamp must be seconds");
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException(
                    "Timestamp out of long range", overflow);
        }
    }

    private static boolean inTimeWindow(
            String signedTimestamp, long now) {
        try {
            long signed = parseEpochSeconds(signedTimestamp);
            long delta = Math.subtractExact(signed, now);
            return delta >= -WINDOW_SECONDS
                    && delta <= WINDOW_SECONDS;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return false;
        }
    }

    private static String asciiToken(String input, int max) {
        if (input == null || input.isEmpty()
                || input.length() > max
                || input.chars().anyMatch(c -> c < 0x21 || c > 0x7E)) {
            throw new IllegalArgumentException("Bad signed token");
        }
        return input;
    }

    private static String canonicalContentType(String value) {
        if (value == null || value.length() > 128
                || value.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String contentType = value.trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException(
                    "Unsupported Content-Type");
        }
        return contentType;
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        if (r == null || !"POST".equals(r.method())) {
            throw new IllegalArgumentException("Only POST supported");
        }
        String target = asciiToken(r.rawTarget(), 2048);
        if (!target.matches(
                "/v1/orders\\?mode=(?:preview|commit)")) {
            throw new IllegalArgumentException("Invalid raw target");
        }
        String client = asciiToken(r.clientId(), 64);
        String keyId = asciiToken(r.keyId(), 64);
        if (!client.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid identity");
        }
        String timestamp = asciiToken(r.timestamp(), 19);
        parseEpochSeconds(timestamp); // Do not convert units/text.
        String nonce = canonicalNonce(r.nonce());

        byte[] body = r.rawBody();
        if (body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                VERSION,
                AUDIENCE,
                r.method(),
                target,
                canonicalContentType(r.contentType()),
                client,
                keyId,
                timestamp,
                nonce,
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] calculateMac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32) {
            throw new IllegalArgumentException("Bad shared secret");
        }
        Mac engine = Mac.getInstance(HMAC);
        engine.init(new SecretKeySpec(secret, HMAC));
        return engine.doFinal(canonical);
    }

    public static String sign(Request request, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(
                        calculateMac(secret, canonicalBytes(request)));
    }

    private static byte[] decodeTagStrict(String text) {
        if (text == null || !text.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid signature form");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Bad signature", invalid);
        }
        if (bytes.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException(
                    "Non-canonical/truncated signature");
        }
        return bytes;
    }

    private static boolean keyCanVerify(
            Request r, KeyRecord key, long now) {
        if (r.clientId() == null || r.keyId() == null
                || !r.clientId().equals(key.clientId())
                || !r.keyId().equals(key.keyId())
                || !AUDIENCE.equals(key.audience())) {
            return false;
        }
        if (key.state() == KeyState.REVOKED) return false;
        return key.state() == KeyState.ACTIVE
                || (key.state() == KeyState.VERIFY_ONLY
                    && now <= key.verifyUntilEpochSeconds());
    }

    // Server already looked up KeyRecord by (clientId,keyId,audience).
    // Only when MAC passes do we reserve scope by verified client.
    public static boolean authenticate(
            Request request, String signature,
            KeyRecord key, Clock clock, NonceStore nonceStore)
            throws GeneralSecurityException {
        if (request == null || key == null
                || clock == null || nonceStore == null) {
            return false;
        }
        long now = clock.instant().getEpochSecond();
        if (!inTimeWindow(request.timestamp(), now)
                || !keyCanVerify(request, key, now)) {
            return false;
        }
        final byte[] actual;
        final byte[] expected;
        try {
            actual = decodeTagStrict(signature);
            expected = calculateMac(
                    key.secret(), canonicalBytes(request));
        } catch (IllegalArgumentException invalid) {
            return false;
        }
        if (!MessageDigest.isEqual(expected, actual)) {
            return false;
        }
        // Excludes keyId: avoids resetting replay namespace on rotation.
        NonceKey nonceKey = new NonceKey(
                key.audience(), key.clientId(), request.nonce());
        return nonceStore.reserve(
                nonceKey, now, NONCE_TTL_SECONDS);
    }

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static Request request(
            String client, String keyId, String nonce, long now) {
        return new Request(
                "POST", "/v1/orders?mode=commit",
                "application/json", client, keyId,
                Long.toString(now), nonce,
                "{\"orderId\":\"o-123\",\"amount\":150000}"
                        .getBytes(StandardCharsets.UTF_8));
    }

    // Not measuring timing: uses latch to force concurrent contention.
    private static void concurrentReplayTest(
            Request request, String signature, KeyRecord key,
            Clock clock) throws Exception {
        final int workers = 12;
        LocalNonceStore store = new LocalNonceStore();
        ExecutorService executor =
                Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Boolean>> results = new ArrayList<>();
        try {
            for (int i = 0; i < workers; i++) {
                results.add(executor.submit(() -> {
                    ready.countDown();
                    start.await();
                    return authenticate(
                            request, signature, key, clock, store);
                }));
            }
            require(ready.await(10, TimeUnit.SECONDS),
                    "Threads must reach start latch");
            start.countDown();
            int accepted = 0;
            for (Future<Boolean> result : results) {
                if (result.get()) accepted++;
            }
            require(accepted == 1,
                    "Exactly one of concurrent duplicates can pass");
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();

        byte[] secretOld = new byte[32];
        byte[] secretNew = new byte[32];
        byte[] secretB = new byte[32];
        random.nextBytes(secretOld);
        random.nextBytes(secretNew);
        random.nextBytes(secretB);

        KeyRecord aOld = new KeyRecord(
                "merchant-a", "old-2026", AUDIENCE,
                KeyState.VERIFY_ONLY, now + 120L, secretOld);
        KeyRecord aNew = new KeyRecord(
                "merchant-a", "new-2026", AUDIENCE,
                KeyState.ACTIVE, 0L, secretNew);
        KeyRecord bKey = new KeyRecord(
                "merchant-b", "key-b", AUDIENCE,
                KeyState.ACTIVE, 0L, secretB);

        String nonce = newNonce(random);
        require(nonce.length() == 22, "16 byte nonce -> 22 chars");
        Request a1 = request(
                "merchant-a", "old-2026", nonce, now);
        String sigOld = sign(a1, secretOld);
        LocalNonceStore shared = new LocalNonceStore();

        require(authenticate(a1, sigOld, aOld, clock, shared),
                "Client A accepts first nonce");
        require(!authenticate(a1, sigOld, aOld, clock, shared),
                "Identical replay is rejected");

        // Same client, switch keyId and sign with valid new secret:
        // still REPLAY because nonce scope omits keyId.
        Request aNewKeySameNonce = request(
                "merchant-a", "new-2026", nonce, now);
        String sigNew = sign(aNewKeySameNonce, secretNew);
        require(!authenticate(
                aNewKeySameNonce, sigNew, aNew, clock, shared),
                "Cross-key replay for same client is rejected");

        // Client B uses same nonce as client A with a different secret.
        Request b = request(
                "merchant-b", "key-b", nonce, now);
        require(authenticate(
                b, sign(b, secretB), bKey, clock, shared),
                "Another authenticated client has own namespace");
        require(!authenticate(
                b, sign(b, secretB), bKey, clock, shared),
                "Client B replay is rejected separately");

        // Client A using fresh nonce is accepted.
        Request aFresh = request(
                "merchant-a", "new-2026", newNonce(random), now);
        require(authenticate(
                aFresh, sign(aFresh, secretNew), aNew,
                clock, shared), "New nonce can pass");

        // Bad MAC must not claim the nonce.
        Request toProtect = request(
                "merchant-a", "new-2026", newNonce(random), now);
        String good = sign(toProtect, secretNew);
        byte[] badTag = decodeTagStrict(good);
        badTag[0] ^= 1;
        String forged = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(badTag);
        require(!authenticate(
                toProtect, forged, aNew, clock, shared),
                "Forged MAC must be rejected");
        require(authenticate(
                toProtect, good, aNew, clock, shared),
                "Forged MAC must not poison nonce");

        // REVOKED state must never accept or reserve.
        KeyRecord revoked = new KeyRecord(
                "merchant-a", "new-2026", AUDIENCE,
                KeyState.REVOKED, 0L, secretNew);
        Request revokedRequest = request(
                "merchant-a", "new-2026", newNonce(random), now);
        String revokedSig = sign(revokedRequest, secretNew);
        require(!authenticate(
                revokedRequest, revokedSig, revoked,
                clock, shared), "Revoked credential must fail");

        // Stale timestamp, even with valid MAC, must be rejected.
        Request stale = request(
                "merchant-a", "new-2026",
                newNonce(random), now - 301L);
        require(!authenticate(
                stale, sign(stale, secretNew), aNew,
                clock, shared), "Stale request must fail");

        // Demo TTL check: fails before expiry, reservable again after TTL
        // (old timestamps would no longer be valid by then).
        LocalNonceStore ttlStore = new LocalNonceStore();
        NonceKey ttlKey = new NonceKey(
                AUDIENCE, "merchant-a", newNonce(random));
        require(ttlStore.reserve(
                ttlKey, now, NONCE_TTL_SECONDS), "Reserve once");
        require(!ttlStore.reserve(
                ttlKey, now + 659, NONCE_TTL_SECONDS),
                "Nonce still reserved at 659 sec");
        require(ttlStore.reserve(
                ttlKey, now + 661, NONCE_TTL_SECONDS),
                "Nonce can expire after full TTL");

        // Concurrent requests sharing same nonce: exactly 1 accepted.
        Request racing = request(
                "merchant-a", "new-2026", newNonce(random), now);
        concurrentReplayTest(
                racing, sign(racing, secretNew), aNew, clock);
        System.out.println("PASS client-scoped nonce HMAC/replay tests");
    }
}
~~~

### 8.2. Running the example

Save the Java snippet to `ClientScopedNonceHmacDemo.java`, compile and run with JDK 17+:

~~~bash
javac ClientScopedNonceHmacDemo.java
java ClientScopedNonceHmacDemo
~~~

Expected output:

~~~text
PASS client-scoped nonce HMAC/replay tests
~~~

### 8.3. Most important test cases

| Scenario | Expected Outcome |
|---|---|
| Client A sends nonce N with valid old `VERIFY_ONLY` key | **ACCEPT** first time |
| Same A replays old request | **REJECT** |
| Same A re-signs N with new `ACTIVE` key | **REJECT** per client-scoped policy |
| Client B signs N with its own secret | **ACCEPT** first time |
| Same B replays N | **REJECT** independently |
| Client A generates a fresh nonce | **ACCEPT** |
| Forged MAC using an absent nonce | **REJECT**, no reservation |
| Real request after forged MAC with same nonce | **ACCEPT**, not poisoned |
| `REVOKED` key with valid HMAC | **REJECT**, regardless of nonce |
| 301-second-old timestamp | **REJECT** even with valid HMAC |
| 12 concurrent requests same client/nonce | **Exactly one** request accepted |

The concurrency test uses `CountDownLatch`, `ConcurrentHashMap.compute`, and `Future`. It proves the **atomicity rule within one JVM over demo data**; it does not prove multi-node safety. In real deployments, replace `LocalNonceStore` with a distributed store offering atomic insert-if-absent and expiration.

### 8.4. Limitations of the Java code

The code deliberately **omits** these production components:

- Real HTTP server/parser; checking **duplicate `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`** belongs in the HTTP adapter/edge before headers collapse into single Strings.
- Key lookup from KMS/secret manager and real tenant/audience policies; `KeyRecord` is instantiated in the test for illustration.
- Distributed nonce store backend with transactions/TTL/eviction policies, metrics, and fail-closed behavior. `ConcurrentHashMap` keeps expired records in memory until the next access.
- Gateway principal authentication and signed identity metadata protected over mTLS/internal channels.
- Authorization by action, resource, tenant, and business idempotency.
- Integration tests against real raw targets/bodies over HTTP/1.1/2/3, decompression, and proxy rewrites.
- **Quota/rate limiting** policies preventing a compromised-key client from filling the store with many valid nonces.
- Side-channel analysis of key lookup and uniform error responses before returning HTTP statuses.

The `Request` structure clones raw body bytes on construction/access to avoid accidental mutation; real adapters still must enforce body byte limits, HTTP framing, and content coding per contract. The example returns a simple boolean to avoid exposing detailed network oracles.

## 9. Client-Scoped Nonce Test Matrix

### 9.1. Golden namespace fixtures

Assume audience `orders-api-production`, two authenticated principals `merchant-a` and `merchant-b`, and merchant A's two key IDs `old-2026` / `new-2026`. Fixtures need expectations **generated independently**, never relying solely on the function under test.

| Case | Authenticated Client | Key ID | Nonce | HMAC | Outcome / Reason |
|---|---|---|---|---|---|
| A1 | merchant-a | old-2026 | N1 | Valid | **ACCEPT** first time |
| A2 | merchant-a | old-2026 | N1 | Valid | **REPLAY** |
| A3 | merchant-a | new-2026 | N1 | Valid with new key | **REPLAY** even though key ID changed |
| A4 | merchant-a | new-2026 | N2 | Valid | **ACCEPT** if time/key valid |
| B1 | merchant-b | key-b | N1 | Valid with secret B | **ACCEPT** even though A used N1 |
| B2 | merchant-b | key-b | N1 | Valid | B's own **REPLAY** |
| A5 | merchant-a | new-2026 | N3 | Invalid | **REJECT**, **do not reserve** |
| A6 | merchant-a | new-2026 | N3 | Valid | **ACCEPT** after A5 |
| A7 | merchant-a | revoked-key | N4 | Mathematically valid | **REJECT** because key is revoked |
| A8 | merchant-a | new-2026 | N5 | Valid yet timestamp too old | **REJECT**, do not reserve |
| A9 | merchant-a | new-2026 | N6 | Valid yet unauthorized resource | Authentication may pass; **authorization DENY** |
| C1 | merchant-a | new-2026 | N7 | Valid | Two concurrent requests: **exactly 1 accept** |

Each label `N1`, `N2` in the table represents a **specific 128-bit canonical nonce** in fixtures, not the literal 2-character string sent over HTTP. The table describes replay policy outcomes assuming all other format fields are valid.

### 9.2. Format tests on nonce inputs

| Input | Expectation |
|---|---|
| 16 random bytes encoded unpadded Base64URL (22 chars) | **Format accepted** |
| 15 bytes encoded unpadded (20 chars) | Reject |
| 17 bytes encoded unpadded (23 chars) | Reject |
| 22-char nonce in valid alphabet with noncanonical pad bits | Reject on round-trip |
| Nonce containing `+` or `/` | Reject: not Base64URL |
| Nonce ending with `=` | Reject: padding forbidden |
| Nonce containing `%2F`, `%3D` as header text | Reject: URL-encoding outside grammar |
| Nonce with embedded whitespace | Reject |
| CR/LF/NUL or non-ASCII Unicode | Reject at HTTP parser/format |
| Two `X-Nonce` headers | Reject; do not pick first/last |
| Header joined as comma-list | Reject |
| Missing `X-Nonce` | Reject |
| Format-valid nonce omitted from canonical request | Broken design; nonce must be signed |
| Validly signed nonce already used | Replay rejected |

**Note:** there is no way to verify "sufficient 128-bit randomness" from a single isolated nonce. Validation checks only byte length/encoding; assessing entropy requires inspecting the nonce generation API, seeding process, collision tests, and CSPRNG usage.

### 9.3. Timestamp and TTL tests

Using `Clock.fixed` at `n` and a ±300-second timestamp policy:

| Timestamp Relative to `n` | Freshness | Nonce Behavior |
|---|---|---|
| `n-301` | Reject | Do not reserve |
| `n-300` | Time accepted | Reserve if HMAC valid |
| `n` | Accepted | Reserve if HMAC valid |
| `n+300` | Time accepted | Reserve if HMAC valid |
| `n+301` | Reject | Do not reserve |
| `n` with already-reserved nonce | Time accepted | **Replay reject** |
| `n+1` same nonce, fresh MAC | Time accepted | **Replay reject**, since timestamp is not in scope |
| `n` same nonce, new key ID | Time/key accepted | **Replay reject** under client-scoped policy |
| Store deletes nonce before timestamp expires | Security bug | Test must catch replay slipping through |

Test TTL against **real store time**, not just a map holding an expiry field. With `W=300`, a request `t` can remain valid from `t-300` to `t+300`. Retention must cover at least that span **plus actual clock drift across nodes**.

### 9.4. Concurrency and consistency tests

Run these scenarios in production-like environments:

1. Send **100 concurrent requests** sharing the same authenticated client/audience/nonce and valid HMACs across multiple replicas. **At most 1** request may clear the replay check.
2. Send the same nonce across **100 distinct authenticated clients**; if each has a valid MAC, none should cross-block merely because the nonce matches.
3. During key rotation, concurrently send requests sharing a nonce from the **same client's** old and new keys; only one reservation may succeed.
4. Change HTTP method/URI/body and re-sign with the same key while reusing the nonce: must be blocked under the chosen namespace.
5. Shut down a Redis zone or nonce store; whenever an atomic write cannot be confirmed, verifiers must **fail closed**.
6. Test replication/failover when two concurrent requests hit two regions; both must never accept due to eventual consistency.
7. Near store capacity, verify whether eviction policies drop nonces prior to TTL expiry.
8. Under multi-node clock skew, verify TTL/boundaries never open a replay window from early store expiration.
9. Test a client SDK bug reusing a nonce from a mutable singleton field across requests; staging tests should catch it.
10. Observe retries through the gateway. If the gateway auto-repeats an identical HMAC POST, anti-replay rejects it; retries require client re-signing and **idempotency**.

### 9.5. Property-based tests

Properties worth automating:

- **Client isolation:** `reserve(A,N)` never affects `reserve(B,N)` when `A != B`.
- **Nonce reuse rejection:** the same `(audience,client,N)` is never accepted twice within the retention window.
- **Key rotation stability:** changing `keyId` while keeping authenticated client + nonce does not alter replay decisions.
- **Audience isolation:** services with distinct audiences hold separate namespaces; signatures/key policies must still bind audience.
- **Atomic uniqueness:** concurrent threads/nodes racing on one key yield at most one successful insert-if-absent.
- **No poisoning:** invalid signatures write zero nonce records.
- **TTL soundness:** records never expire before all requests carrying that timestamp become invalid.
- **Canonical encoding:** for any 16 bytes, exactly one unpadded Base64URL string is accepted.
- **MAC binding:** modifying a nonce post-signing causes HMAC mismatch with overwhelming probability.
- **Authorization separation:** passing the replay check never implies permission on a resource.

## 10. Proxy/Gateway, Header Trust, and Tenant Separation

HMAC can be verified at the **API gateway** or inside the **backend**, yet the nonce namespace must rely on an identity authenticated right at that boundary.

~~~text
Client merchant-a
    |
    | POST /v1/orders?mode=commit
    | X-Client-Id: merchant-a
    | X-Key-Id: old-2026
    | X-Timestamp: t
    | X-Nonce: N
    | X-Signature: tag
    v
Gateway (may translate HTTP/2 -> HTTP/1.1)
    |
    v
HMAC verifier
    1. Reject malformed headers, duplicate fields
    2. Lookup verified key owner/audience
    3. Validate timestamp, canonical request and MAC
    4. Reserve (audience, verifiedClientId, N) atomically
    |
    v
Business handler
    5. Authorization + idempotency
~~~

### 10.1. Common pitfalls passing client identity through proxies

| Case | Risk | Mitigation |
|---|---|---|
| Proxy accepts client-supplied `X-Verified-Client: merchant-b` from the Internet | Spoofs principal, corrupts nonce namespace | Edge strips untrusted headers and sets metadata only after verify |
| Backend uses `X-Forwarded-For` to scope nonces | NAT/proxies make clients share or switch IPs | Scope by HMAC principal, never network address |
| Gateway verifies, then backend re-verifies against a different nonce store | Two layers disagree on accept/reject | Define a single reservation point or explicit transaction |
| Gateway rewrites `X-Client-Id` before verification | Client MAC stops matching or wrong lookup | Do not rewrite signed identity; verify at edge if needed |
| Gateway changes `X-Key-Id` | Picks wrong secret/key state | Sign key ID and check ownership |
| Gateway strips `X-Nonce` or duplicates header | Cannot verify fully | Reject; never mint nonces on the client's behalf |
| HTTP/2 header normalization | Field names are case-insensitive; values may differ | Test real multiplicity and canonical values |
| Proxy auto-retries POST | Nonce reused across repeated requests | Avoid silent retries of side-effecting requests; use idempotency |
| Gateway caches authentication decisions | Bypasses freshness/nonces | Never cache "verified" across separate requests |
| Multi-region backend | Eventually consistent nonce store | Atomic shared reservation or consistent routing |

If the gateway passes a verified principal to the backend, that assertion must travel over **mTLS or an equivalent trusted channel**, never an open header any client can spoof. The backend must still enforce resource-level authorization.

### 10.2. Placing the nonce reservation boundary

Pick one clear ownership model:

**Option A — Verify and reserve at the edge:** the edge validates the full canonical request before body/URI transforms, reserves the nonce, and forwards the authenticated principal. The backend handles authorization/idempotency. Fits when the edge has access to the key store, nonce store, and trusted internal links.

**Option B — Verify and reserve at the backend:** proxies preserve signed method/target/headers/body verbatim, the backend reads exact raw bytes, and the nonce store is atomic across all backend nodes.

Never reserve at the edge under `(clientId, keyId, nonce)` and again at the backend under `(clientId, nonce)` hoping they agree. Namespace mismatches produce confusing rejections or replay gaps.

## 11. Attacks, Mistakes, and Safe Operations

### 11.1. Nonce poisoning via forged HMAC requests

**Flaw:** server reserves nonces before comparing MACs. An attacker sees a nonce in traffic/logs and sends a forged MAC with the same client ID and nonce. Marking it used blocks the real client.

**Defense:** reserve only after key ownership, key state, and HMAC are all valid. Avoid logging full nonces from untrusted requests unnecessarily.

### 11.2. Rate limiting and storage exhaustion

Even when storing nonces only after valid HMACs, a client **holding a real secret** can blast millions of fresh requests to exhaust the nonce store. The server needs:

- Request-per-second and burst limits per authenticated client.
- Concurrency, body size, and HMAC CPU budgets.
- Store retention/TTL and capacity sized for peak traffic.
- Monitoring active nonce counts per namespace to spot cardinality spikes.
- Abuse response policies for credentials, including rotation/revocation.

Never relieve storage pressure by **deleting unexpired nonces** while still accepting authenticated requests; that opens a replay window.

### 11.3. Compromised keys—and why nonces can't save them

If a client's shared secret leaks, an attacker can **craft brand-new requests** with fresh nonces and valid HMACs. The nonce store blocks only **replay of previously seen nonces**—it cannot cure key compromise. Remediate by revoking the key, issuing a fresh secret, tightening permissions, and auditing.

If an attacker observes only a signed request **without knowing the secret**, they cannot forge an HMAC for a new nonce given HMAC-SHA256's security. They can, however, **replay the captured copy** within the window if the nonce store is broken or if they win a race before the original request arrives. Atomic reservation allows **at most one** copy to proceed—it cannot guarantee the first arrival is the legitimate sender; TLS and transport protection remain essential.

### 11.4. Consumed nonce after authorization fails

Under the illustrative pipeline, nonces are reserved **after valid MAC yet before authorization**. Thus a validly signed request lacking permissions still consumes its nonce; resending the exact nonce after permissions change is flagged as replay.

That is a sound design choice when "one received and authenticated request" counts as one nonce use. Never reorder reservation solely for "easier retries" if doing so allows processing the same request multiple times. A specific API may tie reservation into an authorization/business transaction, provided it proves atomicity, failure handling, and zero stray side effects.

### 11.5. Timing/error oracles should not leak to clients

Internally, verifiers may log distinct reasons:

~~~text
bad_nonce_format
invalid_key_state
invalid_signature
timestamp_out_of_window
nonce_already_used
nonce_store_unavailable
permission_denied
~~~

Externally, responses should be designed **not to reveal key existence or MAC verification details**. For instance, HTTP 400 for malformed inputs, 401 for authentication failures, 403 for missing permissions, and 503 when a mandatory nonce store fails are common choices, though not rigid rules across all APIs.

Never return expected HMACs, secrets, stack traces, or byte/timing mismatch info. When logging `X-Nonce`, remember it increases cardinality, risks log injection if unvalidated, and exposes request correlation IDs; consider hashing/truncating per logging policy.

## 12. Hands-On Exercises

**Exercise 1 — Scope classification:** Given a nonce `N` and two authenticated clients A and B, compare behavior under store keys `N`, `(client,N)`, and `(audience,client,N)`. Which prevents cross-tenant blocking?

**Exercise 2 — Key rotation:** Client A sends nonce `N` using `oldKey`, then signs a different request still carrying `N` using `newKey`. If the store key is `(client,keyId,nonce)`, what happens? Fix the scope to enforce one-time nonces per client.

**Exercise 3 — Forged signature:** An attacker sends `X-Client-Id: A`, nonce `N`, and a bad MAC. Why must the server not reserve `N` before checking HMAC? Write a test showing A's real request arriving right afterward.

**Exercise 4 — Randomness:** With 128-bit CSPRNG nonces and `q = 10^9` generations for one client, estimate birthday collision probability. Why isn't a millisecond timestamp equivalent to 128-bit randomness?

**Exercise 5 — TTL:** Timestamp `t` is accepted from `t-300` to `t+300`. If the store reserves at `t-300` with a 300-second TTL, when can replays slip through? Why is a 660-second TTL a reasonable illustrative choice?

**Exercise 6 — Redis:** Write the atomic insert-if-absent command for a nonce key with a 660-**second** TTL. Contrast `EX 660` with `PX 660` and explain why `SETNX` followed by `EXPIRE` is less safe on crashes.

**Exercise 7 — Race:** Two backends concurrently receive a valid request with nonce `N` and both `GET` missing. What happens if both `SET`? How does atomic reservation ensure only one accepts?

**Exercise 8 — Gateway:** A request is verified at the edge, and the backend reads `X-Verified-Client` from headers. An attacker injects that header directly. Design a trusted metadata channel and decide where nonce reservation happens.

**Exercise 9 — Multi-region:** Two regions have nonce stores using eventual consistency. Can the same nonce be accepted in both regions? Propose a consistent reservation or routing strategy.

**Exercise 10 — Retry/idempotency:** A client submits order creation with nonce `N1` and times out even though the server created the order. The client retries with nonce `N2`. Why do valid HMAC and fresh nonce still fail to guarantee "create order once"? Propose a signed idempotency key.

**Exercise 11 — Authorization:** Merchant A has a valid HMAC and fresh nonce yet tries to edit Merchant B's order. State the outcome of the replay check and of authorization.

**Exercise 12 — Revoked key:** An old key is revoked after rotation. A request arrives with a valid MAC under the old secret and an unused nonce. May it reserve the nonce? Why or why not?

## 13. Client-Scoped Nonce Design Checklist

1. **Explicit principal:** verify ownership of client/key/audience; scope from authenticated client ID, never IP or unverified raw headers.
2. **Stable namespace:** choose `(audience, authenticatedClientId, nonce)` when uniqueness must span key rotation and endpoints.
3. **Sufficient nonce entropy:** at least 16 CSPRNG bytes per example, generated **per request**; never reused in a client singleton.
4. **Unique representation:** 22-character unpadded Base64URL for 16 bytes; strict decode and re-encode; reject padding, bad alphabet, duplicate headers.
5. **Sign the nonce:** include nonce alongside method, URI, client/key IDs, timestamp, and body digest in the canonical request.
6. **Proper HMAC:** look up the secret of the exact key record, check key state; compare 32-byte Base64URL tags via `MessageDigest.isEqual`.
7. **Timestamp:** clearly define epoch seconds/inclusive window; never guess milliseconds.
8. **Atomic reservation:** only after valid MAC, one insert-if-absent command with TTL shared across every verifier authorized for that client.
9. **Safe TTL:** cover the maximum timestamp acceptance interval plus operational margin; never confuse Redis seconds with milliseconds.
10. **No rotation bypass:** maintain the same nonce namespace across a client's key IDs per contract.
11. **Fail closed:** reject requests whenever the mandatory nonce store cannot confirm uniqueness.
12. **Capacity/rate limits:** per-client quotas so a compromised-key client cannot exhaust the store; never drop unexpired entries to relieve pressure.
13. **Gateway:** protect signed fields and principal metadata; never trust Internet-facing `X-Verified-Client`.
14. **Idempotency:** retries use fresh nonces and HMACs while keeping a consistent idempotency key per business operation.
15. **Authorization:** authenticated clients still need permissions on actual action/resource/tenant; unused nonces never grant permissions.
16. **Testing:** golden fixtures across clients, across keys, concurrency, TTL, key revocation, multi-region failovers, and HTTP/1.1/2 gateways.

## 14. Conclusion

A **client-scoped nonce** answers: *"By whom was a nonce used, and within which service scope?"* Under the illustrative contract, the replay key is **`(audience, authenticatedClientId, canonicalNonce)`**—not just the nonce alone, not the IP, and not `(client,keyId,nonce)` when policy demands uniqueness **across key rotation**.

Safe protection combines **128-bit CSPRNG nonces**, canonical Base64URL, nonces signed inside HMAC, short-lived timestamps, **atomic reservation post-HMAC**, TTLs spanning the timestamp window, and a **consistent store shared across all verifiers**. Different clients can share the same nonce string without blocking each other; the same client reusing a nonce is blocked even after switching to a new key. Nonces never replace secrets/key rotation, TLS, idempotency, or authorization; each mechanism guards a distinct boundary of the HTTP request.

**References:**

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC algorithm and tag semantics.
- [RFC 4231 — Test Vectors for HMAC-SHA-256](https://www.rfc-editor.org/rfc/rfc4231): known-answer vectors for verifying HMAC engines independently.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, padding, and canonical pad bits.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, URIs, HTTP fields, and semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request framing and header parsing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 pseudo-headers and protocol translation.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): an HTTP signing standard for reference; `hmac-client-nonce-v1` here is a **custom illustrative contract**, not claiming RFC 9421 compliance.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): generating random nonces via CSPRNG.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC-SHA256 from JCA.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): `MessageDigest.isEqual` for raw tag bytes.
- [Java SE 17 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic `compute` within one JVM; does not replace a distributed datastore.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): `NX`, `EX`, and `PX` for atomic nonce reservation (requires safe production store configuration).
