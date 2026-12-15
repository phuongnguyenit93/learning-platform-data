# Replay attack: Why can a valid HMAC request still be attacked?

A valid HMAC signature proves that the request was created by a party holding the **corresponding shared secret** and that the signed components **have not been altered**. However, HMAC does not by itself prove that **the request has never been processed before**. If an attacker obtains a full copy of a valid HTTP request, resending it verbatim can cause the server to execute the same action a second time without breaking SHA-256 or guessing the secret.

That is a **replay attack**. For APIs with side effects, a replay can mean creating an order twice, sending two payment instructions, repeating state updates, canceling the same resource multiple times, or causing unnecessary load/cost. Even read-only endpoints can face issues with rate limits, auditing, or access protection if freshness is required.

The **Replay attack** lesson belongs to the **Replay protection** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope covers designing HTTP request authentication using **HMAC with a shared secret**, canonical requests binding method, URI, headers, or body under a signing contract; signature verification, replay protection using **timestamp/nonce**, key rotation management, proxy/gateway testing, and distinguishing **authentication from authorization**. This lesson focuses on the replay threat model, attack variants, assurance boundaries, and verifiable defense design.

## 1. Learning objectives

After this lesson, you can:

1. Describe **the conditions** under which replay occurs even when HMAC-SHA256 remains valid; distinguish replay from signature forgery and request tampering.
2. Analyze the variants: **sequential replay**, **concurrent replay**, **replay at another gateway**, **cross-audience replay**, and requests re-sent by retry middleware.
3. Explain why timestamp-only limits request age without guaranteeing **single acceptance**, and why nonce-only without a storage/lifetime policy is also insufficient.
4. Include timestamp and nonce in the **signed canonical request**, properly handling CSPRNG, Base64URL, clock skew, key namespace, and TTL.
5. Design replay checks with **atomic claim-if-absent** on a shared store, ensuring fail-closed behavior when the store fails.
6. Write a Java 17 example verifying HMAC, freshness, and nonce, and test **two concurrent requests** on the same nonce.
7. Distinguish replay protection at the authentication layer from **idempotency**, business transactions, key rotation, and authorization.
8. Build a test matrix covering proxies/gateways, infrastructure failures, and concurrent contention.

## 2. What is a replay attack?

A **replay attack** is the act of an attacker capturing a validly authenticated message or request and then **replaying that message** to make the receiver accept or process it again.

With HMAC request authentication, the danger is that **the attacker does not need to know the secret**. An HMAC signature is deterministic:

\[
T = \operatorname{HMAC}_{\mathrm{SHA256}}(K,C)
\]

If `K` and canonical request bytes `C` remain unchanged, the raw tag `T` does not change. Therefore, a previously valid request will still pass MAC comparison if the server does not check **freshness/uniqueness**.

Example order creation request:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

If the request is re-sent **verbatim**, the HMAC is still valid. The risk is that **the application layer executes the POST again** if the authentication layer does not check whether the nonce has already been accepted.

### Two typical attack steps

1. **Capture:** the attacker obtains a copy of the signed request. It may be leaked through logs/tracing, compromised internal connections, untrusted proxies, a compromised client device, or another data-handling bug.
2. **Replay:** the attacker sends the copy to the verification point while the server still considers the request valid, or to another gateway/region whose anti-replay state is not shared.

**Assess the role of HTTPS accurately:** TLS protects the connection from ordinary passive eavesdroppers; an attacker on the Internet **cannot automatically capture an HTTPS request merely because it was sent**. However, the request can exist on the client, at TLS termination points, in logs, queues, or intermediary systems. Application-layer replay protection is an additional defense layer when required by the threat model; it **does not replace TLS**.

## 3. How does replay differ from tampering and forgery?

| Scenario type | What does the attacker do? | Does HMAC detect it? | Which control is needed? |
| --- | --- | --- | --- |
| **Tampering** | Changes body from `quantity:2` to `quantity:200` while keeping the signature. | **Yes**, if the body digest is properly signed. | Canonical request protecting raw body, MAC verification. |
| **Method/URI modification** | Replaces `POST /v1/orders` with `DELETE /v1/orders/42`. | **Yes**, if method and raw target are in the signed data. | Sign all request components, protect routing. |
| **Timestamp/nonce modification** | Replaces freshness headers with new values while keeping the old tag. | **Yes**, if both headers are signed. | Signed timestamp and signed nonce. |
| **Verbatim request replay** | Re-sends all bytes that already have a valid signature. | **No**, MAC is still valid. | Timestamp window **and** atomic nonce claim. |
| **Parallel replay** | Sends the same request to two verifiers nearly simultaneously. | **No**, both MACs are valid. | **Shared** nonce store, atomic insert-if-absent. |
| **Cross-service replay** | Sends a signed request to another service/environment sharing the same secret/policy. | **Not necessarily**, if audience/host binding is missing. | Sign audience/authority and isolate credentials per service. |
| **Legitimate retry** | Client re-sends after a timeout because it does not know whether the server committed. | MAC may be valid if re-sent verbatim. | Sign a new attempt with a new nonce, add idempotency/status lookup. |

**A common misconception:** "HMAC-SHA256 has 256 bits, so replay cannot happen." Tag length relates to resistance against **MAC forgery**; it does not automatically give the server memory of previously processed requests. Replay protection requires **time** and **one-time state** information or an equivalent protocol mechanism.

## 4. Threat model and attack sequence

```mermaid
sequenceDiagram
    participant C as Client with secret
    participant A as Attacker with request copy
    participant G as Gateway / Verifier
    participant N as Nonce store
    participant B as Backend

    C->>G: POST /orders, T, N, valid HMAC
    G->>G: Verify method, target, signed headers, body, MAC, timestamp
    G->>N: Claim (audience, keyId, N)
    N-->>G: Success
    G->>B: Authenticated; then authorize/create
    B-->>C: 201 Created

    A->>G: Replay same POST, T, N, HMAC
    G->>G: MAC is still valid and timestamp may still be fresh
    G->>N: Claim same (audience, keyId, N)
    N-->>G: Already exists
    G-->>A: Reject replay, do not call backend
```

