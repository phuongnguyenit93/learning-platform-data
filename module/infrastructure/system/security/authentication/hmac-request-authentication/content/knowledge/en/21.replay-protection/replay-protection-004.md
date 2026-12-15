# Nonce-based replay protection in HMAC HTTP request authentication

## Learning objectives

After this lesson, you can:

- Recognize **replay attacks**: an attacker re-sends a **validly signed** HTTP request without knowing the shared secret.
- Explain **why HMAC and timestamps alone do not prevent replay**, and the role of a **signed nonce inside the canonical request** combined with a **stateful nonce store**.
- Design the pipeline **format → time window → scoped key lookup → server canonicalization → HMAC verification → atomic nonce claim → authorization/business logic**.
- Select the **uniqueness scope (nonce scope)**, time window, TTL calculation, Redis/SQL storage key, and **fail-closed** policy when the shared store is unavailable.
- Distinguish **atomicity**, **cross-replica consistency**, **failover recovery**, and the "exactly once" promise that a standalone nonce store cannot provide.
- Write a Java 17 example using `SecureRandom`, `java.time.Clock`, `javax.crypto.Mac`, `MessageDigest.isEqual`, and a `NonceStore` interface, alongside negative tests for replay and tampered nonces.
- Test sequential, concurrent, cross-node/region, proxy/gateway, and key-rotation replays, while separating replay from **idempotency** and **authorization**.

**Context:** This lesson belongs to the **Replay protection** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module describes authenticating HTTP requests using a **shared secret** and a **canonical request** covering method, URI, headers, or body under a signing contract; practicing HMAC verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and distinguishing authentication from authorization. This lesson focuses on **Nonce-based replay protection**, specifically **atomically checking and recording nonces after signature validation**, rather than merely generating a random string.

> Header names `X-*` and profile `replay-nonce-v1` are **example contracts** for explaining the design. A real API must publish its exact wire protocol, signing data sources, key scope, time window, and error policy; never assume every HMAC API uses the same format.

## 1. Replay attack: how can a valid signature be abused?

Suppose a legitimate partner sends a request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <current-epoch-seconds>
X-Nonce: <128-bit-base64url-nonce>
X-Signature: <hmac-sha256-base64url>