The success of replay protection depends on **verification order**:

- Do not create a principal immediately after merely seeing `X-Key-Id` or a well-formatted Base64 signature.
- Do not claim the nonce **before** verifying the MAC, because an attacker could insert another client's nonce into the store using a forged request.
- Do not invoke business logic or create side effects **before** the nonce is successfully claimed.
- Do not use a gateway's per-instance local cache as proof that a nonce has never been received cluster-wide.
- Do not automatically bypass the nonce store when Redis/database times out.

### What can the attacker achieve and what can they not?

If the attacker only has a captured valid request without the secret, they **cannot arbitrarily change the timestamp, nonce, body, URI, or signed headers** while keeping a valid MAC (unless the signing protocol omits that field or has another flaw). The attacker can try **re-sending the exact request**, sending it to a different target/endpoint (if routing/credentials allow), or sending **multiple concurrent copies**.

If the attacker **has compromised the shared secret**, the problem is more severe than replay: they can **create new requests**, sign new timestamps/nonces themselves, and impersonate the client. A nonce store does not remediate secret exposure; you need **credential revocation/rotation, investigation, and privilege restriction**.

## 5. Why is timestamp-only not enough to prevent replay?

Suppose the server accepts:

\[
\mathrm{now}-300\,s \le \mathrm{timestamp}
\le \mathrm{now}+300\,s.
\]

A request signed at `02:00:00Z` can remain valid for several minutes. An attacker replays it at `02:00:05Z`, `02:00:10Z`, and `02:00:15Z`; all three fall inside the window. If the server only checks **timestamp and MAC**, all three can be authenticated.

| Server receive time | Signed timestamp | MAC | Freshness | Outcome when checking **only** timestamp |
| --- | --- | --- | --- | --- |
| `02:00:01Z` | `02:00:00Z` | Valid | Fresh | Accept. |
| `02:00:10Z` | `02:00:00Z` | Valid | Fresh | **Still accepted** — vulnerable to replay. |
| `02:03:00Z` | `02:00:00Z` | Valid | Fresh | **Still accepted** if there is no nonce. |
| `02:05:01Z` | `02:00:00Z` | Valid | 301 seconds old | Reject. |

Timestamps **limit the time span** during which an attacker can replay, but do not limit **the number of times** a request can be replayed within that span. Shrinking the window from 5 minutes to 30 seconds reduces the attack surface, but does not eliminate replays occurring immediately after the first transmission and can cause errors with network latency or clock skew.

**Key distinction:** the request timestamp is a **client-supplied signed value**, not the time the server confirmed the request was used. The server needs a trusted clock to decide request age, and a nonce store or equivalent mechanism to decide **uniqueness**.

## 6. Why is nonce-only also insufficient?

A high-entropy random nonce gives a request an identifier unlikely to collide, but **merely generating and signing a nonce without storing history** still does not prevent replay. The same request with the same nonce will be verified as a new request.

Even with a nonce store, if there is **no time bound** or expiration policy, the store may have to retain every nonce forever to prevent unbounded replay; if deleted arbitrarily, old requests can be accepted again.

Practical contracts typically combine:

- **Signed timestamp:** the request is valid only within a relatively short window relative to the verifier's clock.
- **Signed nonce:** the client generates a fresh value for each HTTP attempt, e.g., 16 random bytes from a CSPRNG.
- **Atomic nonce claim:** the server records the used nonce in a trusted store before executing business logic.
- **Nonce expiry:** deleted only after the request tied to the nonce can no longer fall within the timestamp window, including a margin.

### A nonce is not an idempotency key

A nonce must be **fresh for every send attempt**. An idempotency key must usually **remain the same for the same business intent** across retries. For example, a client wants to create **a single order** but the response is lost: the retry must have a new nonce/timestamp/signature to pass authentication, while the idempotency key stays unchanged so the backend returns the result of the already completed intent.

Replay protection **does not mean exactly-once execution**. It can block an exact copy of a request, but a client holding a valid secret can send two requests with **different nonces**, both passing authentication. Preventing duplicate side effects must be handled at the **idempotency/transaction layer**.

## 7. Canonical request contract HMAC-SHA256-V1

This lesson selects an **illustrative contract**, not a default standard for every HMAC API.

| Component | V1 Rule |
| --- | --- |
| Signature algorithm | `HmacSHA256`, **full 32-byte tag**. |
| Signature wire | Header `X-Signature: v1=<Standard padded Base64 of full MAC>`. |
| Audience | Exact `orders-api-prod`, included in the canonical string. |
| Method | Exact `POST`, case-sensitive. |
| Request target | Exact `/v1/orders?channel=partner`. |
| Body | SHA-256 of **raw content bytes**, max 8 KiB in the demo. |
| `Content-Type` | Exact `application/json`, single value only. |
| `Content-Encoding` | **Must not be present** in V1. |
| `X-Key-Id` | Unique, selects one ACTIVE credential by ID and audience. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, signed value, ±300s window. |
| `X-Nonce` | 16 CSPRNG bytes, unpadded Base64URL, exact 22 characters, signed. |
| Canonical encoding | UTF-8, lines joined with LF (`\n`), no trailing LF. |

A canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_RAW_BODY>
```

`<...>` is a **placeholder**. The client replaces the body digest with the SHA-256 value over **the exact body bytes to be sent**, then computes:

\[
\begin{aligned}
d &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalString\ containing\ hex}(d)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K,C),\\
S &= \texttt{v1=} \Vert \operatorname{Base64}_{\mathrm{padded}}(T).
\end{aligned}
\]

**The `x-nonce` and `x-timestamp` lines must be signed.** If nonce is omitted from the canonical string, an attacker can replace the old nonce with a new one while keeping the old signature. If timestamp is omitted, an attacker can "refresh" an old request by modifying the time. The server must **construct canonical bytes itself** from the actual request, never trusting a canonical string declared by the client.

### Why are audience and method/resource binding needed?

If two services share the same secret and the signing format only covers the body, a valid request for service A can be used on service B if an equivalent endpoint exists. The canonical request should bind the signature to a specific **service/audience**, verified method/target, and business-affecting fields. If host/authority determines the tenant or backend, the exact authority value at the trust boundary must be signed/protected, not just the path.

## 8. Verifier sequence for proper replay protection

```mermaid
flowchart TD
    A["Client request at HTTP ingress"] --> B{"Framing, header uniqueness, raw target/body valid?"}
    B -->|No| R["Rejected: bad request"]
    B -->|Yes| C["Lookup keyId, policy, ACTIVE secret, audience"]
    C --> D{"Credential valid?"}
    D -->|No| R
    D -->|Yes| E["Build canonical bytes and decode signature strictly"]
    E --> F{"HMAC expected == supplied?"}
    F -->|No| S["Rejected: invalid signature"]
    F -->|Yes| G{"Signed timestamp in clock window?"}
    G -->|No| T["Rejected: expired / too early"]
    G -->|Yes| H["Atomic claim (audience, keyId, nonce)"]
    H --> I{"Store result?"}
    I -->|Already exists| J["Rejected: replay"]
    I -->|Unavailable/ambiguous| U["Unavailable: fail closed"]
    I -->|Claimed| K["Authenticated principal from registry"]
    K --> L["Authorization resource/tenant/scope"]
    L --> M["Business operation / idempotency"]
```

**Security rules:**

1. **Ingress** parses the request consistently; rejects duplicate `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, and forms of request smuggling/path ambiguity.
2. **Credential lookup** uses `keyId` as **unverified** input to locate the right secret; checks ACTIVE status, audience, expiry, and version. Does not attach a principal until authentication completes.
3. **Verify MAC** using the strictly decoded full tag, comparing raw bytes with `MessageDigest.isEqual`. Never try multiple secrets/algorithms/URI normalizations to make the MAC match.
4. **Verify freshness** against a trusted server clock, with clear timestamp format and boundaries.
5. **Claim nonce atomically**, in a **shared store** across all gateway instances, before any side effect.
6. **Authenticated result** is issued only when the claim succeeds. If the store times out or is indeterminate, **fail closed**.
7. **Authorization and business validation** are always separate steps; valid HMAC/nonce never grants permissions by itself.

### Do not claim the nonce before MAC verification

If the verifier saves the nonce as soon as it sees `X-Nonce`, someone who does not know the secret can send many forged requests or guess/copy a nonce from another request and cause the nonce store to mark it used. When the real request arrives, it gets rejected. That is a **nonce poisoning / denial-of-service amplification** flaw.

Therefore, the recommended order is **valid policy and MAC → valid freshness → atomic claim**. Place rate limits and size limits early at ingress so HMAC computation itself does not become another DoS vector.

## 9. Race condition: concurrent replay across multiple instances

Replay does not only happen when an attacker **waits** for the first request to succeed. They can send **two copies at the same time**, even to two different gateways.

Flawed design:

```java
// WRONG: non-atomic check-then-act:
if (!nonceStore.contains(nonceKey)) {
    nonceStore.put(nonceKey, expiry);
    processBusinessRequest();
}
```

Possible execution schedule:

```text
Gateway A: contains(key) -> false
Gateway B: contains(key) -> false
Gateway A: put(key)
Gateway B: put(key)
Gateway A: processes business logic
Gateway B: processes business logic   <-- replay slips through
```

**Fix:** use an **atomic insert-if-absent** operation with expiry. For example, with Redis, the idea is:

```text
SET replay:v1:orders-api-prod:<keyId>:<nonce> used NX PX <ttlMillis>
```

- `NX` requires the key not to exist yet; **only one** caller succeeds when the backend store implements proper semantics.
- `PX` sets TTL in milliseconds; it must be long enough to last past when the signed timestamp exits the window.
- When the key already exists, return replay and do not run business logic.
- On network error, failover, or an **indeterminate** claim result, never assume the request is unused and let it proceed.

With a database, you can use a **unique constraint** on `(audience, key_id, nonce)` and an atomic insert statement. Do not use `SELECT` then `INSERT` as two independent steps.

### Atomicity is not everything

Even a single `SET NX PX` command requires evaluating: key loss during failover, cache eviction, partitions, replication lag, store clock, cleanup rules, and retention policies. If a claimed nonce **disappears early**, an old request can be accepted again. Financial or high-risk business systems must choose durability/consistency levels matching the threat model; a transactional database or a design combined with idempotency/ledger may be used.

## 10. Time window and nonce TTL: avoiding reopening replay

The example contract accepts a timestamp if:

\[
\mathrm{now}-P \leq T \leq \mathrm{now}+F
\]

with `P = 300` seconds for the past and `F = 300` seconds for the future, **inclusive bounds**.

A request with signed timestamp `T` can arrive as early as around `T-F` and still be accepted as late as `T+P`. Therefore, a claimed nonce **cannot be deleted before the request stops being valid**.

### Quantitative example

```text
Signed timestamp T:              2026-11-28T02:05:30Z
Earliest server receive:         2026-11-28T02:00:30Z  (T - 300s)
Latest server acceptance:        2026-11-28T02:10:30Z  (T + 300s)
If TTL = 300s from first claim:  nonce disappears at 02:05:30Z
Risk:                            replay from 02:05:30Z to 02:10:30Z
```

The maximum validity span between the earliest and latest receipt is **P + F = 600 seconds**, even though people often refer to each side as a "±5 minute window."

**Calculating expiry according to the contract:**