{"orderId":"O-42","amount":120000}
```

Angle brackets `<...>` are **placeholders** only. The system can verify the HMAC successfully: the partner used a valid secret, and signed fields were not tampered with. Yet if the entire signed request is captured, another party can **re-send those exact bytes**, including the same timestamp, nonce, and HMAC tag.

Neither decrypting HMAC nor knowing the secret is needed to **replay an already valid request**. HMAC detects **modification**, not **repetition**.

### Three requests that look similar yet differ in policy

| Request arriving at server | HMAC | Timestamp | Nonce store | Decision |
|---|---|---|---|---|
| First time: valid tag, unused nonce N | Valid | Within window | N absent | May pass authentication/replay gate |
| Second time: **verbatim** re-send of tag, timestamp, nonce N | Still valid | May still be in window | N present | **Reject replay** |
| New request: similar payload, fresh timestamp/nonce, fresh tag | Valid if client holds secret | Within window | Fresh nonce | May pass replay gate; **not necessarily safe to re-run business logic** |

The last example is crucial: a valid client can create a **new order** with identical contents to a previous one. A nonce store does not solve customers accidentally placing/paying for orders twice; **idempotency** and separate business transactions are required.

### Conditions where replay attacks become concerning

- Operations with **side effects**: creating orders, transferring funds, updating state, deleting resources, issuing tokens.
- Requests can be observed or captured from logs, proxies, internal services, test systems, or an under-protected channel. **TLS remains mandatory** to limit on-the-wire exposure.
- Verifiers only compare the MAC or check timestamps without recording nonces.
- Multiple replicas handle requests, each using its own local nonce cache.
- A system has a nonce store, yet uses too short a TTL, loses state on failover, or uses non-atomic **check-then-set**.

A replay attack does **not** require the attacker to alter the HMAC: accepting **an old still-valid signature** again is the problem itself.

## 2. Three essential layers: HMAC, timestamp, and nonce store

Nonce-based replay protection typically combines three coordinated layers:

1. **HMAC** binds the nonce and timestamp to **method, URI, signed headers, and body digest**. Attackers without the secret cannot alter the nonce or timestamp while keeping the old tag.
2. **Timestamp window** bounds when the server accepts a signed request, e.g., `now−300 ≤ t ≤ now+300`, with `now` taken from the server clock.
3. **Nonce store** records accepted nonces within the appropriate scope, rejecting any repeat use even if the HMAC remains valid and the timestamp is still fresh.

If any layer is missing:

| Missing control | What can happen? |
|---|---|
| Unsigned nonce | Attacker swaps nonce for a new value, keeps old HMAC, evades duplicate checks |
| Unsigned timestamp | Attacker edits old timestamp to current time, keeps old HMAC |
| No time window check | A very old request can be re-tried if nonce state is lost/deleted |
| No nonce store | Copies still inside the time window can pass multiple times |
| Non-atomic nonce store | Two concurrent copies both see nonce absent and both get processed |
| Local-only nonce store | Sending a copy to another replica with an empty cache succeeds |
| Insufficient TTL | Same request remains timestamp-valid after nonce eviction |
| Improper scope key | Can bypass via key rotation, environment, or inconsistent tenant/audience |
| No authorization | Valid HMAC requests can still manipulate out-of-scope resources |

A **128-bit** random nonce makes accidental collisions negligible if the client uses a proper CSPRNG, yet it **cannot store request history**. The "used or unused" property comes solely from **server-side state**.

## 3. Nonce: unique per scope, not a secret

A nonce (*number used once*) is a value that must **not repeat** within the scope and period protected by the replay policy. For server-to-server HTTP HMAC, a practical profile is:

```text
raw nonce        = 16 bytes from CSPRNG
expected entropy ≈ 128 bits if CSPRNG is uniform
wire text        = Base64URL_NoPadding(raw nonce)
text length      = 22 ASCII characters
```

**Format length does not prove randomness**. The string `AAAAAAAAAAAAAAAAAAAAAA` decodes to 16 zero bytes; it matches the **format**, yet if a client hardcodes it for every request, the second request gets blocked and nonce generation fails requirements.

### Wire rules of profile `replay-nonce-v1`

| Property | Rule |
|---|---|
| Header | `X-Nonce`, **exactly one occurrence** |
| Raw nonce | **16 bytes** generated by `SecureRandom`/CSPRNG |
| Encoding | **Unpadded** Base64URL |
| Text length | **22 characters**, alphabet `A-Z a-z 0-9 - _` |
| Canonical encoding check | Decodes to exact 16 bytes, re-encoding must equal received string |
| Case/whitespace | Case-sensitive value, no arbitrary lowercasing/trimming |
| Missing/duplicate header | Reject at HTTP parser/ingress |
| Nonce in HMAC | Sign **`x-nonce:` + validated nonce text** |
| Replay claim | After valid HMAC, before side effects |
| Replay store | Shared across replicas able to process the same nonce |
| Key rotation | Nonce scope does not change just because `keyId` changes version |

With 16 bytes, the final Base64URL character carries only partial data bits; some decoders accept **noncanonical pad bits**. Therefore, do not rely solely on regex; **decode → verify 16 bytes → re-encode → compare text**.

**Nonces differ from HMAC tags:** a nonce is 16 random bytes → 22 unpadded Base64URL chars; an HMAC-SHA256 tag is **32 bytes** → **43** unpadded Base64URL chars. Never use a tag as a nonce, and never treat a nonce value as proof of holding the secret.

## 4. How is the nonce protected by the canonical request?

Suppose an API accepts `POST /v1/orders`, JSON request body, and `Idempotency-Key` header. A versioned signing contract should bind:

- **Method** actually executed by the backend.
- **Raw request-target**, including query if the endpoint allows queries.
- **Public Host/authority** verified by ingress.
- **Content-Type** and business-critical headers.
- Client ID and key ID to select the right key record.
- **Timestamp** and **nonce text**.
- SHA-256 of **raw body bytes**.

Example canonical string:

```text
replay-nonce-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-2026-001
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<22-char-base64url>
body-sha256:<base64url-sha256-of-exact-body>
```

**Byte-level** rules:

1. Line names and ordering are fixed; lines are separated by **LF** (`0x0A`), **no trailing LF**.
2. Encode canonical string as **UTF-8 without BOM**.
3. Body digest = `SHA256(exactRawBodyBytes)`, unpadded Base64URL.
4. Tag = `HMAC-SHA256(secretKeyBytes, canonicalRequestBytes)`, full **32 bytes**.
5. `X-Signature` = unpadded Base64URL of tag, **43 characters**.
6. Do not sign `X-Signature` itself to avoid self-reference.
7. Verifier **rebuilds** canonical bytes from the actual received request; never trust a client-sent `X-Canonical-Request` header.
8. Business headers like `Idempotency-Key` must be signed if handlers rely on them, or bound through another trusted context.

**Attempting to alter the nonce after signing:** if an attacker swaps `X-Nonce` from N to M while keeping the tag computed with N, the `x-nonce:` line changes. Expected HMAC will differ from the received tag and the verifier rejects **before touching the nonce store**.

**Attempting a verbatim replay:** if the attacker keeps N and all signed fields, HMAC still matches. Only a **stateful replay gate** can reject the copy.

## 5. Safe processing order in the verifier

Do not call the nonce store as soon as the parser spots `X-Nonce`; at that point the header is **untrusted**. A suggested order:

```mermaid
flowchart TD
    A["HTTP request reaches ingress"] --> B["Parse HTTP/framing, limits, reject duplicate headers"]
    B --> C["Validate nonce/signature/timestamp format and signed fields"]
    C --> D["Server time window prefilter"]
    D --> E["Lookup key by env/clientId/keyId/audience; check state"]
    E --> F["Build canonical bytes from actual received request"]
    F --> G["HMAC-SHA256 and compare full 32-byte tag"]
    G --> H{"MAC valid?"}
    H -- No --> I["Reject: do not write nonce"]
    H -- Yes --> J["Atomic claim nonce in shared store + TTL"]
    J --> K{"Claim succeeded?"}
    K -- No --> L["Reject replay / fail closed"]
    K -- Yes --> M["Create authenticated principal and context"]
    M --> N["Authorization + validation + idempotency + transaction"]