```text
nonceExpiry = signedTimestamp + allowedPast + safetyMargin
ttlAtClaim  = nonceExpiry - serverNow
```

In Java, use `Instant`/`Duration` and check for overflow/bounds; if the store requires TTL in milliseconds, round safely to avoid premature expiration. `safetyMargin` compensates for clock skew between nodes, store latency, rounding, and operational reality. A store that cleans up nonces earlier than expiry breaks replay protection guarantees.

**A new timestamp does not automatically make an old nonce new.** The V1 replay key **does not contain the timestamp**; if a client re-signs the same nonce with a different timestamp under the same credential while the nonce key is still stored, the verifier must reject it as already used.

## 11. Java 17 demo: request replay and two competing threads

The program below is a **self-contained demo** using only JDK 17. It does not open HTTP sockets, but simulates **HTTP data already parsed by a trusted adapter** to focus on the replay decision. Inputs still preserve the method, raw target, signed headers, and raw body bytes like a real HTTP request.

The demo performs:

- 128-bit nonce generation via `SecureRandom` and unpadded Base64URL encoding.
- Second-precision UTC timestamp creation, canonical request construction, and full 32-byte HMAC-SHA256 signing.
- Strict padded standard Base64 decoding of `X-Signature: v1=...`, MAC recomputation, and comparison using `MessageDigest.isEqual`.
- ±300-second window checking using `Clock.fixed`.
- Nonce claiming using `synchronized` on **an in-memory shared store** (valid only within a single JVM demo).
- Testing **exact request replay**, **changing body/nonce while keeping signature**, **expired timestamp**, **store outage**, and **two threads claiming the same nonce**.