```

### Why claim **after HMAC**?

Suppose nonce N belongs to a valid request that has not yet reached the backend. An attacker sends `X-Nonce: N` with a forged signature. If the server writes N **before checking HMAC**, the attacker can **occupy the nonce** and cause the subsequent valid request to fail. This is a denial-of-service attack on replay state.

When recording the nonce **only after a valid HMAC**, an attacker without the secret cannot use a forged tag to occupy a valid nonce's slot. Still, an attacker holding a **copy of the real request** can submit it first; "first accepted claim wins" may stop the original request from running. Nonces prevent **duplicate processing**, not guarantee the real client wins the race.

### When can timestamps be checked?

Checking timestamp **format** and time window before HMAC is often a load-shedding optimization. However, a client-supplied timestamp is **authenticated only after the HMAC matches**; never grant a principal or trigger side effects merely because the integer looks valid.

Not every system must use the exact same prefilter order, yet these invariants must hold:

- Never **claim a nonce** before key and HMAC are verified.
- Never **execute side effects** before the replay claim succeeds.
- Never treat header-declared client ID/key ID as an **authenticated principal** before MAC matches.
- Never skip **authorization** after the principal is created.

## 6. Nonce store scope: preventing cross-key and cross-environment replay

Define the **replay namespace** before picking a Redis key or SQL primary key. One choice for the Orders API:

```text
nonce identity = (
    environment,
    audience/service,
    authenticated client identity,
    canonical nonce bytes or canonical nonce text
)
```

| Component | Example | Why is it needed? |
|---|---|---|
| Environment | `production` | Avoids accidentally sharing namespaces between sandbox and production |
| Audience/service | `orders-api` | Separates contexts where a signature is allowed |
| Authenticated client | `partner-17` from verified key record | Maintains uniqueness within client scope |
| Nonce | Validated `22-char Base64URL` | Detects already accepted values |

### Error-prone scoping choices

**Scope by nonce alone:** protects against replay across all clients, yet two clients coincidentally picking the same nonce will interfere with each other. Not necessarily insecure, though it carries different cost and availability policies.

**Scope by `(clientId, keyId, nonce)`:** when the same client rotates `k1` → `k2`, value N sits in two separate namespaces. If the protocol/keys permit new requests signed under both versions, this split leaves a gap relative to the goal "one nonce per client per window." **Avoid adding key ID to the scope** unless explicitly analyzed and decided otherwise.

**Scope by unverified self-declared `clientId`:** an attacker could send the same signature while changing the ID to switch namespaces; if the ID is signed, HMAC should block tampering. Safer is taking identity **from the verified key record** and binding scope to owner/audience.

**Scope per replica:** fails to stop replays routed by a load balancer to another node.

**Scope arbitrarily by `timestamp`:** if a valid client re-signs the same nonce with a new timestamp, the store might treat it as a different identity. If the goal is uniqueness throughout the nonce's client lifetime, **do not** include timestamp in the store key in a way that creates a fresh namespace per signing.

### Constructing store keys without structural collisions

Do not join fields with an arbitrary delimiter if data can contain that character. For example, `a|bc` + `d` collides with `a` + `bc|d`. Use:

- Tuple/unique columns in SQL.
- **Length-prefixing** for serialized fields, e.g., `len:value`.
- Or a digest with explicit field separation; consider identifier exposure in key names/logs and fingerprint length.

Nonce records are **anti-replay state**, not secrets. Still, restrict read/write permissions on the store because exposing client identities, traffic patterns, or allowing key deletion poses risks.

## 7. Atomic claim: Redis, SQL, and consistency mechanisms

### 7.1. Redis: SET with NX and TTL in **one operation**

For a Redis instance/topology with established semantics, a sample operation:

```redis
SET replay:v1:<scoped-key> 1 NX EX 605
```

Where:

- `NX`: write only if key **does not exist yet**.
- `EX 605`: set expiration in seconds **in the same operation**.
- When Redis returns success per contract, the nonce is claimed; when key exists, reject.
- On Redis timeout, disconnect, or uncertain response, **never assume the claim succeeded**.

This is an example, not a guarantee that simply using Redis yields multi-region safety. **Asynchronous Redis replication/failover** can leave a claim acknowledged by the old node **unpersisted** on the promoted replica after failover. If strict at-most-once across failover is required, evaluate consistency/durability models, topology, and storage options suitable for the threat model.

### 7.2. SQL: unique constraint within a transaction

Another design uses a table:

```sql
CREATE TABLE accepted_nonces (
    environment VARCHAR(32) NOT NULL,
    audience VARCHAR(64) NOT NULL,
    client_id VARCHAR(128) NOT NULL,
    nonce VARCHAR(22) NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    PRIMARY KEY (environment, audience, client_id, nonce)
);
```

A transaction attempts to **INSERT** the new key tuple; the unique constraint ensures two concurrent transactions cannot both commit records with **the same primary key** on a properly guaranteed primary/database.

If insert succeeds: fresh nonce; duplicate-key error: replay. If connection error/transaction outcome is unknown: **fail closed**, and reconcile if business rules require. Expiry cleanup and partition retention must ensure **records are never deleted before the actual replay deadline**.

**Note:** specific SQL databases vary in transaction/locking behavior; when distributed across multiple primaries, verify uniqueness **across the entire protected domain**, not merely local to one shard.

### 7.3. Why is separate check-then-write wrong?

```text
Replica A: EXISTS(scope,N) -> false
Replica B: EXISTS(scope,N) -> false
Replica A: INSERT(scope,N) -> success
Replica B: INSERT(scope,N) -> success, if lacking atomic uniqueness
```

Transitioning from "nonce unused" to "nonce claimed" must be **one atomic decision step**, because requests can arrive concurrently. Local caches, eventual replication, or `GET` then `SET` do not uphold this invariant without additional coordination.

### Distinguishing at-most-once gate from exactly-once business logic

If the nonce claim succeeds and then the backend fails **before saving the order**, a retry using **the same nonce** is still blocked. The replay gate does not know whether business logic committed.

If the transaction committed yet the response was lost, a retry with a **new nonce and new signature** can pass the replay gate; the backend needs **idempotency** to avoid creating a duplicate order.

Therefore:

- **Nonce store:** prevents the same nonce from passing the replay gate twice within the protection window.
- **Idempotency store:** manages the same business operation via a signed `Idempotency-Key` bound to principal/payload.
- **Business transaction:** determines commit/rollback outcomes.

Never describe `SET NX` as "exactly once execution" for the whole system.

## 8. Calculating TTL to cover the entire timestamp window

Suppose the server allows request timestamp `t` within symmetric window `±W`:

\[
now-W\le t\le now+W
\]

For a fixed timestamp `t`, the request can be accepted **earliest** when `now=t-W` and **latest** when `now=t+W`.

```text
               timestamp t
                   |
earliest           |               latest
   |---------------|-----------------|
  t-W              t                t+W

         Total window width = 2W
```

With `W=300 seconds`, the span between earliest and latest is **600 seconds**. If a nonce is claimed at the earliest moment with a TTL of only **300 seconds**, the record can expire **while the request remains valid for another ~300 seconds**. An attacker replaying the same request in the second half of the window will find no old nonce in the store.

### Fixed TTL at claim time

A simple lab policy:

\[
TTL \geq 2W + \text{safety margin}
\]

For instance, `W=300` with an assumed `5s` margin gives `TTL=605s`. The number `605` **is not automatically safe for every topology**: clock skew across verifier replicas, TTL precision, network delay, failover, cleanup races, and retries may require a larger margin.

### Timestamp-based expiry

Instead of a fixed TTL, a system can retain the nonce **until past `t+W` on a trusted clock**, plus the necessary margin. This reduces retention for late-arriving requests, but requires store/verifier time alignment and handling clock shifts. Never use client-declared time as the key deletion time **before HMAC verification**.

### Store cleanup must respect expiry

- SQL cleanup jobs filtering by `expires_at` must never delete early.
- Redis TTL must be set **together with the atomic claim**, never via separate `SET NX` then `EXPIRE`.
- Nonce store recovery/failover must never silently forget nonces still inside the acceptance window.
- When state is lost or uncertain, sensitive side-effecting endpoints should **temporarily reject** rather than treating requests as having unseen nonces.

**Nonce size does not replace TTL:** even a 256-bit nonce can be replayed verbatim if TTL is too short. TTL is dictated by the **timestamp window and system behavior**, not by entropy.

## 9. Java 17: a verifier with nonce-based replay protection

The following example uses a narrow profile for `POST /v1/orders`, signing method, URI, Host, Content-Type, Idempotency-Key, client/key ID, timestamp, nonce, and SHA-256 of raw body. The crucial piece is **valid HMAC before claiming the nonce**, followed by creating the principal.

The example is self-contained using the JDK; `InMemoryNonceStore` is solely for **single-process unit-test simulation** and does not replace Redis/SQL shared across replicas.

### 9.1. Java/JCA code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReplayNonceVerifierV1 {
    private static final String VERSION = "replay-nonce-v1";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String AUDIENCE = "orders-api";
    private static final long WINDOW = 300L;
    private static final long TTL_SECONDS = 605L;
    private static final long MAX_EPOCH_SECONDS = 253402300799L;
    private static final int MAX_BODY_BYTES = 16 * 1024;

    private static final Pattern ID = Pattern.compile(
            "[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TIMESTAMP = Pattern.compile(
            "(?:0|[1-9][0-9]{0,11})");
    private static final Pattern NONCE = Pattern.compile(
            "[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE = Pattern.compile(
            "[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private ReplayNonceVerifierV1() {}

    // Snapshot comes only from an HTTP adapter that validated the real request:
    // publicHost must never come from an untrusted X-Forwarded-Host.
    public record RequestSnapshot(
            String method,
            String rawTarget,
            String publicHost,
            String contentType,
            String idempotencyKey,
            String clientId,
            String keyId,
            String timestampText,
            String nonceText,
            byte[] rawBody) {

        public RequestSnapshot {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record KeyRecord(
            String environment,
            String clientId,
            String keyId,
            String audience,
            String principal,
            boolean mayVerify,
            byte[] secret) {

        public KeyRecord {
            if (secret == null) {
                throw new IllegalArgumentException("Missing secret");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public interface KeyStore {
        Optional<KeyRecord> find(
                String environment, String clientId,
                String keyId, String audience);
    }

    public interface NonceStore {
        // Must be atomic across ALL replicas for the same scope.
        // Return false if nonce already exists.
        boolean claim(
                String environment, String audience,
                String authenticatedClientId, String nonce,
                long ttlSeconds);
    }

    // 16 CSPRNG bytes -> 22 Base64URL chars.
    public static String newNonce(SecureRandom rng) {
        byte[] value = new byte[16];
        rng.nextBytes(value);
        return B64.encodeToString(value);
    }

    private static byte[] decodeCanonical(
            String text, Pattern pattern, int byteCount) {
        if (text == null || !pattern.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid Base64URL format");
        }
        byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Malformed Base64URL");
        }
        if (decoded.length != byteCount ||
                !B64.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return decoded;
    }

    private static long parseTimestamp(String text) {
        if (text == null || !TIMESTAMP.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        long timestamp = Long.parseLong(text);
        if (timestamp > MAX_EPOCH_SECONDS) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        return timestamp;
    }

    private static void validate(RequestSnapshot r) {
        if (r == null ||
                !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.publicHost()) ||
                !"application/json".equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !ID.matcher(r.idempotencyKey()).matches() ||
                r.clientId() == null ||
                !ID.matcher(r.clientId()).matches() ||
                r.keyId() == null ||
                !ID.matcher(r.keyId()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Invalid signed request");
        }
        parseTimestamp(r.timestampText());
        decodeCanonical(r.nonceText(), NONCE, 16);
    }

    public static byte[] canonicalBytes(RequestSnapshot r)
            throws GeneralSecurityException {
        validate(r);
        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());

        String canonical = String.join("\n",
                VERSION,
                "POST",
                TARGET,
                "host:" + HOST,
                "content-type:application/json",
                "idempotency-key:" + r.idempotencyKey(),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestampText(),
                "x-nonce:" + r.nonceText(),
                "body-sha256:" + B64.encodeToString(bodyDigest));

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] expectedHmac(
            byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes(r));
    }

    // For client/test use only; never generate signatures for callers on server.
    public static String signForTest(
            byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        return B64.encodeToString(expectedHmac(secret, r));
    }

    public static Optional<String> authenticate(
            RequestSnapshot request,
            String signatureText,
            Clock clock,
            String serverEnvironment,
            KeyStore keyStore,
            NonceStore nonceStore)
            throws GeneralSecurityException {

        final byte[] suppliedTag;
        final long requestTime;
        try {
            validate(request);
            suppliedTag = decodeCanonical(signatureText, SIGNATURE, 32);
            requestTime = parseTimestamp(request.timestampText());
        } catch (IllegalArgumentException invalidInput) {
            return Optional.empty();
        }

        long now = clock.instant().getEpochSecond();
        if (now < 0 || now > MAX_EPOCH_SECONDS ||
                requestTime - now < -WINDOW ||
                requestTime - now > WINDOW) {
            return Optional.empty();
        }

        // clientId/keyId from request are ONLY USED TO LOOK UP candidate key.
        // env/audience belong to server configuration.
        Optional<KeyRecord> candidate = keyStore.find(
                serverEnvironment, request.clientId(),
                request.keyId(), AUDIENCE);
        if (candidate.isEmpty()) return Optional.empty();

        KeyRecord key = candidate.get();
        if (!key.mayVerify() ||
                !serverEnvironment.equals(key.environment()) ||
                !AUDIENCE.equals(key.audience()) ||
                !request.clientId().equals(key.clientId()) ||
                !request.keyId().equals(key.keyId()) ||
                key.principal() == null ||
                key.secret() == null ||
                key.secret().length < 32) {
            return Optional.empty();
        }

        byte[] expectedTag = expectedHmac(key.secret(), request);
        if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
            return Optional.empty();
        }

        // HMAC is valid: ONLY NOW may the nonce be claimed.
        // Scope omits keyId, staying consistent across key rotation.
        final boolean claimed;
        try {
            claimed = nonceStore.claim(
                    serverEnvironment, AUDIENCE,
                    key.clientId(), request.nonceText(), TTL_SECONDS);
        } catch (RuntimeException storeFailure) {
            return Optional.empty();  // Fail closed; ops logs at upper layer.
        }
        if (!claimed) return Optional.empty();

        // Authenticated principal, not yet authorization.
        return Optional.of(key.principal());
    }

    // In-memory fixture. compute() is atomic within one process,
    // NOT shared across replicas, NO periodic expired-key cleanup.
    public static final class InMemoryNonceStore implements NonceStore {
        private final Clock clock;
        private final ConcurrentHashMap<String, Long> expiration =
                new ConcurrentHashMap<>();

        public InMemoryNonceStore(Clock clock) {
            this.clock = clock;
        }

        // Length-prefix so tuples cannot collide when concatenated as strings.
        private static String segment(String value) {
            return value.length() + ":" + value;
        }

        @Override
        public boolean claim(
                String env, String audience,
                String client, String nonce, long ttlSeconds) {
            if (ttlSeconds <= 0) {
                throw new IllegalArgumentException("Invalid TTL");
            }
            long now = clock.instant().getEpochSecond();
            String key = segment(env) + segment(audience) +
                    segment(client) + segment(nonce);
            AtomicBoolean inserted = new AtomicBoolean(false);
            expiration.compute(key, (ignored, expiresAt) -> {
                if (expiresAt == null || expiresAt <= now) {
                    inserted.set(true);
                    return now + ttlSeconds;
                }
                return expiresAt;
            });
            return inserted.get();
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);
        String nonce = newNonce(rng);

        RequestSnapshot original = new RequestSnapshot(
                "POST", TARGET, HOST, "application/json",
                "order-2026-001", "partner-17", "k2",
                Long.toString(fixed.instant().getEpochSecond()),
                nonce,
                "{\"orderId\":\"O-42\",\"amount\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        KeyStore keys = (env, client, keyId, audience) ->
                "production".equals(env) &&
                "partner-17".equals(client) &&
                "k2".equals(keyId) &&
                AUDIENCE.equals(audience)
                ? Optional.of(new KeyRecord(
                    env, client, keyId, audience,
                    "partner-17", true, secret))
                : Optional.empty();

        NonceStore store = new InMemoryNonceStore(fixed);
        String signature = signForTest(secret, original);

        // First valid request: HMAC + nonce claim succeed.
        if (!"partner-17".equals(authenticate(
                original, signature, fixed, "production",
                keys, store).orElse(null))) {
            throw new AssertionError("First request rejected");
        }

        // Verbatim replay: HMAC is still valid but nonce was already used.
        if (authenticate(original, signature, fixed,
                "production", keys, store).isPresent()) {
            throw new AssertionError("Replay was accepted");
        }

        // Change nonce only, keep old signature: HMAC must fail.
        RequestSnapshot changedNonce = new RequestSnapshot(
                original.method(), original.rawTarget(),
                original.publicHost(), original.contentType(),
                original.idempotencyKey(),
                original.clientId(), original.keyId(),
                original.timestampText(), newNonce(rng),
                original.rawBody());
        if (authenticate(changedNonce, signature, fixed,
                "production", keys, store).isPresent()) {
            throw new AssertionError("Nonce tampering accepted");
        }

        // New request re-signed with fresh nonce can pass replay gate,
        // yet Idempotency-Key is identical: backend MUST deduplicate.
        RequestSnapshot reSigned = new RequestSnapshot(
                original.method(), original.rawTarget(),
                original.publicHost(), original.contentType(),
                original.idempotencyKey(),
                original.clientId(), original.keyId(),
                original.timestampText(), newNonce(rng),
                original.rawBody());
        String secondSignature = signForTest(secret, reSigned);
        if (authenticate(reSigned, secondSignature, fixed,
                "production", keys, store).isEmpty()) {
            throw new AssertionError("Fresh request unexpectedly rejected");
        }

        System.out.println("Replay nonce checks: PASS");
    }
}
```