**Production:** Must add an HTTP parser, duplicate header controls, TLS, real credential registry, distributed nonce store, rate limiting, security context, and authorization. Do not treat `LocalNonceStore` as proof of replay protection across multiple machines.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReplayAttackHmacV1 {
    private static final String VERSION = "HMAC-SHA256-V1";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String MEDIA_TYPE = "application/json";
    private static final String SIGNATURE_PREFIX = "v1=";
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 300;
    private static final long NONCE_MARGIN_SECONDS = 30;

    private ReplayAttackHmacV1() {}

    public enum Decision {
        AUTHENTICATED, BAD_REQUEST, INVALID_CREDENTIAL,
        INVALID_SIGNATURE, EXPIRED, TOO_EARLY, REPLAY, UNAVAILABLE
    }

    public record Result(Decision decision, String principal) {
        public Result {
            if ((decision == Decision.AUTHENTICATED) != (principal != null)) {
                throw new IllegalArgumentException("Principal/result mismatch");
            }
        }
        public static Result rejected(Decision code) {
            return new Result(code, null);
        }
        public static Result accepted(String principal) {
            return new Result(Decision.AUTHENTICATED, principal);
        }
    }

    public record Credential(
            String keyId, String clientId, String audience,
            boolean active, byte[] secret) {
        public Credential {
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record SignedRequest(
            String method, String rawTarget, String contentType,
            boolean contentEncodingPresent, String keyId, String timestamp,
            String nonce, byte[] body, String signature) {
        public SignedRequest {
            if (body != null) {
                body = body.clone();
            }
        }
        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public static class StoreFailure extends Exception {
        public StoreFailure(String message) {
            super(message);
        }
    }

    public interface NonceStore {
        boolean claimIfAbsent(String key, Instant expiresAt, Instant now)
                throws StoreFailure;
    }

    /**
     * Demo only: synchronized makes claim atomic WITHIN 1 JVM.
     * Production uses a shared store with guaranteed durability/TTL.
     */
    public static final class LocalNonceStore implements NonceStore {
        private final Map<String, Instant> expiries = new HashMap<>();

        @Override
        public synchronized boolean claimIfAbsent(
                String key, Instant expiresAt, Instant now) {
            if (!expiresAt.isAfter(now)) {
                return false;
            }
            expiries.entrySet().removeIf(
                    e -> !e.getValue().isAfter(now));
            if (expiries.containsKey(key)) {
                return false;
            }
            expiries.put(key, expiresAt);
            return true;
        }

        public synchronized int entries() {
            return expiries.size();
        }
    }

    public static String newNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null || nonce.length() != 22) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(nonce);
            return decoded.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(decoded).equals(nonce);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }
    }

    private static Instant parseTimestamp(String timestamp) {
        if (timestamp == null || !timestamp.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp format");
        }
        try {
            Instant instant = Instant.parse(timestamp);
            if (!instant.truncatedTo(ChronoUnit.SECONDS)
                    .toString().equals(timestamp)) {
                throw new IllegalArgumentException("Noncanonical timestamp");
            }
            return instant;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException("Bad timestamp value", invalid);
        }
    }

    private static boolean validShape(SignedRequest r) {
        if (r == null || !"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !MEDIA_TYPE.equals(r.contentType())
                || r.contentEncodingPresent()
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || !validNonce(r.nonce())
                || r.body() == null || r.body().length > 8192) {
            return false;
        }
        try {
            parseTimestamp(r.timestamp());
            return true;
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, r.method(), r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + digest);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new GeneralSecurityException("Invalid HMAC credential");
        }
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(canonical);
    }

    private static byte[] decodeSignature(String wire) {
        if (wire == null || wire.length() != 47
                || !wire.startsWith(SIGNATURE_PREFIX)) {
            return null;
        }
        String base64 = wire.substring(SIGNATURE_PREFIX.length());
        if (!base64.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] decoded = Base64.getDecoder().decode(base64);
            return decoded.length == 32
                    && Base64.getEncoder().encodeToString(decoded)
                            .equals(base64) ? decoded : null;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
    }

    /** Never treat BAD_REQUEST or UNAVAILABLE as authenticated. */
    public static Result verify(
            SignedRequest received, Map<String, Credential> registry,
            NonceStore nonceStore, Clock clock) {
        if (!validShape(received)) {
            return Result.rejected(Decision.BAD_REQUEST);
        }
        Credential credential = registry.get(received.keyId());
        if (credential == null || !credential.active()
                || !AUDIENCE.equals(credential.audience())
                || !received.keyId().equals(credential.keyId())) {
            return Result.rejected(Decision.INVALID_CREDENTIAL);
        }

        byte[] supplied = decodeSignature(received.signature());
        if (supplied == null) {
            return Result.rejected(Decision.INVALID_SIGNATURE);
        }
        try {
            byte[] expected = mac(
                    credential.secret(), canonicalBytes(received));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return Result.rejected(Decision.INVALID_SIGNATURE);
            }
        } catch (GeneralSecurityException providerFailure) {
            return Result.rejected(Decision.UNAVAILABLE);
        }

        Instant now = clock.instant();
        Instant time = parseTimestamp(received.timestamp());
        if (time.isBefore(now.minusSeconds(PAST_SECONDS))) {
            return Result.rejected(Decision.EXPIRED);
        }
        if (time.isAfter(now.plusSeconds(FUTURE_SECONDS))) {
            return Result.rejected(Decision.TOO_EARLY);
        }

        // Key excludes timestamp: re-signing the same nonce is still treated as reuse.
        String replayKey = "replay:v1:" + AUDIENCE + ":"
                + received.keyId() + ":" + received.nonce();
        Instant expiresAt = time.plusSeconds(
                PAST_SECONDS + NONCE_MARGIN_SECONDS);
        try {
            if (!nonceStore.claimIfAbsent(replayKey, expiresAt, now)) {
                return Result.rejected(Decision.REPLAY);
            }
        } catch (StoreFailure unavailable) {
            return Result.rejected(Decision.UNAVAILABLE);
        }
        return Result.accepted(credential.clientId());
    }

    public static SignedRequest signForTest(
            Credential credential, String timestamp,
            String nonce, byte[] body) throws GeneralSecurityException {
        SignedRequest unsigned = new SignedRequest(
                "POST", TARGET, MEDIA_TYPE, false, credential.keyId(),
                timestamp, nonce, body, null);
        if (!validShape(unsigned)) {
            throw new IllegalArgumentException("Invalid outgoing request");
        }
        String signature = SIGNATURE_PREFIX
                + Base64.getEncoder().encodeToString(
                    mac(credential.secret(), canonicalBytes(unsigned)));
        return new SignedRequest(
                unsigned.method(), unsigned.rawTarget(),
                unsigned.contentType(), false, unsigned.keyId(),
                unsigned.timestamp(), unsigned.nonce(), body, signature);
    }

    private static void expect(Decision expected, Result actual) {
        if (actual.decision() != expected) {
            throw new AssertionError("Expected " + expected
                    + ", got " + actual.decision());
        }
        if (expected != Decision.AUTHENTICATED
                && actual.principal() != null) {
            throw new AssertionError("Principal leaked on failure");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] testSecret = new byte[32]; // Test data only.
        Arrays.fill(testSecret, (byte) 0x5a);
        Credential credential = new Credential(
                "partner-a-202611", "partner-a",
                AUDIENCE, true, testSecret);
        Map<String, Credential> registry =
                Map.of(credential.keyId(), credential);
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T02:00:30Z"), ZoneOffset.UTC);
        SecureRandom random = new SecureRandom();
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        String nonce = newNonce(random);
        SignedRequest request = signForTest(
                credential, "2026-11-28T02:00:00Z", nonce, body);
        LocalNonceStore store = new LocalNonceStore();

        expect(Decision.AUTHENTICATED, verify(
                request, registry, store, fixed));
        // Attacker replays verbatim request: valid MAC, nonce already used.
        expect(Decision.REPLAY, verify(
                request, registry, store, fixed));

        // Old nonce but new timestamp and re-signed HMAC:
        // per V1 scope, still must not be accepted again.
        SignedRequest nonceReuse = signForTest(
                credential, "2026-11-28T02:00:10Z", nonce, body);
        expect(Decision.REPLAY, verify(
                nonceReuse, registry, store, fixed));

        // Modify request body while keeping signature: MAC mismatch.
        SignedRequest tampered = new SignedRequest(
                request.method(), request.rawTarget(), request.contentType(),
                false, request.keyId(), request.timestamp(), request.nonce(),
                "{\"sku\":\"BK-42\",\"quantity\":200}"
                    .getBytes(StandardCharsets.UTF_8),
                request.signature());
        LocalNonceStore untouched = new LocalNonceStore();
        expect(Decision.INVALID_SIGNATURE, verify(
                tampered, registry, untouched, fixed));
        if (untouched.entries() != 0) {
            throw new AssertionError("Bad signature consumed nonce");
        }

        // Valid MAC but timestamp older than 300 seconds.
        SignedRequest expired = signForTest(
                credential, "2026-11-28T01:55:29Z",
                newNonce(random), body);
        expect(Decision.EXPIRED, verify(
                expired, registry, new LocalNonceStore(), fixed));

        // Must fail closed when nonce store fails.
        NonceStore offline = (key, expiry, now) -> {
            throw new StoreFailure("test outage");
        };
        SignedRequest fresh = signForTest(
                credential, "2026-11-28T02:00:00Z",
                newNonce(random), body);
        expect(Decision.UNAVAILABLE, verify(
                fresh, registry, offline, fixed));

        // Two threads submit the same request to the same store:
        // must yield exactly one AUTHENTICATED and one REPLAY.
        SignedRequest raced = signForTest(
                credential, "2026-11-28T02:00:00Z",
                newNonce(random), body);
        LocalNonceStore sharedForRace = new LocalNonceStore();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        Callable<Result> task = () -> {
            start.await();
            return verify(raced, registry, sharedForRace, fixed);
        };
        try {
            Future<Result> a = pool.submit(task);
            Future<Result> b = pool.submit(task);
            start.countDown();
            Result ra = a.get();
            Result rb = b.get();
            int accepted = (ra.decision() == Decision.AUTHENTICATED ? 1 : 0)
                    + (rb.decision() == Decision.AUTHENTICATED ? 1 : 0);
            int replayed = (ra.decision() == Decision.REPLAY ? 1 : 0)
                    + (rb.decision() == Decision.REPLAY ? 1 : 0);
            if (accepted != 1 || replayed != 1) {
                throw new AssertionError("Atomic claim race test failed");
            }
        } finally {
            pool.shutdownNow();
        }

        System.out.println("Replay and concurrent nonce checks passed.");
    }
}
```

### Why does the demo prevent replay yet fall short for production?

- `LocalNonceStore.claimIfAbsent` uses `synchronized`, so **two threads in the same JVM** cannot simultaneously claim the same nonce. **Two JVMs or two regions** require **a shared durable store** and an insert operation with guaranteed uniqueness.
- `SignedRequest` and `Credential` clone `byte[]` to reduce the chance that other code mutates the body/secret after signing. Production also needs secrets protected in a secret manager/HSM and proper memory management.
- `validNonce` requires canonical 16-byte Base64URL. One cannot conclude solely from inspecting a nonce on the wire that the client truly used a CSPRNG; that is a client responsibility and a policy/monitoring concern.
- `verify` issues `principal` only after MAC, freshness, and nonce claim all complete. On store error, `UNAVAILABLE` contains **no** principal.
- The concurrency test proves **atomicity within a single process**, not production Redis/database/failover behavior. Integration testing remains mandatory.
- Header duplicates, malformed framing, rewritten raw URIs, `Content-Encoding`, and rate limiting must be enforced by the HTTP adapter/ingress **before** constructing `SignedRequest`.
- The V1 demo contract fixes `POST`, target, `Content-Type`, and audience. Multi-endpoint systems must have explicit route/authority policies to prevent the same signature from being used for a different action.

## 12. Replay through proxies/gateways and verification boundaries

In practice, requests traverse multiple hops:

```text
Client → CDN/TLS terminator → API Gateway → Service Mesh → Backend
```

An HMAC signature may be verified at the edge; a gateway may modify the raw URI, merge headers, or alter the body before forwarding to the backend. If the gateway **marks the nonce as used** while the backend processes **a request with a different meaning** than what was signed, replay protection is no longer sufficient to guarantee the right action.

| Scenario | Replay or trust risk | Mitigation |
| --- | --- | --- |
| Client sends two identical requests to two gateways. | Each gateway has a local nonce set; both authenticate. | Shared atomic nonce store or centralized ownership. |
| CDN/gateway automatically retries POST on upstream timeout. | Re-sends the same nonce/signature or creates duplicate side effects. | Control retry policy, idempotency, and outcome handling. |
| API gateway rewrites path/query **after** verification. | Backend may process a different resource than signed data. | Bind route/effective resource or verify before rewrite and pass trusted context. |
| HTTP/1.1 → HTTP/2 converts `X-Nonce` to `x-nonce`. | Header names are case-insensitive; should not alter MAC. | Canonical lowercase header **names**, preserve values. |
| Proxy merges two `X-Nonce` headers differing in case. | Verifier/backend may pick different values. | Reject duplicate security headers **at ingress**. |
| Proxy modifies timestamp or nonce to "refresh" the request. | MAC mismatch or breaks credential boundary. | Do not alter signed values. Client must sign a new request. |
| Client adds a forged `X-Authenticated-Client`. | Backend may trust an unauthenticated principal. | Strip spoofed headers, pass trusted context via mTLS/internal assertion. |
| Nonce store failover loses claimed data. | Replay may slip through after failover. | Choose durability/consistency per requirements, fail closed when uncertain. |

Some systems have **a single point responsible for claiming the nonce** at the gateway. The backend should trust the authentication result from the gateway only if the channel between them is authenticated, callers cannot bypass the gateway, principal metadata is protected, and the executed business route matches the signed request. Do not accept client-supplied `X-Original-URI` to "help verify the signature" unless the gateway strips external values and replaces them from a trusted source.

## 13. Key rotation, audience, and replay scope

Key rotation can create multiple key IDs for the same client:

| Key ID | Client | Status | Secret |
| --- | --- | --- | --- |
| `partner-a-202611` | `partner-a` | ACTIVE in overlap | Secret A |
| `partner-a-202702` | `partner-a` | New ACTIVE | Independent Secret B |
| `partner-a-202608` | `partner-a` | REVOKED | Revoked secret |

The server must select **the exact single secret** by key ID from the registry, never trying A then B if the signature fails. A revoked credential must be rejected **even if the timestamp is fresh and the nonce is unused**.

The V1 replay key uses:

```text
replay:v1:<audience>:<keyId>:<nonce>
```

This guarantees uniqueness per **credential/audience**, not automatically per **clientId** when the client uses two ACTIVE credentials. If the design requires that the same client can never reuse a nonce across rotation, scope the replay key by **authenticated clientId** (or design another mapping) instead of `keyId`. Document the policy explicitly, as changing scope affects API behavior, data retention, and compatibility.

**Audience binding:** `orders-api-prod` in the canonical request isolates signatures from other services or environments. However, if two verifiers share the same audience/secret and accept the same target across clusters with independent nonce stores, cross-cluster replay can still occur. Therefore, **audience, key distribution, routing, and nonce-store topology** must be designed coherently.

## 14. Replay attack vs. delivery issues, exactly-once, and authorization

A request may be re-sent **without an attacker**: HTTP client auto-retry, queue redelivery, reverse proxy retry, user double-clicking Submit, or a network timeout leaving the sender unsure whether the server processed it.

### Three properties often conflated into one

| Property | Goal | Common mechanism |
| --- | --- | --- |
| **Request authentication** | Sender holds credential and signed data was not altered. | HMAC, canonical request, key policy. |
| **Replay protection** | Do not accept **the same attempt/nonce** again within the window. | Signed timestamp + nonce + atomic store. |
| **Business idempotency** | The same **business intent** does not cause duplicate side effects across multiple valid attempts. | Idempotency key, transactional deduplication, business state. |

Order creation example: Client sends POST, server creates the order, but the response is lost. Client retries with a new timestamp/nonce and a new MAC. The second request is **not a same-nonce replay** in the security sense, yet it still risks creating a second order. If the API needs to prevent this, it requires a **signed Idempotency-Key** (when it affects processing) and atomic recording of business outcomes.

### Why does a nonce not prove authorization?

A client with a valid HMAC and a fresh nonce can still request access to another tenant's order. Replay protection only addresses **how many times and how recently a request was sent**; it does not determine what the client is permitted to do. After authentication, the backend must still check **principal + method + resource/tenant + scope/field**, and execute business validation. A request with a valid MAC but insufficient permissions can receive **403 Forbidden**.

### Why not release the nonce on business error?

Suppose MAC/freshness/nonce claim succeed, and then the business validator returns `422`. The nonce has already been consumed at the authentication gate. **Do not delete the nonce entry** to "let the client retry the same signature": doing so opens replay across timings and races. The client must construct a new request with a new nonce/timestamp/signature; idempotency manages business intent.

## 15. Outcome classification and safe error responses

| Condition | Internal outcome | Action |
| --- | --- | --- |
| Malformed nonce, timestamp, or signature header | `BAD_REQUEST` / `INVALID_SIGNATURE` | Reject, do not claim nonce. |
| Missing/revoked credential or wrong audience | `INVALID_CREDENTIAL` | Reject; do not issue principal. |
| Wrong HMAC or altered method/body/nonce | `INVALID_SIGNATURE` | Reject; nonce is not claimed. |
| Signed timestamp too old or too far in future | `EXPIRED` / `TOO_EARLY` | Reject on freshness. |
| Valid HMAC, valid freshness, nonce already exists | `REPLAY` | Reject, do not invoke business handler. |
| Nonce store error, timeout, or ambiguous claim outcome | `UNAVAILABLE` | **Fail closed**, alert, do not issue principal. |
| Authenticated, but principal lacks permission | **Authorization failure** | Usually `403`, do not label as replay error. |
| Authenticated/authorized, but invalid business data | **Business validation error** | `400`/`409`/`422` per contract. |

At the HTTP layer, `401 Unauthorized` may be used for many authentication errors, but must adhere to the `WWW-Authenticate` challenge policy of the published scheme. An HMAC scheme using `X-Signature` needs a clearly defined response contract; never assume any status code works without considering HTTP standards and client behavior.

### Logging and observability

Internal codes such as `SIG_FORMAT_INVALID`, `MAC_MISMATCH`, `NONCE_REPLAY`, `NONCE_STORE_UNAVAILABLE`, `CLOCK_SKEW`, and `CREDENTIAL_REVOKED` can distinguish errors. However, external responses should avoid leaking key ID existence, registry status, secrets, and MAC details.

Do not log **shared secrets, full production signatures, canonical bytes containing PII, or sensitive raw bodies**. Nonces are not secrets, yet raw nonces can still correlate requests; limit logging raw nonces/replay keys. Use request ID, error code, policy version, replay rate metrics, claim latency, clock skew, and store status under appropriate access controls.

## 16. Replay attack test matrix

| Test case | Expected result |
| --- | --- |
| Fresh request, ACTIVE key, valid MAC, fresh timestamp, unused nonce. | **Authenticated**, claim succeeds. |
| Verbatim request replayed immediately after acceptance. | MAC may be valid, yet **REPLAY**, no second side effect. |
| Replayed after 2 minutes, still within window. | **REPLAY** while nonce remains in store. |
| Replayed after timestamp has expired. | Rejected as **EXPIRED**, even if nonce was cleaned up after expiry. |
| Modified timestamp/nonce while keeping signature. | MAC mismatch, nonce not claimed. |
| Re-signed with the same nonce and a new timestamp under the same credential. | **REPLAY** because replay key excludes timestamp. |
| Two simultaneous copies sent to **one JVM** with atomic synchronized store. | **Exactly one** accepted and one replay. |
| Two copies sent to **two gateways sharing an atomic store**. | **At most one** accepted; integration test. |
| Two gateways with separate local nonce stores. | **Negative test:** both may accept; flawed architecture. |
| Nonce store timeout/network error during claim. | **UNAVAILABLE**, fail closed. |
| Redis evicts nonce before expiry or failover loses key. | **Negative test:** replay may succeed; requires durability/retention policy. |
| TTL of only 300s from earliest receipt with ±300s window. | **Negative test:** entry disappears before request expires, creating a replay window. |
| TTL lasting until `timestamp + allowedPast + margin`. | Key survives past when the request stops being fresh. |
| Nonce under 16 bytes or noncanonical Base64URL. | `BAD_REQUEST`. |
| Body A signed, then backend parses/serializes into body B. | Must detect MAC mismatch or block out-of-contract mutation. |
| Duplicate `X-Nonce` with different casing in the same request. | HTTP ingress rejects; do not pick first/last. |
| REVOKED key ID even with a fresh nonce. | `INVALID_CREDENTIAL`. |
| Same HMAC sent to a different audience environment. | Rejected by audience/key policy. |
| Valid client sends a **second request** with a new nonce and same business operation. | HMAC/replay may pass; **idempotency** must handle business duplication. |
| Authenticated principal lacking permission to modify another tenant. | Authorization rejects, usually `403`. |

**Cross-language test vectors** should include a test secret, raw method/target, signed headers, timestamp, nonce, raw body bytes, SHA-256 body hex, canonical UTF-8 bytes, HMAC raw tag hex, and Base64 wire signature. Beyond MAC unit tests, include **concurrency, multi-instance, TTL/failover, proxy rewrite, and business idempotency** tests; passing MAC tests alone does not prove replay resistance.

## 17. Practice exercises

### Exercise 1 — Why can a valid MAC be exploited?

An attacker holds a copy of a valid HMAC request and re-sends it after 10 seconds. The timestamp is still fresh. Does the attacker need to guess the secret to replay it?

**Hint:** No. Without a nonce claim or equivalent anti-replay mechanism, the verbatim copy still has a valid HMAC because canonical bytes are unchanged. Signed timestamp **and** an atomic nonce store are both needed.

### Exercise 2 — Choosing verification order

A developer wants to claim the nonce as soon as the HTTP parser reads `X-Nonce`, then verify the MAC afterward. Why is this not a safe choice?

**Hint:** An attacker without the secret can pre-occupy nonces or put pressure on memory/store capacity. Verify MAC and freshness before claiming; enforce rate limiting and parser limits at ingress.

### Exercise 3 — Race between two gateways

Two gateways both check `GET nonceKey`, both see it absent, and then both `SET nonceKey` and execute business logic. Why is this wrong? What should replace it?

**Hint:** Separate `GET` + `SET` creates a race. Use atomic claim-if-absent such as Redis `SET NX PX` or a database unique constraint; all verifiers must share the same store scope.

### Exercise 4 — Nonce TTL and future timestamps

A request is signed with `T = 02:05:30Z`, received by the server at `02:00:30Z`, with a ±300-second window. The store deletes the nonce 300 seconds after receipt. When can a replay slip through?

**Hint:** The nonce can disappear at `02:05:30Z` while the timestamp stays fresh until `02:10:30Z`. Retain the key until `T + allowedPast + margin`.

### Exercise 5 — Is a retry a replay or a duplicate business action?

A client sends POST, the server commits, but the response is lost; the client creates a new nonce, new timestamp, and new signature and re-sends. Must the replay store reject the second attempt? Can two orders be created?

**Hint:** Under per-nonce scope, the second attempt is **not** a replay of the same attempt; authentication can succeed. Without idempotency or a unique business constraint, a second order **can** be created.

### Exercise 6 — Same request across two audiences

Client A has a credential sharing the same secret between `orders-api-test` and `orders-api-prod`. An attacker forwards a test request to production. If the canonical request does not sign the audience, what is the risk?

**Hint:** A test request may be accepted in production if method/URI and policies still match. Isolate secrets per audience, sign the audience, validate credentials against the environment, and ensure a unified replay store topology.

### Exercise 7 — Nonce claimed, then 403 returned

A request passes MAC, timestamp, and nonce claim, but authorization denies it due to a wrong tenant. The client re-sends the exact same request with the same nonce. What must the verifier do?

**Hint:** Reject the replay; do not delete the nonce because authorization/business validation failed. If the client wants a new request, it must generate a new nonce/timestamp/signature; tenant authorization must still be checked.

## 18. Implementation checklist and summary

Before declaring an HMAC API replay-protected:

- [ ] Threat model explicitly states where attackers can capture requests, risks of **sequential, parallel, cross-gateway/region/audience** replay, and protected resources.
- [ ] Canonical request binds **method, raw URI, signed headers, raw body digest, audience, timestamp, and nonce** under an explicit protocol version.
- [ ] HMAC signature uses the exact ACTIVE secret and full tag with canonical encoding; key ID and version cannot be used to downgrade algorithms.
- [ ] Timestamp is signed and parsed under a single UTC profile; freshness window, past/future bounds, and inclusiveness are published.
- [ ] Client generates a fresh nonce per attempt via CSPRNG (or a demonstrably suitable mechanism) with consistent encoding/length.
- [ ] Verifier **never claims the nonce** before MAC and freshness pass; **no side effects** occur before the claim.
- [ ] Nonce key has an explicit namespace (audience/keyId/nonce or authenticated principal depending on threat model), and does not arbitrarily include timestamp so reuse cannot slip by.
- [ ] Store is **shared and atomic** across all verifiers protecting the same scope, never check-then-put.
- [ ] TTL retains nonces until **signedTimestamp + allowedPast + safetyMargin**, never shorter than the request lifetime.
- [ ] Store is evaluated for failover, eviction, replication, persistence, and clock behavior; when claim outcome is indeterminate, **fail closed**.
- [ ] Gateway/HTTP adapter blocks duplicate headers, request smuggling, path ambiguity, and rewrites that alter the executed request away from the signed request.
- [ ] Clients and proxies have controlled retry policies; every new HTTP attempt gets a fresh timestamp/nonce/signature.
- [ ] **Signed Idempotency-Key** and business deduplication are implemented when duplicate side effects across valid attempts must be prevented.
- [ ] Rotation/revocation and audience binding are tested; compromised shared secrets are never reused and alternate secrets are never tried when HMAC fails.
- [ ] Principal is created only after authentication succeeds; **authorization** for method/resource/tenant/scope still runs independently.
- [ ] Unit and integration tests cover **concurrent replay, multi-instance, store outage, TTL boundary, proxy/gateway, rotation, and 403 after authentication**.
- [ ] Logs and metrics classify replay/store outages without exposing secrets, raw signatures, or sensitive bodies.

**Conclusion:** **Replay attacks do not require breaking HMAC.** An attacker only needs one valid signed request and an opportunity to make the server process it again. Timestamps expire requests after a window; signed nonces **atomically claimed in a shared store** ensure a used request is not accepted again within that window. Both must work alongside **credential/audience binding, proper TTL, fail-closed handling, gateway controls, and business idempotency**. Even after blocking replay, the system must still establish the right principal, enforce **authorization**, and validate business rules before causing side effects.