### 9.2. Key technical points in the example

- `newNonce`: 16 bytes from `SecureRandom`, unpadded Base64URL; **22 characters**.
- `decodeCanonical`: nonce text must decode to **16 bytes**, signature must decode to **32 bytes**. Re-encoding rejects noncanonical Base64URL representations.
- `RequestSnapshot`: clones the body, reducing risk of array mutation after capture. The HTTP adapter must still preserve the **exact raw representation** the backend will consume.
- `canonicalBytes`: signs nonce and timestamp alongside method, URI, Host, signed headers, and body digest; never trusts a client-sent canonical string.
- `MessageDigest.isEqual`: compares **raw 32-byte HMAC tags**, avoiding `String.equals` on signatures to decide MAC validity.
- `KeyStore`: looks up keys by `(environment, clientId, keyId, audience)`; principal comes from the key record **after valid HMAC**.
- `NonceStore.claim`: called **after HMAC**, with TTL and a scope excluding key ID.
- `InMemoryNonceStore`: uses `ConcurrentHashMap.compute` atomically **within a single process**, yet is **not durable, not multi-region, and has no periodic expiration cleanup**. Suitable for tests only.
- `main`: proves the first request is accepted; the copy is rejected; modifying the nonce post-signing fails MAC; a request **re-signed with a fresh nonce** can pass the replay gate yet still needs backend idempotency.

**Intentional limitations:** the code does not directly parse HTTP framing/headers, does not connect to Redis/SQL, and does not implement transactions/idempotency/authz. Key store/nonce store errors should emit operational metrics at the application layer, while public responses must not leak secrets or whether a key exists. In real deployments, the HTTP adapter must reject duplicate `X-Nonce`, `X-Signature`, Host/`:authority`, and signed headers before building the snapshot.

## 10. Race conditions, multi-region systems, and failover

### 10.1. Two simultaneous requests

An attacker sends the same request with nonce N to replicas A and B nearly simultaneously:

```mermaid
sequenceDiagram
    autonumber
    participant A as Verifier A
    participant B as Verifier B
    participant S as Shared Atomic Store
    A->>A: Valid HMAC with nonce N
    B->>B: Valid HMAC with nonce N
    par Race claim
        A->>S: claim(scope,N,TTL)
    and
        B->>S: claim(scope,N,TTL)
    end
    S-->>A: One caller receives success
    S-->>B: Other caller receives duplicate
    Note over A,B: Actual winner/loser can be reversed
```

The diagram shows A winning **only for illustration**; in reality B may win. The property to verify is **at most one successful claim** within the same namespace and retention window.

A `ConcurrentHashMap` on **each replica** cannot achieve this, even if each JVM uses atomic `computeIfAbsent` or `putIfAbsent`. State must be **shared and consistent** across every location able to verify the same request.

### 10.2. Multi-region setups can break replay protection

If the VN region and EU region have independent nonce stores, an attacker can send the same request to both regions and get **two successful claims**. **Eventually consistent** nonce replication between the two regions may not suffice because both concurrent requests observe stale state.

Architectural directions:

1. **One consistent claim domain** per scope, with all verifiers routing to that domain before executing side effects.
2. **Stable ownership partitioning by client/audience**, routing all requests for that client to a single writer with atomic semantics; failover must be handled without losing nonces.
3. **A transactional store with unique constraints/strong consistency** across the replay domain, matching the system's fault-tolerance and latency requirements.
4. If global claims cannot be guaranteed during cross-region network partitions, **fail closed** on sensitive endpoints rather than letting both regions process.

**There is no "exactly-once" guarantee merely from having Redis or a multi-region database.** You must inspect claim-operation consistency and record durability across failovers, network partitions, backup restores, and state rollbacks.

### 10.3. State-loss window after failover

A scenario:

1. Replica/primary A claims nonce N and returns success.
2. Before the record is durably persisted or sufficiently replicated, A fails.
3. Primary B takes over **without having nonce N**.
4. Replaying the request while still inside the timestamp window; B assumes N is unused.

Even though the code uses syntactically valid `SET NX EX`, replay protection **is lost** if the topology can drop acknowledged state. Evaluate durability/acknowledgment policies, failover modes, and downstream business mitigations (e.g., transactional idempotency).

## 11. Retries, idempotency, and "first claim wins"

**Replay protection is not idempotency**.

| Scenario | Nonce gate | Required business outcome |
|---|---|---|
| First send, valid body, nonce N | Claim N succeeds | May proceed after authz |
| **Verbatim** replay of request N after claim | Reject N | Do not execute side effects a second time |
| First send claims N, backend fails before commit | N is already consumed | Client needs a way to look up status and retry per policy |
| Request committed, response lost | N is already consumed | Client can query status/idempotency result |
| Client retries with nonce M and **new tag** | Claim M may succeed | Idempotency layer must recognize the duplicate operation |
| Two different requests using same nonce N | Only one claim succeeds | Other request is blocked, even if its own HMAC is valid |

### Idempotency-Key must be protected

In the example, `Idempotency-Key: order-2026-001` is included in the canonical request. The backend can store an idempotency record tied to:

```text
(authenticated principal, operation/endpoint, idempotency key,
 request fingerprint, result/status)
```

When the client retries with a fresh nonce but the same idempotency key and operation contents, the backend returns the recorded result or handles in-flight status per transaction policy; if the idempotency key is **reused for a different payload**, the system must reject the conflict per contract.

Never delete an old nonce when downstream returns HTTP 500 just to allow verbatim request retries: the backend may **have committed before throwing the response error**. Safe retries require explicit business/transaction state.

### Client timeouts and retry coordination

An HMAC-using SDK should:

1. Freeze body/URI/signed headers.
2. Generate a fresh timestamp and nonce when creating **a new send attempt**.
3. Recompute the HMAC tag **after all signed fields are finalized**.
4. Keep the same **business Idempotency-Key** when retrying the same operation, per API contract.
5. Never automatically forward an old Authorization/signature to another host when following redirects.
6. When transaction status is uncertain, prefer querying results by idempotency key rather than retrying blindly forever.

## 12. Key rotation, secret compromise, and authorization

### Key rotation

The verifier may permit both `k1` and `k2` concurrently during a bounded rotation period. Each request signs `x-key-id` to bind the tag to the exact provisioned secret.

- Nonce scope for the same **authenticated client + audience** should **not be split by `keyId`** if policy demands unique nonces across both key versions.
- Only keys permitted to verify may be used to compute expected MACs; `REVOKED` keys must be rejected even with a fresh nonce.
- Key state caches on replicas must be properly updated/invalidated upon revocation.
- If secret `k1` is compromised, an attacker can forge **new timestamps, new nonces, and new HMACs** until the key is revoked. A nonce store does not stop a secret holder from crafting new requests.
- Never check "whether the HMAC signature matches any secret" by trying every key in the system: look up the exact client, environment, audience, and key ID.

### Authentication differs from authorization

A request with a valid signature and unused nonce has only passed **authentication + replay gate**, which does not imply permission. For example, client `partner-17` signs a request to change the status of an order belonging to `partner-42`:

- The HMAC can be **valid**.
- The timestamp is within the window.
- Nonce claim **succeeds**.
- The backend must still **deny** based on tenant/resource/action permissions.

The principal must come from the **verified key record**, not an unauthenticated client ID, a client-injected `X-Authenticated-Principal` header, or a spoofed hostname. Authorization errors **must not** cause the verifier to delete an already claimed nonce.

## 13. Where can a reverse proxy/gateway break replay protection?

| Scenario | Discrepancy | Mitigation |
|---|---|---|
| Gateway strips `X-Nonce` | Verifier receives no nonce | Reject or fix forwarding config |
| Duplicate nonce header | Two layers pick first/last differently | Reject duplicates at ingress |
| Public → internal Host rewrite | Verifier signs different Host than client | Verify before rewrite or use trusted public authority context |
| URI rewrite, path/query decoding | Canonical request differs or router runs different resource | Lock signing target, reject ambiguity |
| Body parsed then re-serialized | Body hash differs, business meaning may change | Hash exact raw representation bytes, retain snapshot |
| Gateway invents a new nonce | Alters signed metadata after client signing | Never rewrite signed fields |
| Proxy auto-retries HTTP | Re-sends same nonce/tag | Replay gate rejects; upstream needs retry/idempotency policy |
| Load balancer switches replicas | Next node lacks local nonce | Shared atomic store |
| Multi-region routing | Two regions claim independently | Strongly consistent claim domain or fail closed |
| Reverse proxy trusts client-sent `X-Forwarded-Host` | Authority/audience gets spoofed | Strip/overwrite untrusted forwarding headers |
| Gateway builds `X-Authenticated-Client` from raw header | Bypasses HMAC and key-record principal | Forward verified identity only over a trusted hop |
| Store timeout/failover | Claim outcome indeterminate | Fail closed, observe telemetry, never allow by default |

### HTTP parsers are part of security

- HTTP/1.1 `Host` and HTTP/2/HTTP/3 `:authority` must be selected/validated consistently per protocol.
- HTTP framing such as `Content-Length`/`Transfer-Encoding` must be handled strictly to prevent request smuggling; HMAC signing does not fix parser differentials.
- The `X-Nonce` header must not be folded into a comma-separated list from which a parser picks one value arbitrarily.
- Request-target and raw body fed to the HMAC verifier must be **the exact representation processed by the backend** per contract.
- If verified at the gateway, the backend must expose no direct path bypassing the replay gate; if verified at a service behind the gateway, original routing metadata must be protected.

## 14. Monitoring, operations, and error responses

Replay defenses can be correct in code yet fail operationally if the nonce store runs out of memory, TTL is altered, or consistency breaks down.

### Metrics to monitor

| Metric | Suggested interpretation |
|---|---|
| `nonce_claim_success` | Fresh requests verified by HMAC and claimed |
| `nonce_duplicate_rejected` | Requests repeating a nonce; could be broken retry, replay, or CSPRNG bug |
| `nonce_store_unavailable` | Replay protection cannot be guaranteed; sensitive endpoints must fail closed |
| `timestamp_out_of_window` | Clock drift, stale requests, long retry queues, or attack |
| `signature_invalid` | Canonical mismatch, wrong key, request tampering, or misconfiguration |
| `key_revoked_rejected` | Requests using a revoked key |
| `idempotency_reused` | Same operation retried with fresh nonce; outcome follows business policy |
| `replay_claim_latency` | Store latency, timeout/disconnect risks |
| `nonce_ttl_effective` | Actual TTL, verify it is not shorter than valid window |
| `replication_failover_events` | Events capable of losing acknowledged replay state |

Do not log raw shared secrets, full Authorization headers, raw bodies with personal data, or every request's nonce solely for debugging. Nonces are not secrets, yet combined with client ID/timestamp they reveal traffic patterns and can aid request collection; consider logging only fingerprints/statuses with filtered metadata.

### Returning errors to clients

A system may return a generic authentication failure when signature/nonce/replay checks fail, such as `401 Unauthorized` with an appropriate `WWW-Authenticate` header if using an HTTP authentication scheme. Some APIs use distinct codes for replay per contract, but should avoid leaking details about key existence, nonce store keys, or canonical HMACs.

If the nonce store is experiencing an outage, the API should return a temporary error retryable **under the defined re-signing/idempotency mechanism**, while **never executing side effects** without claiming the nonce. Avoid proposals to "skip the nonce check when Redis fails" to preserve availability on sensitive endpoints.

## 15. Nonce replay test matrix

| Test | Action | Expected result |
|---|---|---|
| Happy path | Valid tag, fresh nonce, current timestamp | HMAC passes, claim succeeds, principal created |
| Sequential replay | Re-send verbatim request/tag/nonce | Reject even though MAC is still valid |
| Modified nonce | Change `X-Nonce` while keeping tag | MAC fails; no claim |
| Nonce omitted from MAC | Intentionally omit nonce line in buggy implementation | Test must expose replay bypass |
| Malformed nonce format | 21/23 chars, padded Base64, hex, or Unicode | Reject format before lookup |
| Noncanonical Base64URL | Non-standard pad bits decoding to same bytes | Reject after re-encode |
| Expired timestamp | Valid tag but `t < now-W` | Reject time window |
| Future timestamp | Valid tag but `t > now+W` | Reject time window |
| Nonce TTL `W` | Claim at `now=t-W`, replay near `t+W` | Test must prove retention gap |
| Nonce TTL `2W+margin` | Replay anywhere in entire window | Reject while state remains intact |
| Two concurrent requests | Same nonce/scope across two verifiers | **At most one** claim succeeds |
| Two independent regions | Same nonce across both regions | Must test and expose double-acceptance risk |
| Key rotation | Sign with `k1`/`k2` during overlap, same principal | Nonce scope does not reset by key ID |
| Revoked key | Valid tag under revoked secret | Reject before claim |
| Wrong key/client | Client A claims ID/key B | Reject; never receive principal B |
| Missing store | Redis/SQL timeout/partition | Fail closed before side effects |
| Failover state loss | Claim N acknowledged, new primary lacks N | Test must detect; evaluate durability |
| Nonce collision | Client accidentally produces same nonce on new request | Second request rejected; bug/availability alert |
| Retry with fresh nonce | Same business payload and Idempotency-Key | Replay gate may pass, backend returns idempotent result |
| Retry with old nonce | Re-send request verbatim due to lost response | Reject replay; client needs status/idempotency policy |
| Gateway rewrites Host/URI/body | Signed fields differ from what client signed | HMAC mismatch or reject |
| Duplicate nonce header | Two `X-Nonce` headers, possibly differing in case | HTTP parser rejects |
| Wrong tenant | Valid HMAC and nonce, yet out-of-scope resource | Authentication passes, authorization denies |
| Backend bypass | Call backend directly with forged principal header | Must not execute outside trust boundary |

**Test layering:** Unit-test `decodeCanonical` and `canonicalBytes`; integration-test Redis/SQL atomic claim/TTL/races; E2E-test client → CDN/gateway → verifier → backend; chaos-test failover and network partitions. **HMAC unit tests alone do not prove multi-replica replay protection.**

### Concurrency race test pseudocode

```text
given:
  one valid signed request R with nonce N
  a shared nonce store for the same scope
  two or more real verifiers connected to the same store

start 20 concurrent requests R
wait for all responses
assert count(accepted_at_replay_gate) <= 1
assert count(committed_business_side_effects) <= 1
assert count(duplicate_rejected) >= 19
```

**Note:** `committed_business_side_effects ≤ 1` also depends on backend/transaction architecture and ensuring handlers never execute outside the replay gate. `duplicate_rejected ≥ 19` holds only when **all 20 requests** pass HMAC/time checks and receive store responses in a fault-free test; if timeouts/network errors occur, some requests may be rejected for other reasons. Therefore, emit dedicated metrics for **replay gate outcome** rather than ambiguously inferring from HTTP status codes.

## 16. Practice exercise: replay protection for a multi-region Orders API

An API `POST /v1/orders` uses HMAC-SHA256, serving multiple partners and multiple tenants. Clients call over HTTPS into a CDN/gateway; the system has three verifier replicas across two regions; key `k1` is rotating to `k2`; the symmetric timestamp window is `±300 seconds`. Order creation must prevent duplicate side effects upon client timeouts.

Implement and verify the following:

1. **Threat model:** diagram how an attacker captures a signed request from unprotected logs/services and replays it across two replicas. Explain why HMAC remains valid yet the request must not run twice.
2. **Canonical request:** design profile `replay-nonce-v1` covering method, raw URI, trusted Host, Content-Type, Idempotency-Key, client/key ID, timestamp, nonce, and SHA-256 of raw body. Specify LF, UTF-8, Base64URL, and signed headers.
3. **Java client:** generate a **16-byte nonce** via `SecureRandom`, unpadded Base64URL to 22 chars; sign that exact nonce inside canonical bytes and send the frozen request.
4. **Java verifier:** reject duplicate/malformed `X-Nonce`, look up `(env, clientId, keyId, audience)`, verify HMAC-SHA256 with `MessageDigest.isEqual`, and only then claim the nonce.
5. **Nonce store:** design `claim(scope,nonce,TTL)` via atomic Redis `SET NX EX` or SQL unique constraints; explain the **fail-closed** policy and store exception handling.
6. **TTL:** prove why with `W=300` a fixed TTL of `300s` is insufficient, design at least `2W+margin` or expiry at `t+W+margin`, and test very early arrivals.
7. **Race test:** send the same request concurrently to two regions. Distinguish local atomicity, eventual replication, and a globally consistent claim domain.
8. **Chaos test:** trigger Redis/SQL timeouts, failovers, backup restores, and cross-region network partitions; confirm the endpoint **never commits side effects** when claim state is uncertain.
9. **Key rotation:** allow both `k1` and `k2` to verify during overlap, revoke `k1`, and verify the nonce namespace is not split by key ID.
10. **Idempotency:** simulate a committed first request whose response was lost. Retry with a fresh nonce and fresh HMAC while keeping the signed `Idempotency-Key`; the backend returns the old result instead of creating a new order.
11. **Authorization:** client `partner-17` validly signs a request accessing `partner-42`'s order; verify authentication/replay gate can pass yet the backend denies access.
12. **Gateway tests:** duplicate `X-Nonce`, forged `X-Forwarded-Host`, Host rewrite, path/query rewrite, JSON re-serialization, HTTP/1.1↔HTTP/2, and direct backend calls.

**Completion criteria:** demonstrate the chain **HMAC-signed nonce → valid HMAC → atomic shared nonce claim → single replay-gate acceptance → authenticated principal → authorization/idempotency**. Ensure no case where two independent replicas both process an unsynchronized nonce, no acceptance when the nonce store fails, and no conflation of replay protection with business "exactly once."

---

## Remember

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **nonce-based replay protection** is not merely putting a random string in a header. The system must **sign the nonce and timestamp inside the canonical request**, verify the **HMAC with a properly scoped key**, and then **record the nonce via an atomic insert-if-absent operation in a shared store before any side effect**. The store must have a **TTL covering the entire timestamp window**, guarantee consistency across replicas/failover, and **fail closed** when a safe claim is impossible. Same-nonce repeats are blocked; requests re-signed with fresh nonces still require **idempotency**, key rotation, and **resource-level authorization**.
